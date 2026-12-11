"""Thao tác ảnh tại chỗ: đúng mục, không tự duyệt, bảo vệ worker và bản nháp."""
import os
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication, QDialog, QFileDialog, QMessageBox
from PySide6.QtCore import Qt
from PySide6.QtGui import QImage
from whatif.project import DuAn
from whatif.app.thu_vien_anh import ThuVienAnh
from whatif.buoc import hinh_video as media


class TestThuVienAnh(unittest.TestCase):
    def setUp(self):
        self.app = QApplication.instance() or QApplication([])
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        for p in (patch.dict(os.environ, {"WHATIF_DU_AN": self.tmp.name}),
                  patch("whatif.config.doc_env", side_effect=AssertionError("Không đọc khóa")),
                  patch("urllib.request.urlopen", side_effect=AssertionError("Không gọi mạng")),
                  patch.object(QDialog, "exec", side_effect=AssertionError("Không mở editor popup"))):
            p.start(); self.addCleanup(p.stop)
        self.da = DuAn("test", {"hinh_video": {"nha_cung_cap": "mock"}}, tao_moi=True)
        self.da.luu({"nhan_vat": [{"id": "a", "ten": "A", "mo_ta_hinh": "Original character A"},
                                  {"id": "b", "ten": "B", "mo_ta_hinh": "Original character B"}],
                     "dao_cu": [], "canh": []})
        self.w = ThuVienAnh(); self.w.nap(self.da)
        self.addCleanup(self.w.deleteLater)

    def doi(self):
        end = time.monotonic() + 5
        while self.w.viec and time.monotonic() < end:
            self.app.processEvents(); time.sleep(.005)
        self.assertIsNone(self.w.viec)

    def test_tao_tai_cho_dung_muc_khong_tu_duyet(self):
        self.w.mo_ta.setPlainText("Changed character A")
        self.w.n_tao.click(); self.doi()
        self.assertEqual(len(media.cac_ban(self.da, "nhan_vat", "a")), 1)
        self.assertEqual(media.cac_ban(self.da, "nhan_vat", "b"), [])
        self.assertFalse(media.anh_da_duyet(self.da, "nhan_vat", "a"))
        self.assertFalse(self.w.anh.goc.isNull())
        self.w.n_duyet.click()
        self.assertTrue(media.anh_da_duyet(self.da, "nhan_vat", "a"))
        self.w.n_tao.click(); self.doi()
        self.assertEqual(self.w.ban_anh.count(), 2)
        self.w.ban_anh.setCurrentIndex(0)
        self.assertEqual(media.ban_dang_chon(self.da, "nhan_vat", "a")["id"], self.w.ban_anh.currentData())

    def test_nhap_tai_cho_va_giu_ban_nhap_khi_doi_the(self):
        self.w.mo_ta.setPlainText("Draft A")
        self.w.ds.setCurrentRow(1); self.w.ds.setCurrentRow(0)
        self.assertEqual(self.w.mo_ta.toPlainText(), "Draft A")
        p = Path(self.tmp.name) / "input.png"
        image = QImage(120, 160, QImage.Format_RGB32); image.fill(0xffaabbcc); image.save(str(p))
        with patch.object(QFileDialog, "getOpenFileName", return_value=(str(p), "")):
            self.w.n_nhap.click(); self.doi()
        self.assertEqual(media.ban_dang_chon(self.da, "nhan_vat", "a")["nguon"], "nhap")
        self.assertFalse(media.anh_da_duyet(self.da, "nhan_vat", "a"))
        self.assertEqual(media.tim_muc(self.da, "nhan_vat", "a")["mo_ta_hinh"], "Draft A")

    def test_worker_khoa_chon_va_thao_tac_trung(self):
        release = threading.Event(); flags = []
        self.w.dang_chay.connect(flags.append)
        try:
            self.w._chay("Test", lambda: release.wait(3))
            worker = self.w.viec
            self.assertFalse(self.w.ds.isEnabled())
            self.assertFalse(self.w.n_tao.isEnabled())
            self.w._tao()
            self.assertIs(self.w.viec, worker)
        finally:
            release.set(); self.doi()
        self.assertEqual(flags, [True, False])
        self.assertTrue(self.w.ds.isEnabled())

    def test_them_xem_go_mau_khong_thay_anh_thanh_pham(self):
        self.w.n_tao.click(); self.doi()
        output_id = media.ban_dang_chon(self.da, "nhan_vat", "a")["id"]
        p = Path(self.tmp.name) / "sample.png"
        image = QImage(100, 100, QImage.Format_RGB32); image.fill(0xffaabbcc); image.save(str(p))
        self.w.mo_ta.setPlainText("Keep this draft")
        with patch.object(QFileDialog, "getOpenFileNames", return_value=([str(p)], "")):
            self.w.n_them_mau.click(); self.doi()
        self.assertEqual(self.w.mau.count(), 1)
        self.assertEqual(self.w.mo_ta.toPlainText(), "Keep this draft")
        self.assertEqual(media.ban_dang_chon(self.da, "nhan_vat", "a")["id"], output_id)
        self.w.n_xem_mau.click()
        self.assertTrue(self.w._xem_mau)
        self.assertFalse(self.w.n_duyet.isEnabled())
        self.w.n_go_mau.click()
        self.assertEqual(self.w.mau.count(), 0)
        self.assertFalse(self.w._xem_mau)
        self.assertEqual(media.ban_dang_chon(self.da, "nhan_vat", "a")["id"], output_id)

    def test_batch_only_checked_uses_separate_prompts_and_samples(self):
        self.da.kh["nhan_vat"].append({"id": "c", "ten": "C", "mo_ta_hinh": "Do not create C"})
        self.da.luu(); self.w.nap(self.da)
        for i, key in enumerate(("a", "b")):
            p = Path(self.tmp.name) / (key + ".png")
            image = QImage(80, 100, QImage.Format_RGB32); image.fill(0xffaabb00 + i); image.save(str(p))
            media.them_anh_mau(self.da, "nhan_vat", key, [p])
        self.w.nap(self.da)
        for i in range(2):
            self.w.ds.setCurrentRow(i); self.w.mo_ta.setPlainText(f"Prompt riêng {i}")
            self.w.ds.item(i).setCheckState(Qt.Checked)
        self.w.n_tao_chon.click(); self.doi()
        for i, key in enumerate(("a", "b")):
            versions = media.cac_ban(self.da, "nhan_vat", key)
            self.assertEqual(len(versions), 1)
            self.assertEqual(versions[0]["prompt"], f"Prompt riêng {i}")
            self.assertEqual(versions[0]["anh_mau_dau_vao"][0]["ten"], key + ".png")
            self.assertFalse(media.anh_da_duyet(self.da, "nhan_vat", key))
        self.assertEqual(media.cac_ban(self.da, "nhan_vat", "c"), [])
        self.assertEqual(self.w.da_tick(), [])

    def test_batch_error_keeps_only_failed_checked(self):
        self.w._tick(True)
        original = media.tao_anh
        def fake(da, loai, ma):
            if ma == "a": raise RuntimeError("Lỗi riêng A")
            return original(da, loai, ma)
        with patch.object(media, "tao_anh", side_effect=fake):
            self.w.n_tao_chon.click(); self.doi()
        self.assertEqual(self.w.da_tick(), [("nhan_vat", "a")])
        self.assertIn("Lỗi riêng A", self.w.thong_bao.text())
        self.assertEqual(len(media.cac_ban(self.da, "nhan_vat", "b")), 1)

    def test_batch_stop_finishes_current_and_keeps_remaining(self):
        self.w._tick(True)
        started, release = threading.Event(), threading.Event()
        original = media.tao_anh
        def fake(*args):
            started.set(); release.wait(3); return original(*args)
        with patch.object(media, "tao_anh", side_effect=fake) as create:
            try:
                self.w.n_tao_chon.click(); self.assertTrue(started.wait(1))
                self.w._dung_tao_lo()
                self.assertFalse(self.w.n_tao_chon.isEnabled())
            finally:
                release.set(); self.doi()
            self.assertEqual(create.call_count, 1)
        self.assertEqual(self.w.da_tick(), [("nhan_vat", "b")])

    def test_batch_cancel_does_not_save_or_generate_and_hidden_checks_are_counted(self):
        self.w._tick(True); self.w.tim.setText("A")
        self.assertIn("1 đang ẩn", self.w.dem_chon.text())
        self.da.ch["hinh_video"]["nha_cung_cap"] = "9router"
        self.w.mo_ta.setPlainText("Unsaved change")
        with patch.object(QMessageBox, "question", return_value=QMessageBox.No) as confirm, \
                patch.object(media, "tao_anh") as create:
            self.w._tao_da_chon()
        self.assertIn("A (a)", confirm.call_args.args[2])
        self.assertIn("B (b)", confirm.call_args.args[2])
        self.assertEqual(media.tim_muc(self.da, "nhan_vat", "a")["mo_ta_hinh"], "Original character A")
        create.assert_not_called()

    def test_batch_budget_limit_stops_remaining_requests(self):
        from whatif.project import VuotNganSach
        self.w._tick(True)
        with patch.object(media, "tao_anh", side_effect=VuotNganSach("Vượt trần test")) as create:
            self.w.n_tao_chon.click(); self.doi()
        self.assertEqual(create.call_count, 1)
        self.assertEqual(len(self.w.da_tick()), 2)
        self.assertIn("Vượt trần test", self.w.thong_bao.text())
