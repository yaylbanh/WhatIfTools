"""Kiểm thử app giao diện: sửa config.toml giữ chú thích, và chạy thử cửa sổ chính không cần màn hình."""
from __future__ import annotations

import os
import copy
import sys
import tempfile
import time
import tomllib
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

GOC = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(GOC))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from whatif.app.cai_dat import sua_toml  # noqa: E402

try:
    import PySide6  # noqa: F401
    CO_QT = True
except ImportError:
    CO_QT = False


class TestSuaToml(unittest.TestCase):
    def test_sua_giu_chu_thich_va_doc_lai_duoc(self):
        tm = tempfile.TemporaryDirectory(); self.addCleanup(tm.cleanup)
        tam = Path(tm.name) / "c.toml"
        tam.write_text('[phan_tich.9router]\nmodel = "test-analysis" # ĐIỀN tên model\n'
                       '[giong]\ntoc_do = 1.0\n[chung]\nngan_sach_moi_video_usd = 10.0\n', encoding="utf-8")
        sua_toml("phan_tich.9router", "model", 'cx/model "x"', tam)
        sua_toml("giong", "toc_do", 1.1, tam)
        sua_toml("chung", "ngan_sach_moi_video_usd", 20.5, tam)
        sua_toml("giong.elevenlabs", "khoa_moi", "abc", tam)
        d = tomllib.loads(tam.read_text(encoding="utf-8"))
        self.assertEqual(d["phan_tich"]["9router"]["model"], 'cx/model "x"')
        self.assertEqual(d["giong"]["toc_do"], 1.1)
        self.assertEqual(d["chung"]["ngan_sach_moi_video_usd"], 20.5)
        self.assertEqual(d["giong"]["elevenlabs"]["khoa_moi"], "abc")
        self.assertIn("# ĐIỀN tên model", tam.read_text(encoding="utf-8"))


class _AppCoLap(unittest.TestCase):
    """Không lấy cấu hình cá nhân, khóa thật hoặc kết nối mạng khi chạy test UI."""

    def setUp(self):
        from PySide6.QtWidgets import QApplication, QMessageBox
        from whatif.app import cai_dat, cua_so
        from whatif import config
        self.app = QApplication.instance() or QApplication([])
        self.tam = tempfile.TemporaryDirectory(); self.addCleanup(self.tam.cleanup)
        self.ch = {"chung": {"ngan_sach_moi_video_usd": 20, "chay_song_song": 2, "so_lan_thu_lai": 0},
                   "phan_tich": {"nha_cung_cap": "9router", "9router": {"model": "test-analysis"}},
                   "giong": {"nha_cung_cap": "vbee", "toc_do": 1.0,
                             "vbee": {"voice_id": "test-voice-fixture"}},
                   "hinh_video": {"nha_cung_cap": "9router", "9router": {"model": "test-image"}}}

        def doc_gia(duong_dan=None, mock=False):
            ch = copy.deepcopy(self.ch)
            if mock:
                for muc in ("phan_tich", "giong", "hinh_video"): ch[muc]["nha_cung_cap"] = "mock"
            return ch

        env = {k: "" for k in cai_dat.KHOA_APP}
        env["WHATIF_DU_AN"] = self.tam.name
        for p in (patch.dict(os.environ, env),
                  patch.object(config, "doc_env", side_effect=AssertionError("Không đọc .env thật trong test")),
                  patch.object(config, "doc_cau_hinh", side_effect=doc_gia),
                  patch.object(cua_so, "doc_cau_hinh", side_effect=doc_gia),
                  patch.object(cai_dat, "doc_khoa", return_value={k: "" for k in cai_dat.KHOA_APP}),
                  patch.object(cai_dat, "CONFIG", Path(self.tam.name) / "config.toml"),
                  patch.object(cai_dat, "ENV", Path(self.tam.name) / ".env"),
                  patch("urllib.request.urlopen", side_effect=AssertionError("Test không được gọi mạng")),
                  patch("socket.create_connection", side_effect=AssertionError("Test không được mở kết nối")),
                  patch.object(QMessageBox, "information"), patch.object(QMessageBox, "warning")):
            p.start(); self.addCleanup(p.stop)
        self.cua_so = []
        self.addCleanup(self._dong)

    def _dong(self):
        for w in self.cua_so:
            if w.viec:
                w.viec.wait(5000); self.app.processEvents()
            w.close(); w.deleteLater()
        self.app.processEvents()


