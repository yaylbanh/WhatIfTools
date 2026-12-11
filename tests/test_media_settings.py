"""Cài đặt ảnh 9Router: model độc lập, tải nền và lưu chỉ trong thư mục tạm."""
from __future__ import annotations

import os
import tempfile
import threading
import time
import tomllib
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:
    from PySide6.QtWidgets import QApplication, QDialog, QMessageBox
    CO_QT = True
except ImportError:
    CO_QT = False


CONFIG_GIA = '''# Fixture riêng của test; không dùng cấu hình trên máy người dùng.
[chung]
ngan_sach_moi_video_usd = 20.0
[phan_tich]
nha_cung_cap = "9router"
[phan_tich.9router]
base_url = "http://analysis.invalid/v1"
model = "text-fixture"
ep_tra_json = true
[giong]
nha_cung_cap = "vbee"
toc_do = 1.0
[giong.vbee]
voice_id = "test-voice"
[giong.ai33]
voice_id = "test-ai33-voice"
[giong.elevenlabs]
voice_id = "test-eleven-voice"
[hinh_video]
nha_cung_cap = "9router"
phong_cach = "Fixture 2D style."
video_model = "minimax/h3-max-turbo/image-to-video"
video_do_phan_giai = "768P"
gia_video_moi_giay_usd = 0.04
[hinh_video.9router]
base_url = "http://images.invalid/v1"
model = "image-current-not-in-list"
size = "1536x864"
gia_moi_anh_usd = 0.0
'''


