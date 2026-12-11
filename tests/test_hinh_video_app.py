"""Kiểm thử màn hình tạo từng cảnh bằng dữ liệu tạm; chặn toàn bộ gọi mạng."""
from __future__ import annotations

import os
import tempfile
import threading
import time
import unittest
import wave
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication, QMessageBox
    from PySide6.QtGui import QColor, QImage
    CO_QT = True
except ImportError:
    CO_QT = False


@unittest.skipUnless(CO_QT, "chưa cài PySide6")
class TestHopHinhVideo(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        from whatif.project import DuAn
        from whatif.app import hinh_video as ui
        self.ui = ui
        self.tam = tempfile.TemporaryDirectory()
        self.addCleanup(self.tam.cleanup)
        self.env = patch.dict(os.environ, {"WHATIF_DU_AN": self.tam.name})
        self.env.start(); self.addCleanup(self.env.stop)
        self.network = patch("urllib.request.urlopen", side_effect=AssertionError("Test không được gọi mạng"))
        self.network.start(); self.addCleanup(self.network.stop)
        self.socket = patch("socket.create_connection", side_effect=AssertionError("Test không được mở kết nối"))
        self.socket.start(); self.addCleanup(self.socket.stop)
        self.cau_hinh = {"hinh_video": {"nha_cung_cap": "mock"},
                        "giong": {"nha_cung_cap": "mock", "toc_do": 1.0},
                        "chung": {"so_lan_thu_lai": 0, "chay_song_song": 1}}
        self.da = DuAn("test-ui", self.cau_hinh, tao_moi=True)
        self.da.luu({"nhan_vat": [{"id": "ban", "ten": "Nhân vật", "mo_ta_hinh": "A cartoon runner."}],
                     "dao_cu": [], "canh": [
                         {"id": "S001", "loi_doc": "Bạn chạy trên đường.", "nhan_vat": [], "dao_cu": [],
                          "keyframe_prompt": "A runner on a road.", "motion_prompt": "The runner moves forward."},
                         {"id": "S002", "loi_doc": "Bạn nhìn phía trước.", "nhan_vat": [], "dao_cu": [],
                          "keyframe_prompt": "A runner looks ahead.", "motion_prompt": "Slow push in."}]})
        self.questions = patch.object(QMessageBox, "question", return_value=QMessageBox.Yes)
        self.questions.start(); self.addCleanup(self.questions.stop)
        self.warnings = patch.object(QMessageBox, "warning")
        self.warn = self.warnings.start(); self.addCleanup(self.warnings.stop)
        # Giá cố định: việc mở UI không cần key hoặc provider thật.
        self.provider = patch.object(ui, "lay_media")
        self.fake_provider = self.provider.start(); self.addCleanup(self.provider.stop)
        self.fake_provider.return_value.uoc_tinh.return_value = 0.0
        self.old_job = patch.object(ui.media, "video_co_task_cu", return_value=False)
        self.old_job.start(); self.addCleanup(self.old_job.stop)
        self.dialogs = []
        self.addCleanup(self._dong)

    def _dong(self):
        for d in self.dialogs:
            if d.viec:
                d.viec.wait(3000)
                self.app.processEvents()
            d.reject(); d.deleteLater()
        self.app.processEvents()

    def _hop(self, loai="canh", ma="S001"):
        d = self.ui.HopHinhVideo(None, self.da, loai, ma)
        self.dialogs.append(d)
        return d

    def _doi(self, d):
        deadline = time.monotonic() + 5
        while d.viec is not None and time.monotonic() < deadline:
            self.app.processEvents(); time.sleep(0.005)
        self.assertIsNone(d.viec)

    def _anh(self):
        p = Path(self.tam.name) / "input.png"
        img = QImage(320, 180, QImage.Format_RGB32); img.fill(QColor("#719ca8")); img.save(str(p))
        return p

    def _giong(self):
        from whatif.buoc.giong import _chu_ky
        p = self.da.p("am_thanh", "S001.wav")
        with wave.open(str(p), "wb") as f:
            f.setnchannels(1); f.setsampwidth(2); f.setframerate(8000); f.writeframes(b"\x00\x00" * 16000)
        c = self.da.kh["canh"][0]
        c.update(am_thanh="am_thanh/S001.wav", am_thanh_ky=_chu_ky(self.da.ch, c["loi_doc"]), thoi_luong=2)
        self.da.luu()

    def _them_tham_chieu(self):
        self.da.kh["dao_cu"] = [{"id": "dep", "ten": "Dép tổ ong", "mo_ta_hinh": "Green rubber sandals."}]
        self.da.kh["canh"][0].update(nhan_vat=["ban"], dao_cu=["dep"])
        self.da.luu()

    def test_chon_anh_mau_luu_mo_lai_va_uoc_tinh_dung_so_anh(self):
        self._them_tham_chieu()
        d = self._hop()
        self.assertEqual(d._tham_chieu_chon(), {"nhan_vat": ["ban"], "dao_cu": ["dep"]})
        self.assertFalse(d._dirty())
        d.tham_chieu.item(1).setCheckState(Qt.Unchecked)
        self.assertTrue(d._dirty())
        self.assertIn("1 ảnh mẫu", d.tham_chieu_info.text())
        self.assertIn("1 mục mô tả bằng chữ", d.tham_chieu_info.text())
        self.fake_provider.return_value.uoc_tinh.reset_mock()
        d._gia("anh")
        self.fake_provider.return_value.uoc_tinh.assert_called_once_with("anh", so_tham_chieu=1, giay=d.giay.value())
        self.assertTrue(d._luu())
        self.assertFalse(d._dirty())
        self.da._kh = None
        h = self._hop()
        self.assertEqual(h._tham_chieu_chon(), {"nhan_vat": ["ban"], "dao_cu": []})
        self.assertEqual(self.da.kh["canh"][0]["dao_cu"], ["dep"])
        self.assertEqual(self.da.kh["canh"][1]["nhan_vat"], [])
        self.warn.assert_not_called()

    def test_tai_lai_mo_nhan_vat_va_tao_giong_giu_cac_o_tick_chua_luu(self):
        self._them_tham_chieu()
        d = self._hop()
        d.tham_chieu.item(1).setCheckState(Qt.Unchecked)
        d.tham_chieu.setCurrentRow(1)
        d.prompt.setPlainText("Prompt đang sửa bằng tiếng Việt.")
        d._nap()
        with patch.object(self.ui, "HopHinhVideo") as child:
            d._mo_tham_chieu()
            child.assert_called_once_with(d, self.da, "dao_cu", "dep")
            child.return_value.exec.assert_called_once()
        with patch("whatif.buoc.giong.giong", side_effect=lambda *_args, **_kwargs: self._giong()):
            d._tao_giong(); self._doi(d)
        self.assertEqual(d._tham_chieu_chon(), {"nhan_vat": ["ban"], "dao_cu": []})
        self.assertEqual(d.tham_chieu.currentRow(), 1)
        self.assertEqual(d.prompt.toPlainText(), "Prompt đang sửa bằng tiếng Việt.")
        self.assertTrue(d._dirty())
        self.assertNotIn("tham_chieu_anh", self.da.kh["canh"][0])
        self.warn.assert_not_called()

    def test_doi_tick_chan_duyet_video_va_giu_anh_cu(self):
        self._them_tham_chieu()
        source = self._anh()
        for loai, ma in (("nhan_vat", "ban"), ("dao_cu", "dep"), ("canh", "S001")):
            self.ui.media.nhap_anh(self.da, loai, ma, source)
            self.ui.media.duyet_anh(self.da, loai, ma)
        self._giong()
        d = self._hop()
        old = self.ui.media.ban_dang_chon(self.da, "canh", "S001")
        self.assertTrue(d.n_video.isEnabled())
        d.tham_chieu.item(1).setCheckState(Qt.Unchecked)
        self.assertFalse(d.n_duyet.isEnabled())
        self.assertFalse(d.n_video.isEnabled())
        d.tham_chieu.item(1).setCheckState(Qt.Checked)
        self.assertFalse(d._dirty())
        self.assertTrue(d.n_video.isEnabled())
        d.tham_chieu.item(1).setCheckState(Qt.Unchecked)
        self.assertTrue(d._luu())
        self.assertFalse(self.ui.media.anh_da_duyet(self.da, "canh", "S001"))
        self.assertFalse(d.n_video.isEnabled())
        self.assertEqual(self.ui.media.ban_dang_chon(self.da, "canh", "S001"), old)
        self.assertTrue(self.da.p(old["file"]).is_file())

    def test_tao_anh_luu_tick_truoc_khi_goi_va_cho_phep_bo_het_mau(self):
        self._them_tham_chieu()
        d = self._hop()
        for i in range(d.tham_chieu.count()): d.tham_chieu.item(i).setCheckState(Qt.Unchecked)
        def tao(da, loai, ma):
            da._kh = None
            self.assertEqual(da.kh["canh"][0]["tham_chieu_anh"], {"nhan_vat": [], "dao_cu": []})
            return {}
        with patch.object(self.ui.media, "tao_anh", side_effect=tao) as create:
            d._tao_anh(); self._doi(d)
            create.assert_called_once_with(self.da, "canh", "S001")
        self.assertFalse(d._dirty())
        self.assertIn("0 ảnh mẫu", d.tham_chieu_info.text())
        self.warn.assert_not_called()

    def test_nhap_anh_can_duyet_va_giong_truoc_video(self):
        d = self._hop()
        self.assertFalse(d.n_video.isEnabled())
        self.ui.media.nhap_anh(self.da, "canh", "S001", self._anh()); d._nap()
        self.assertTrue(d.n_duyet.isEnabled())
        self.assertFalse(d.n_video.isEnabled())
        d._duyet()
        self.assertFalse(d.n_video.isEnabled())
        self._giong(); d._nap()
        self.assertTrue(d.n_video.isEnabled())
        d.prompt.setPlainText("Different image composition.")
        self.assertFalse(d.n_duyet.isEnabled())
        self.assertFalse(d.n_video.isEnabled())
        d._luu()
        self.assertFalse(self.ui.media.anh_da_duyet(self.da, "canh", "S001"))

    def test_mot_nut_chi_goi_mot_buoc_va_dung_canh(self):
        d = self._hop()
        with patch.object(self.ui.media, "tao_anh", return_value={}) as anh, \
             patch.object(self.ui.media, "tao_video") as video, \
             patch.object(self.ui.media, "ghep_xem_truoc") as ghep:
            d._tao_anh(); self._doi(d)
            anh.assert_called_once_with(self.da, "canh", "S001")
            video.assert_not_called(); ghep.assert_not_called()
        self.assertNotIn("media", self.da.kh["canh"][1])

    def test_khoa_sua_va_dong_khi_worker_dang_chay(self):
        self._them_tham_chieu()
        d = self._hop(); d.show()
        release = threading.Event()
        self.addCleanup(release.set)
        d._chay("Thử", lambda: release.wait(3))
        self.assertIsNotNone(d.viec)
        self.assertFalse(d.prompt.isEnabled())
        self.assertFalse(d.n_dong.isEnabled())
        self.assertFalse(d.tham_chieu.isEnabled())
        self.assertFalse(d.n_tham_chieu.isEnabled())
        d.reject()
        self.assertTrue(d.isVisible())
        release.set(); self._doi(d)
        self.assertTrue(d.prompt.isEnabled())
        self.assertTrue(d.n_dong.isEnabled())
        self.assertTrue(d.tham_chieu.isEnabled())
        self.assertTrue(d.n_tham_chieu.isEnabled())

    def test_gia_khong_ro_khong_goi_la_mien_phi(self):
        self.da.ch["hinh_video"]["nha_cung_cap"] = "9router"
        d = self._hop("nhan_vat", "ban")
        self.assertIn("chưa đặt giá", d.gia.text())
        self.assertNotIn("không tốn tiền", d.che_do.text())

    def test_apimart_bao_gia_truoc_xac_nhan_huy_khong_tao_video(self):
        self.da.ch["hinh_video"].update(nha_cung_cap="9router", video_nha_cung_cap="apimart")
        d = self._hop()
        self.assertEqual(d.giay.minimum(), 5)
        with patch("whatif.providers.apimart_media.ApiMartMedia.lay_gia", return_value=.123) as quote, \
             patch.object(self.ui.media, "tao_video") as video, \
             patch.object(QMessageBox, "question", return_value=QMessageBox.No) as confirm:
            d._tao_video(); self._doi(d)
            quote.assert_called_once_with(5)
            self.assertIn("0.1230", confirm.call_args.args[2])
            video.assert_not_called()

    def test_apimart_khoa_giao_dien_khi_lay_gia_va_khong_gui_khi_loi(self):
        self.da.ch["hinh_video"].update(nha_cung_cap="9router", video_nha_cung_cap="apimart")
        d = self._hop(); d.show()
        release = threading.Event(); self.addCleanup(release.set)
        def quote(_):
            release.wait(3)
            raise RuntimeError("APIMart chưa chấp nhận khóa")
        with patch("whatif.providers.apimart_media.ApiMartMedia.lay_gia", side_effect=quote) as get, \
             patch.object(self.ui.media, "tao_video") as video:
            d._tao_video(); d._tao_video(); d.reject()
            self.assertTrue(d.isVisible())
            self.assertFalse(d.prompt.isEnabled())
            release.set(); self._doi(d)
            get.assert_called_once()
            video.assert_not_called()
        self.assertTrue(d.prompt.isEnabled())

    def test_apimart_gia_da_xac_nhan_duoc_truyen_den_luot_tao(self):
        self.da.ch["hinh_video"].update(nha_cung_cap="9router", video_nha_cung_cap="apimart")
        d = self._hop()
        with patch("whatif.providers.apimart_media.ApiMartMedia.lay_gia", return_value=.12), \
             patch.object(self.ui.media, "tao_video", return_value={}) as video:
            d._tao_video(); self._doi(d)
            video.assert_called_once_with(self.da, "S001", 5)
        self.assertEqual(self.da.ch["hinh_video"]["apimart"]["gia_da_xac_nhan_usd"], .12)

    def test_apimart_tiep_tuc_task_cu_khong_phu_thuoc_api_gia(self):
        self.da.ch["hinh_video"].update(nha_cung_cap="9router", video_nha_cung_cap="apimart")
        d = self._hop()
        with patch.object(self.ui.media, "video_co_task_cu", return_value=True), \
             patch("whatif.providers.apimart_media.ApiMartMedia.lay_gia", side_effect=AssertionError("Không lấy giá mới")), \
             patch.object(self.ui.media, "tao_video", return_value={}) as video:
            d._tao_video(); self._doi(d)
            video.assert_called_once_with(self.da, "S001", 5)

    def test_prompt_video_day_du_khong_can_anh_va_sua_tao_truc_tiep(self):
        self.da.ch["hinh_video"]["video_dau_vao"] = "prompt"
        self.da.kh["canh"][0]["nhan_vat"] = ["ban"]
        self.da.luu(); self._giong()
        d = self._hop(); d.show()
        self.assertTrue(d.tu_prompt)
        self.assertFalse(d.tabs.isTabVisible(0))
        self.assertTrue(d.n_anh.isHidden())
        self.assertTrue(d.motion.isHidden())
        self.assertFalse(d.tham_chieu.isVisible())
        self.assertIn("A cartoon runner.", d.prompt.toPlainText())
        self.assertIn("A runner on a road.", d.prompt.toPlainText())
        self.assertTrue(d.n_video.isEnabled())
        old_frame = self.da.kh["canh"][0]["keyframe_prompt"]
        custom = d.prompt.toPlainText() + " Máy quay theo sát bàn chân."
        d.prompt.setPlainText(custom)
        self.assertTrue(d.n_video.isEnabled())
        with patch.object(self.ui.media, "tao_video", return_value={}) as create:
            d._tao_video(); self._doi(d)
            create.assert_called_once()
        self.assertEqual(self.ui.media.prompt_video_day_du(self.da, "S001"), custom)
        self.assertEqual(self.da.kh["canh"][0]["keyframe_prompt"], old_frame)
        self.assertFalse(self.ui.media.cac_ban(self.da, "canh", "S001"))
        again = self._hop()
        self.assertEqual(again.prompt.toPlainText(), custom)
        again.n_ghep_prompt.click(); again._luu()
        self.assertNotIn("video_prompt", self.da.kh["canh"][0])

    def test_apimart_prompt_xac_nhan_khong_noi_upload_anh(self):
        self.da.ch["hinh_video"].update(nha_cung_cap="9router", video_nha_cung_cap="apimart", video_dau_vao="prompt")
        d = self._hop()
        with patch("whatif.providers.apimart_media.ApiMartMedia.lay_gia", return_value=.123), \
             patch.object(self.ui.media, "tao_video") as video, \
             patch.object(QMessageBox, "question", return_value=QMessageBox.No) as confirm:
            d._tao_video(); self._doi(d)
            self.assertIn("prompt video", confirm.call_args.args[2])
            self.assertNotIn("tải lên", confirm.call_args.args[2])
            self.assertNotIn("lưu ảnh", confirm.call_args.args[2])
            video.assert_not_called()

    def test_giong_ai_tao_video_khong_can_tts_va_phat_nguyen_clip(self):
        self.da.ch["hinh_video"].update(video_dau_vao="prompt", video_am_thanh="ai")
        d = self._hop(); d.show()
        self.assertTrue(d.n_video.isEnabled())
        self.assertEqual(d.n_video.text(), "Tạo video và giọng")
        for nut in (d.n_giong, d.n_nghe, d.n_ghep, d.n_xem_truoc):
            self.assertTrue(nut.isHidden())
        self.assertIn(self.da.kh["canh"][0]["loi_doc"], d.prompt.toPlainText())
        self.assertNotIn("Không thêm lời thoại", d.prompt.toPlainText())
        d.prompt.setPlainText("Người que chạy mệt trên đường phố.")
        with patch.object(self.ui.media, "tao_video", return_value={}) as video, \
             patch("whatif.buoc.giong.giong", side_effect=AssertionError("Không gọi TTS")), \
             patch.object(self.ui.media, "ghep_xem_truoc", side_effect=AssertionError("Không ghép giọng")):
            d._tao_video(); self._doi(d)
            video.assert_called_once_with(self.da, "S001", d.giay.value())
        self.assertIn("Người que chạy mệt", d.prompt.toPlainText())
        self.assertIn(self.da.kh["canh"][0]["loi_doc"], d.prompt.toPlainText())
        self.assertFalse(d._dirty())
        with patch.object(self.ui.media, "ban_dang_chon", return_value={"file": "media/native.mp4"}), \
             patch.object(d, "_phat") as phat:
            d._phat_clip()
            phat.assert_called_once_with(self.da.p("media/native.mp4").resolve(), True)

    def test_giong_ai_khong_bi_chan_boi_giong_cu_nhung_can_loi_doc(self):
        self.da.ch["hinh_video"].update(video_dau_vao="prompt", video_am_thanh="ai")
        self._giong()
        self.da.kh["canh"][0]["thoi_luong"] = 20
        self.da.luu()
        d = self._hop()
        self.assertTrue(d.n_video.isEnabled())
        self.assertNotIn("15 giây", d.giong_info.text())
        self.da.kh["canh"][0]["loi_doc"] = ""
        self.da.luu(); d._cap_nhat_nut()
        self.assertFalse(d.n_video.isEnabled())
        self.assertIn("chưa có lời đọc", d.trang_thai_video.text())

    def test_hien_chi_dan_phan_tich_va_de_xuat_thoi_luong_khi_tao_video(self):
        self.da.ch["hinh_video"].update(video_dau_vao="prompt", video_am_thanh="ai")
        c = self.da.kh["canh"][0]
        c.update(dien_xuat="Vai sụp, chân nặng và bước chạy mất nhịp.",
                 giong_doc="Giọng trầm; nhấn chậm cuối câu.", cam_xuc="cang_thang", thoi_luong_goi_y=8)
        self.da.luu()
        d = self._hop()
        self.assertEqual(d.giay.value(), 8)
        self.assertIn(c["dien_xuat"], d.prompt.toPlainText())
        self.assertIn(c["giong_doc"], d.prompt.toPlainText())
        self.assertTrue(d.n_video.isEnabled())
        with patch.object(self.ui.media, "tao_video", return_value={}) as create:
            d._tao_video(); self._doi(d)
            create.assert_called_once_with(self.da, "S001", 8)
        self.assertFalse(d._dirty())


if __name__ == "__main__":
    unittest.main()