@unittest.skipUnless(CO_QT, "chưa cài PySide6")
class TestCuaSo(_AppCoLap):
    def test_start_9router_khong_can_du_an_chay_nen_va_khong_goi_ai(self):
        import threading
        from whatif.app.cua_so import CuaSoChinh, QMessageBox
        w = CuaSoChinh(); self.cua_so.append(w)
        self.assertIsNone(w.da)
        self.ch["phan_tich"]["9router"]["base_url"] = "http://127.0.0.1:20222/v1"
        w.che_do_thu.setChecked(True)
        actions = w.thanh_cong_cu.actions()
        self.assertEqual(actions[actions.index(w.a_start_9router) + 1].text(), "Kiểm tra 9Router")
        release = threading.Event()
        started = threading.Event()
        worker_thread = []
        def start(url):
            worker_thread.append(threading.get_ident())
            started.set(); release.wait(3)
            return "Đã khởi động 9Router tại http://127.0.0.1:20222."
        with patch("whatif.router_runtime.start_local_router", side_effect=start) as runtime, \
             patch("whatif.providers.llm.NineRouter.hoi", side_effect=AssertionError("Không gọi AI")), \
             patch.object(QMessageBox, "information") as info:
            try:
                w.a_start_9router.trigger()
                self.assertTrue(started.wait(1))
                self.assertFalse(w.a_start_9router.isEnabled())
                self.assertNotEqual(worker_thread[0], threading.get_ident())
                w._start_9router()  # gọi lặp lúc đang chạy không khởi động lần hai
                runtime.assert_called_once_with("http://127.0.0.1:20222/v1")
                self.app.processEvents()
            finally:
                release.set()
                end = time.monotonic() + 5
                while w.viec and time.monotonic() < end:
                    self.app.processEvents(); time.sleep(.005)
            self.assertIsNone(w.viec)
            self.assertTrue(w.a_start_9router.isEnabled())
            self.assertIn("Đã khởi động", info.call_args.args[2])

    def test_start_9router_url_mac_dinh_va_bao_loi_nha_khoa(self):
        from whatif.app.cua_so import CuaSoChinh, QMessageBox
        from whatif.config import LoiCauHinh
        w = CuaSoChinh(); self.cua_so.append(w)
        with patch("whatif.router_runtime.start_local_router", side_effect=LoiCauHinh("Chưa tìm thấy 9Router")) as runtime, \
             patch.object(QMessageBox, "warning") as warning:
            w.a_start_9router.trigger()
            end = time.monotonic() + 5
            while w.viec and time.monotonic() < end:
                self.app.processEvents(); time.sleep(.005)
            runtime.assert_called_once_with("http://localhost:20128/v1")
            self.assertIsNone(w.viec)
            self.assertTrue(w.a_start_9router.isEnabled())
            self.assertIn("Chưa tìm thấy 9Router", warning.call_args.args[2])
            self.assertIn("Chưa tìm thấy 9Router", w.nhat_ky.toPlainText())

    def test_giong_ai_huong_dan_va_sua_loi_gui_vao_prompt_moi(self):
        from whatif.app.cua_so import CuaSoChinh
        from whatif.project import DuAn
        self.ch["hinh_video"].update(video_dau_vao="prompt", video_am_thanh="ai", video_nha_cung_cap="apimart")
        da = DuAn.tao("thu", GOC / "sources" / "kich-ban-xe-buyt-19.md", self.ch)
        da.luu({"nhan_vat": [], "dao_cu": [],
                "canh": [{"id": "S001", "doan": 1, "hang": "hero", "loi_doc": "Bạn đang chạy.",
                          "nhan_vat": [], "dao_cu": [], "keyframe_prompt": "Con đường.",
                          "motion_prompt": "Chạy về phía trước."}]})
        w = CuaSoChinh(); self.cua_so.append(w)
        w._nap_ds_du_an(chon="thu")
        self.assertEqual(w.huong_dan_media.text(), "Prompt và lời đọc → Tạo video có giọng")
        self.assertIn("Bạn đang chạy.", w.bang.item(0, 10).text())
        w.bang.item(0, 8).setText("✓")
        w.bang.item(0, 3).setText("Chân bạn nặng như bê tông.")
        self.assertIn("Chân bạn nặng như bê tông.", w.bang.item(0, 10).text())
        self.assertNotIn("Bạn đang chạy.", w.bang.item(0, 10).text())
        self.assertEqual(w.bang.item(0, 8).text(), "—")
        self.assertIn("gửi lời đọc mới cho AI", w.statusBar().currentMessage())
        self.assertNotIn("Tạo giọng", w.statusBar().currentMessage())
        self.assertEqual(DuAn("thu", self.ch).kh["canh"][0]["loi_doc"], "Chân bạn nặng như bê tông.")

    def test_canh_tu_prompt_an_anh_va_hien_prompt_day_du(self):
        from whatif.app.cua_so import CuaSoChinh
        from whatif.project import DuAn
        self.ch["hinh_video"].update(video_dau_vao="prompt", video_nha_cung_cap="apimart", phong_cach="Người que màu phẳng.")
        da = DuAn.tao("thu", GOC / "sources" / "kich-ban-xe-buyt-19.md", self.ch)
        da.luu({"nhan_vat": [{"id": "ban", "ten": "Bạn", "mo_ta_hinh": "Áo xanh, đầu tròn."}], "dao_cu": [],
                "canh": [{"id": "S001", "doan": 1, "hang": "hero", "loi_doc": "Bạn đang chạy.",
                          "nhan_vat": ["ban"], "dao_cu": [], "keyframe_prompt": "Đường đua buổi sáng.",
                          "motion_prompt": "Chạy về phía trước."}]})
        w = CuaSoChinh(); self.cua_so.append(w)
        w._nap_ds_du_an(chon="thu")
        w.show_prompt_video.setChecked(True)
        self.assertTrue(w.show_prompt_anh.isHidden())
        self.assertTrue(w.bang.isColumnHidden(7))
        self.assertTrue(w.bang.isColumnHidden(9))
        self.assertFalse(w.bang.isColumnHidden(10))
        self.assertIn("Áo xanh, đầu tròn.", w.bang.item(0, 10).text())
        self.assertIn("Người que màu phẳng.", w.bang.item(0, 10).text())
        self.assertIn("Tạo video", w.n_lam_canh.text())
        self.assertIn("Ghép giọng", w.huong_dan_media.text())
        self.ch["hinh_video"]["video_dau_vao"] = "anh"
        w._ve_lai()
        self.assertFalse(w.show_prompt_anh.isHidden())
        self.assertFalse(w.bang.isColumnHidden(7))

    def test_tao_anh_tai_cho_khoa_du_an_va_dong_app(self):
        import threading
        from whatif.app.cua_so import CuaSoChinh
        from whatif.config import doc_cau_hinh
        from whatif.project import DuAn
        da = DuAn.tao("thu", GOC / "sources" / "kich-ban-xe-buyt-19.md", doc_cau_hinh())
        da.luu({"nhan_vat": [{"id": "a", "ten": "A", "mo_ta_hinh": "Nhân vật A"}], "dao_cu": [], "canh": []})
        w = CuaSoChinh(); self.cua_so.append(w); w.show()
        release = threading.Event()
        try:
            w._anh_tham_chieu()
            self.assertIs(w.tabs.currentWidget(), w.thu_vien_nv)
            w.thu_vien_nv._chay("Test ảnh", lambda: release.wait(3))
            self.assertFalse(w.ds_du_an.isEnabled())
            self.assertFalse(w.thanh_cong_cu.isEnabled())
            w.close(); self.assertTrue(w.isVisible())
        finally:
            release.set()
            end = time.monotonic() + 5
            while w.thu_vien_nv.viec and time.monotonic() < end:
                self.app.processEvents(); time.sleep(.005)
        self.assertIsNone(w.thu_vien_nv.viec)
        self.assertTrue(w.ds_du_an.isEnabled())
        self.assertTrue(w.thanh_cong_cu.isEnabled())

    def test_tao_phan_tich_giong_bang_che_do_thu(self):
        from whatif.app.cua_so import CuaSoChinh
        from whatif.config import doc_cau_hinh
        from whatif.project import DuAn
        DuAn.tao("thu", GOC / "sources" / "kich-ban-xe-buyt-19.md", doc_cau_hinh())
        w = CuaSoChinh()
        self.cua_so.append(w)
        w._nap_ds_du_an(chon="thu")
        w.che_do_thu.setChecked(True)

        def doi():
            viec = w.viec
            t = time.monotonic()
            while w.viec is not None and time.monotonic() - t < 20:
                self.app.processEvents(); time.sleep(0.02)
            self.assertIsNone(w.viec, "Việc mock không hoàn thành")
            if viec: self.assertTrue(viec.wait(1000))

        w._phan_tich(False); doi()
        self.assertGreater(w.bang.rowCount(), 100)
        from PySide6.QtWidgets import QAbstractItemView
        kieu_sua = w.bang.editTriggers()
        self.assertNotEqual(kieu_sua, QAbstractItemView.NoEditTriggers)
        loi_cu = w.da.kh["canh"][0]["loi_doc"]
        w._giong(False)
        # đang chạy: khóa sửa bảng; nếu vẫn lọt chỗ sửa thì trả lại lời cũ, không lưu
        self.assertEqual(w.bang.editTriggers(), QAbstractItemView.NoEditTriggers)
        w.bang.item(0, 3).setText("Sửa lúc đang chạy")
        self.assertEqual(w.bang.item(0, 3).text(), loi_cu)
        self.assertEqual(w.da.kh["canh"][0]["loi_doc"], loi_cu)
        doi()
        self.assertEqual(w.bang.editTriggers(), kieu_sua)  # xong thì mở lại
        self.assertTrue(all(w.bang.item(r, 6).text() == "✓" for r in range(w.bang.rowCount())))