@unittest.skipUnless(CO_QT, "chưa cài PySide6")
class TestMediaSettings(unittest.TestCase):
    def setUp(self):
        from whatif import config
        from whatif.app import cai_dat, cua_so
        self.cs = cua_so
        self.app = QApplication.instance() or QApplication([])
        self.tam = tempfile.TemporaryDirectory(); self.addCleanup(self.tam.cleanup)
        self.config_file = Path(self.tam.name) / "config.toml"
        self.config_file.write_text(CONFIG_GIA, encoding="utf-8")
        self.env_file = Path(self.tam.name) / ".env"
        keys = {k: "" for k in cai_dat.KHOA_APP}
        keys["NINE_ROUTER_API_KEY"] = "unit-test-key-not-real"
        original_doc = config.doc_cau_hinh

        def doc_gia(duong_dan=None, mock=False):
            return original_doc(self.config_file, mock=mock)

        for p in (patch.dict(os.environ, keys),
                  patch.object(config, "doc_env"),
                  patch.object(config, "doc_cau_hinh", side_effect=doc_gia),
                  patch.object(cua_so, "doc_cau_hinh", side_effect=doc_gia),
                  patch.object(cai_dat, "doc_khoa", return_value=keys),
                  patch.object(cai_dat, "CONFIG", self.config_file),
                  patch.object(cai_dat, "ENV", self.env_file),
                  patch.object(cai_dat, "ENV_MAU", Path(self.tam.name) / "empty.example"),
                  patch("urllib.request.urlopen", side_effect=AssertionError("Test không được gọi mạng")),
                  patch("socket.create_connection", side_effect=AssertionError("Test không được mở kết nối")),
                  patch.object(QMessageBox, "information"), patch.object(QMessageBox, "warning"),
                  patch.object(QMessageBox, "critical")):
            p.start(); self.addCleanup(p.stop)
        self.dialogs = []
        self.release = threading.Event()
        self.addCleanup(self._dong)

    def _hop(self):
        h = self.cs.HopCaiDat(None)
        self.dialogs.append(h)
        return h

    def _doi(self, h):
        end = time.monotonic() + 5
        while h._model_anh_viec is not None and time.monotonic() < end:
            self.app.processEvents(); time.sleep(0.005)
        self.assertIsNone(h._model_anh_viec)

    def _dong(self):
        self.release.set()
        for h in self.dialogs:
            if h._fal_viec:
                h._fal_viec.wait(5000); self.app.processEvents()
            worker = h._model_anh_viec
            if worker:
                worker.wait(5000); self.app.processEvents()
            h.reject(); h.deleteLater()
        self.app.processEvents()

    def test_luu_model_anh_rieng_khong_doi_model_phan_tich(self):
        h = self._hop()
        self.assertIn("Vẽ ảnh", [h.tabs.tabText(i) for i in range(h.tabs.count())])
        self.assertTrue(h.a_model.isEditable())
        self.assertEqual(h.a_model.currentText(), "image-current-not-in-list")
        h.a_model.setCurrentText("image-new-custom")
        h.a_url.setText("http://new-image.invalid/v1")
        h.a_size.setCurrentText("1280x720")
        h.a_gia.setValue(.0234)
        h._luu()
        self.assertEqual(h.result(), QDialog.Accepted)
        saved = tomllib.loads(self.config_file.read_text(encoding="utf-8"))
        self.assertEqual(saved["phan_tich"]["9router"]["model"], "text-fixture")
        self.assertEqual(saved["phan_tich"]["9router"]["base_url"], "http://analysis.invalid/v1")
        self.assertEqual(saved["hinh_video"]["9router"]["model"], "image-new-custom")
        self.assertEqual(saved["hinh_video"]["9router"]["base_url"], "http://new-image.invalid/v1")
        self.assertEqual(saved["hinh_video"]["9router"]["size"], "1280x720")
        self.assertEqual(saved["hinh_video"]["9router"]["gia_moi_anh_usd"], .0234)
        self.assertIn("unit-test-key-not-real", self.env_file.read_text(encoding="utf-8"))

    def test_kiem_fal_dung_o_dang_nhap_va_luu_cap_nhat_moi_truong(self):
        from PySide6.QtWidgets import QLineEdit
        h = self._hop()
        h.findChild(QLineEdit, "FAL_KEY").setText('FAL_KEY="dummy-id:dummy-secret"')
        with patch("whatif.providers.fal_media.kiem_tra_khoa_fal", return_value="Kiểm tra thành công") as get:
            h._kiem_fal()
            end = time.monotonic() + 5
            while h._fal_viec and time.monotonic() < end:
                self.app.processEvents(); time.sleep(.005)
            self.assertIsNone(h._fal_viec)
        get.assert_called_once_with("dummy-id:dummy-secret", h.v_model.text())
        self.assertEqual(h.fal_trang_thai.text(), "Kiểm tra thành công")
        self.assertFalse(self.env_file.exists())  # kiểm tra không tự lưu
        h._luu()
        self.assertEqual(os.environ["FAL_KEY"], "dummy-id:dummy-secret")

    def test_kiem_fal_khoa_luu_dong_va_click_lap(self):
        from PySide6.QtWidgets import QLineEdit
        h = self._hop(); h.show()
        h.findChild(QLineEdit, "FAL_KEY").setText("dummy-key")
        with patch("whatif.providers.fal_media.kiem_tra_khoa_fal", side_effect=lambda *_: (self.release.wait(3), "OK")[1]) as get:
            h._kiem_fal(); h._kiem_fal(); h._luu(); h.reject()
            self.assertTrue(h.isVisible())
            self.assertFalse(self.env_file.exists())
            self.assertFalse(h.n_kiem_fal.isEnabled())
            self.release.set()
            end = time.monotonic() + 5
            while h._fal_viec and time.monotonic() < end:
                self.app.processEvents(); time.sleep(.005)
            self.assertIsNone(h._fal_viec)
            get.assert_called_once()
        self.assertTrue(h.n_kiem_fal.isEnabled())

    def test_doi_provider_giu_cau_hinh_cu_va_nap_lai_dung_provider(self):
        h = self._hop()
        h.a_model.setCurrentText("my-router-model")
        h.a_nha.setCurrentIndex(h.a_nha.findData("fal"))
        self.assertEqual(h.a_trang.currentIndex(), 1)
        h.fa_gia.setValue(.009)
        h.a_nha.setCurrentIndex(h.a_nha.findData("9router"))
        self.assertEqual(h.a_model.currentText(), "my-router-model")
        h.a_nha.setCurrentIndex(h.a_nha.findData("fal")); h._luu()
        saved = tomllib.loads(self.config_file.read_text(encoding="utf-8"))
        self.assertEqual(saved["hinh_video"]["nha_cung_cap"], "fal")
        self.assertEqual(saved["hinh_video"]["9router"]["model"], "my-router-model")
        self.assertEqual(saved["hinh_video"]["fal"]["gia_moi_mp_usd"], .009)
        self.assertEqual(saved["hinh_video"]["video_model"], "minimax/h3-max-turbo/image-to-video")
        h2 = self._hop()
        self.assertEqual(h2.a_nha.currentData(), "fal")
        self.assertEqual(h2.a_trang.currentIndex(), 1)
        self.assertEqual(h2.fa_gia.value(), .009)

    def test_video_apimart_luu_rieng_va_khong_tu_chuyen_khoa(self):
        from PySide6.QtWidgets import QLineEdit
        h = self._hop()
        self.assertEqual(h.v_nha.currentData(), "fal")  # cấu hình cũ vẫn dùng fal
        fal_key = h.findChild(QLineEdit, "FAL_KEY")
        ap_key = h.findChild(QLineEdit, "APIMART_API_KEY")
        fal_key.setText("dummy-existing-fal")
        h.v_nha.setCurrentIndex(h.v_nha.findData("apimart"))
        self.assertEqual(h.v_trang.currentIndex(), 1)
        self.assertEqual(ap_key.text(), "")
        self.assertEqual(ap_key.echoMode(), QLineEdit.Password)
        ap_key.setText("dummy-apimart")
        h.ap_res.setCurrentText("1080P")
        h.v_nha.setCurrentIndex(h.v_nha.findData("fal"))
        h.v_nha.setCurrentIndex(h.v_nha.findData("apimart"))
        self.assertEqual(h.ap_res.currentText(), "1080P")
        h._luu()
        saved = tomllib.loads(self.config_file.read_text(encoding="utf-8"))["hinh_video"]
        self.assertEqual(saved["video_nha_cung_cap"], "apimart")
        self.assertEqual(saved["nha_cung_cap"], "9router")
        self.assertEqual(saved["apimart"]["resolution"], "1080P")
        self.assertEqual(saved["video_do_phan_giai"], "768P")
        self.assertEqual(os.environ["FAL_KEY"], "dummy-existing-fal")
        self.assertEqual(os.environ["APIMART_API_KEY"], "dummy-apimart")
        h2 = self._hop()
        self.assertEqual(h2.v_nha.currentData(), "apimart")
        self.assertEqual(h2.ap_res.currentText(), "1080P")

    def test_chuyen_khoa_chi_khi_bam_va_khong_ghi_de_khoa_apimart(self):
        from PySide6.QtWidgets import QLineEdit
        h = self._hop()
        fal_key = h.findChild(QLineEdit, "FAL_KEY")
        ap_key = h.findChild(QLineEdit, "APIMART_API_KEY")
        fal_key.setText("dummy-key-in-wrong-field")
        self.assertTrue(h.n_chuyen_khoa_ap.isEnabled())
        h.n_chuyen_khoa_ap.click()
        self.assertEqual(ap_key.text(), "dummy-key-in-wrong-field")
        self.assertEqual(fal_key.text(), "")
        self.assertFalse(self.env_file.exists())
        self.assertEqual(os.environ["APIMART_API_KEY"], "")
        self.assertNotIn("dummy-key", h.ap_trang_thai.text())
        fal_key.setText("another-dummy-key")
        self.assertFalse(h.n_chuyen_khoa_ap.isEnabled())
        h._chuyen_khoa_apimart()
        self.assertEqual(ap_key.text(), "dummy-key-in-wrong-field")
        self.assertEqual(fal_key.text(), "another-dummy-key")

    def test_net_ve_giu_mo_ta_cu_va_luu_mo_ta_da_chinh(self):
        h = self._hop()
        self.assertIsNone(h.thu_vien_phong_cach.ma_chon)
        self.assertIn("Tự mô tả", h.a_ten_phong_cach.text())
        self.assertEqual(h.a_style.toPlainText(), "Fixture 2D style.")
        h.thu_vien_phong_cach.the["nguoi_que_don_gian"].click()
        self.assertIn("người que", h.a_style.toPlainText())
        edited = h.a_style.toPlainText() + " Nhân vật chính có áo xanh lá."
        h.a_style.setPlainText(edited)
        self.assertIsNone(h.thu_vien_phong_cach.ma_chon)
        self.assertIn("Tự mô tả", h.a_ten_phong_cach.text())
        h._luu()
        saved = tomllib.loads(self.config_file.read_text(encoding="utf-8"))
        self.assertEqual(saved["hinh_video"]["phong_cach"], edited)
        h2 = self._hop()
        self.assertEqual(h2.a_style.toPlainText(), edited)
        self.assertIsNone(h2.thu_vien_phong_cach.ma_chon)

    def test_thu_vien_co_anh_cuc_bo_chon_luu_va_mo_lai(self):
        from whatif.phong_cach import PHONG_CACH
        from PySide6.QtGui import QImageReader
        self.assertEqual(len(PHONG_CACH), 64)
        for muc in PHONG_CACH.values():
            self.assertTrue(muc["anh"].is_file(), muc["ten"])
            self.assertTrue(QImageReader(str(muc["anh"])).canRead(), muc["ten"])
            self.assertTrue(muc["prompt"].strip())
        h = self._hop()
        h.n_phong_cach.click()
        self.assertIs(h.tabs.currentWidget(), h.trang_phong_cach)
        lib = h.thu_vien_phong_cach
        lib.the["expressive_stickman"].click()
        self.assertEqual(h.a_style.toPlainText(), PHONG_CACH["expressive_stickman"]["prompt"])
        self.assertEqual(lib.ma_chon, "expressive_stickman")
        self.assertEqual([ma for ma, card in lib.the.items() if card.isChecked()], ["expressive_stickman"])
        self.assertEqual(tomllib.loads(self.config_file.read_text(encoding="utf-8"))["hinh_video"]["phong_cach"], "Fixture 2D style.")
        h._luu()
        h2 = self._hop()
        self.assertEqual(h2.thu_vien_phong_cach.ma_chon, "expressive_stickman")
        self.assertEqual(h2.a_style.toPlainText(), PHONG_CACH["expressive_stickman"]["prompt"])

    def test_tim_nhom_khong_dau_va_huy_khong_doi_cau_hinh(self):
        h = self._hop(); lib = h.thu_vien_phong_cach
        lib.the["manhua"].click()
        lib.tim.setText("nguoi que")
        visible = [ma for ma, card in lib.the.items() if not card.isHidden()]
        self.assertIn("nguoi_que_don_gian", visible)
        self.assertNotIn("manhua", visible)
        self.assertEqual(lib.ma_chon, "manhua")
        lib.loc_nhom.setCurrentIndex(lib.loc_nhom.findData("Vẽ tay"))
        self.assertFalse(any(not c.isHidden() for c in lib.the.values()))
        self.assertFalse(lib.trong.isHidden())
        lib.tim.clear()
        self.assertTrue(all(c.muc["nhom"] == "Vẽ tay" for c in lib.the.values() if not c.isHidden()))
        h.reject()
        self.assertEqual(tomllib.loads(self.config_file.read_text(encoding="utf-8"))["hinh_video"]["phong_cach"], "Fixture 2D style.")
        self.assertFalse(self.env_file.exists())

    def test_xem_anh_lon_chi_chon_khi_bam_dung_phong_cach(self):
        from whatif.app.phong_cach import HopXemPhongCach
        from whatif.phong_cach import PHONG_CACH
        h = self._hop(); lib = h.thu_vien_phong_cach
        with patch.object(HopXemPhongCach, "exec", return_value=QDialog.Rejected):
            lib.the["whiteboard_stickman"].n_xem.click()
        self.assertEqual(h.a_style.toPlainText(), "Fixture 2D style.")
        with patch.object(HopXemPhongCach, "exec", return_value=QDialog.Accepted):
            lib.the["whiteboard_stickman"].n_xem.click()
        self.assertEqual(h.a_style.toPlainText(), PHONG_CACH["whiteboard_stickman"]["prompt"])
        self.assertFalse(self.env_file.exists())

    def test_chon_video_tu_prompt_luu_va_chon_dung_provider(self):
        h = self._hop()
        self.assertEqual(h.v_kieu.currentData(), "anh")
        h.v_kieu.setCurrentIndex(h.v_kieu.findData("prompt"))
        self.assertEqual(h.v_nha.currentData(), "apimart")
        h._luu()
        saved = tomllib.loads(self.config_file.read_text(encoding="utf-8"))["hinh_video"]
        self.assertEqual(saved["video_dau_vao"], "prompt")
        self.assertEqual(saved["phong_cach"], "Fixture 2D style.")
        self.assertEqual(self._hop().v_kieu.currentData(), "prompt")

    def test_am_thanh_cu_mac_dinh_ghep_rieng_va_luu_giong_ai(self):
        h = self._hop()
        self.assertEqual(h.v_am_thanh.currentData(), "tts")
        self.assertEqual(h.v_nha.currentData(), "fal")
        h.v_am_thanh.setCurrentIndex(h.v_am_thanh.findData("ai"))
        self.assertEqual(h.v_nha.currentData(), "apimart")
        h._luu()
        saved = tomllib.loads(self.config_file.read_text(encoding="utf-8"))["hinh_video"]
        self.assertEqual(saved["video_am_thanh"], "ai")
        self.assertEqual(saved["video_nha_cung_cap"], "apimart")
        h2 = self._hop()
        self.assertEqual(h2.v_am_thanh.currentData(), "ai")
        h2.v_am_thanh.setCurrentIndex(h2.v_am_thanh.findData("tts"))
        h2._luu()
        self.assertEqual(self._hop().v_am_thanh.currentData(), "tts")

    def test_khong_luu_giong_ai_voi_fal(self):
        h = self._hop()
        before = self.config_file.read_bytes()
        h.v_am_thanh.setCurrentIndex(h.v_am_thanh.findData("ai"))
        h.v_nha.setCurrentIndex(h.v_nha.findData("fal"))
        h._luu()
        self.assertNotEqual(h.result(), QDialog.Accepted)
        self.assertEqual(self.config_file.read_bytes(), before)
        self.assertFalse(self.env_file.exists())
        self.assertIn("AI tạo giọng", QMessageBox.warning.call_args.args[2])

    def test_tai_model_chay_nen_va_giu_lua_chon_dang_nhap(self):
        from whatif.providers.nine_router_media import NineRouterMedia
        h = self._hop()
        started = threading.Event()
        capture = {}

        def fake(provider):
            capture["base"] = provider.base
            capture["headers"] = provider._headers()
            capture["thread"] = threading.get_ident()
            started.set(); self.release.wait(4)
            return ["image-a", "image-b"]

        with patch.object(NineRouterMedia, "danh_sach_model", autospec=True, side_effect=fake) as fetch:
            h._lay_model_anh()
            self.assertTrue(started.wait(1))
            self.assertFalse(h.n_model_anh.isEnabled())
            self.assertNotEqual(capture["thread"], threading.get_ident())
            h.a_model.setCurrentText("typed-while-loading")
            h._lay_model_anh()  # click lặp không sinh request thứ hai
            self.release.set(); self._doi(h)
            fetch.assert_called_once()
        self.assertEqual(capture["base"], "http://images.invalid/v1")
        self.assertEqual(capture["headers"], {"Authorization": "Bearer unit-test-key-not-real"})
        self.assertEqual([h.a_model.itemText(i) for i in range(h.a_model.count())], ["image-a", "image-b"])
        self.assertEqual(h.a_model.currentText(), "typed-while-loading")
        self.assertEqual(h.r_model.currentText(), "text-fixture")
        self.assertTrue(h.n_model_anh.isEnabled())

    def test_loi_tai_model_giu_lua_chon_va_co_the_thu_lai(self):
        from whatif.config import LoiCauHinh
        from whatif.providers.nine_router_media import NineRouterMedia
        h = self._hop()
        with patch.object(NineRouterMedia, "danh_sach_model", side_effect=LoiCauHinh("fake failure")):
            h._lay_model_anh(); self._doi(h)
        self.assertEqual(h.a_model.currentText(), "image-current-not-in-list")
        self.assertTrue(h.n_model_anh.isEnabled())
        self.assertIn("Không lấy được", h.a_trang_thai.text())

    def test_khong_luu_hoac_dong_trong_khi_dang_tai_model(self):
        from whatif.providers.nine_router_media import NineRouterMedia
        h = self._hop(); h.show()
        before = self.config_file.read_bytes()
        with patch.object(NineRouterMedia, "danh_sach_model", side_effect=lambda: (self.release.wait(4), ["image-a"])[1]):
            h._lay_model_anh()
            h.a_model.setCurrentText("unsaved-model")
            h._luu(); h.reject()
            self.assertTrue(h.isVisible())
            self.assertNotEqual(h.result(), QDialog.Accepted)
            self.assertEqual(self.config_file.read_bytes(), before)
            self.assertFalse(self.env_file.exists())
            self.release.set(); self._doi(h)
        h._luu()
        self.assertEqual(h.result(), QDialog.Accepted)


if __name__ == "__main__":
    unittest.main()