@unittest.skipUnless(CO_QT, "chưa cài PySide6")
class TestNgheToanBo(_AppCoLap):
    def _tao(self):
        import wave
        from whatif.app.cua_so import CuaSoChinh
        from whatif.project import DuAn
        da = DuAn("nghe-full", self.ch, tao_moi=True)
        canh = []
        # Thứ tự trong kế hoạch là thứ tự kịch bản, không sắp xếp lại theo mã.
        for ma in ("S003", "S001", "S002"):
            rel = f"am_thanh/{ma}.wav"
            with wave.open(str(da.p(rel)), "wb") as f:
                f.setnchannels(1); f.setsampwidth(2); f.setframerate(8000)
                f.writeframes(b"\x00\x00" * 800)
            canh.append({"id": ma, "doan": 1, "hang": "nen", "loi_doc": ma,
                         "nhan_vat": [], "dao_cu": [], "am_thanh": rel, "thoi_luong": .1})
        da.luu({"nhan_vat": [], "dao_cu": [], "canh": canh})
        w = CuaSoChinh(); self.cua_so.append(w)
        w.nguoi_phat = MagicMock()
        return w, da

    def test_phat_dung_thu_tu_va_ket_thuc_khong_sua_du_an(self):
        from whatif.app.cua_so import QMediaPlayer
        w, da = self._tao()
        before = da.ke_hoach_file.read_bytes()
        w.n_nghe_full.click()
        for i, ma in enumerate(("S003", "S001", "S002"), 1):
            self.assertEqual(Path(w.nguoi_phat.setSource.call_args.args[0].toLocalFile()).stem, ma)
            self.assertIn(f"{i}/3", w.tinh_trang_nghe.text())
            w._trang_thai_phat(QMediaPlayer.EndOfMedia)
        self.assertEqual(w.nguoi_phat.play.call_count, 3)
        self.assertIn("Đã nghe hết 3 cảnh", w.tinh_trang_nghe.text())
        w._trang_thai_phat(QMediaPlayer.EndOfMedia)
        self.assertEqual(w.nguoi_phat.play.call_count, 3)
        self.assertEqual(da.ke_hoach_file.read_bytes(), before)

    def test_dung_va_nghe_rieng_khong_chay_tiep_hang_cu(self):
        from whatif.app.cua_so import QMediaPlayer
        w, _ = self._tao()
        w._nghe_toan_bo(); w.n_dung.click()
        w._trang_thai_phat(QMediaPlayer.EndOfMedia)
        self.assertEqual(w.nguoi_phat.play.call_count, 1)
        w._nghe_toan_bo(); w.bang.selectRow(1); w._nghe()
        self.assertFalse(w._hang_phat)
        self.assertEqual(Path(w.nguoi_phat.setSource.call_args.args[0].toLocalFile()).stem, "S001")
        w._trang_thai_phat(QMediaPlayer.EndOfMedia)
        self.assertEqual(w.nguoi_phat.play.call_count, 3)
        w._nghe_toan_bo(); w._mo_du_an("nghe-full")
        w._trang_thai_phat(QMediaPlayer.EndOfMedia)
        self.assertFalse(w._hang_phat)
        self.assertEqual(w.nguoi_phat.play.call_count, 4)

    def test_thieu_file_khong_phat_ban_thieu_canh(self):
        w, da = self._tao()
        da.p("am_thanh/S001.wav").unlink()
        w._nghe_toan_bo()
        w.nguoi_phat.play.assert_not_called()
        self.assertIn("1 cảnh thiếu", w.tinh_trang_nghe.text())

    def test_loi_phat_dung_hang_va_bao_dung_canh(self):
        from whatif.app.cua_so import QMediaPlayer
        w, _ = self._tao()
        w._nghe_toan_bo()
        w._loi_phat(QMediaPlayer.FormatError, "File hỏng")
        self.assertIn("S003", w.tinh_trang_nghe.text())
        self.assertIn("File hỏng", w.tinh_trang_nghe.text())
        w._trang_thai_phat(QMediaPlayer.EndOfMedia)
        self.assertEqual(w.nguoi_phat.play.call_count, 1)
        self.assertFalse(w._hang_phat)

    def test_dung_nha_nguon_va_khoa_nghe_khi_tao_giong(self):
        import threading
        w, _ = self._tao()
        w._nghe_toan_bo(); w._dung_nghe()
        self.assertTrue(w.nguoi_phat.setSource.call_args.args[0].isEmpty())
        release = threading.Event()
        try:
            w._chay("Tạo giọng", lambda: release.wait(3))
            self.assertFalse(w.n_nghe.isEnabled())
            self.assertFalse(w.n_nghe_full.isEnabled())
            w._them_nhat_ky("Giọng đọc (vbee): 3/191 cảnh cần tạo")
            w._them_nhat_ky("  ✓ giọng S002 (1/3)")
            w._them_nhat_ky("  ✗ giọng S003: File lỗi")
            self.assertEqual(w.tien_do.maximum(), 3)
            self.assertEqual(w.tien_do.value(), 2)
            self.assertIn("lỗi 1", w.tien_do.format())
        finally:
            release.set()
            end = time.monotonic() + 5
            while w.viec and time.monotonic() < end:
                self.app.processEvents(); time.sleep(.005)
        self.assertTrue(w.n_nghe.isEnabled())


@unittest.skipUnless(CO_QT, "chưa cài PySide6")
class TestCaiDatGiong(_AppCoLap):
    def test_chi_hien_o_cua_nha_dang_chon_va_bao_o_trong(self):
        import whatif.app.cua_so as cs
        h = cs.HopCaiDat(None)
        self.cua_so.append(h)
        h.g_nha.setCurrentIndex(h.g_nha.findData("vbee"))
        self.assertEqual(h.trang.currentIndex(), h.g_nha.currentIndex())
        h._nghe_thu("vbee")  # thiếu App ID/Token -> không gọi mạng, báo đúng ô
        self.app.processEvents()
        self.assertIsNone(h.viec)
        self.assertIn("Token Vbee", h.trang_thai_nghe.text())
        h.g_nha.setCurrentIndex(h.g_nha.findData("ai33"))  # đổi nhà cung cấp -> xóa thông báo cũ
        self.assertEqual(h.trang_thai_nghe.text(), "")
        self.assertEqual(cs._ma_trong_o(h.vb_giong), self.ch["giong"]["vbee"]["voice_id"])


if __name__ == "__main__":
    unittest.main()
