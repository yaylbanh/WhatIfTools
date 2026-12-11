"""Kiểm tra vòng đời việc ảnh/video bằng HTTP giả; tuyệt đối không gọi mạng thật."""
from __future__ import annotations

import base64
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from whatif.config import LoiCauHinh
from whatif.project import DuAn, VuotNganSach


PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jf9sAAAAASUVORK5CYII="
)
KHOA_GIA = "dummy-fal-unit-test"


class TestFalMedia(unittest.TestCase):
    def setUp(self):
        from whatif.providers import fal_media
        self.mod = fal_media
        self.tam = tempfile.TemporaryDirectory()
        self.addCleanup(self.tam.cleanup)
        self.goc = Path(self.tam.name)
        self.addCleanup(patch.stopall)
        patch.dict(os.environ, {"WHATIF_DU_AN": str(self.goc), "FAL_KEY": KHOA_GIA}).start()
        # Ngay cả khi một patch HTTP bị bỏ sót, test cũng không thể dùng mạng thật.
        patch("urllib.request.urlopen", side_effect=AssertionError("Test không được gọi mạng thật")).start()
        self.ch = {
            "chung": {"ngan_sach_moi_video_usd": 10.0},
            "hinh_video": {"nha_cung_cap": "fal"},
        }
        self.da = DuAn("fal-test", self.ch, tao_moi=True)
        self.dich = self.da.p("anh", "S001.png")
        self.job = self.da.p("viec", "S001.json")
        self.anh = self.goc / "tham-chieu.png"
        self.anh.write_bytes(PNG)
        self.gui = []
        self.hoi = []
        self.tai = []
        self.status_url = "https://queue.fal.run/fal-ai/flux-2/requests/unit-job-1/status"
        self.result_url = "https://queue.fal.run/fal-ai/flux-2/requests/unit-job-1"
        self.video = False

    def _provider(self):
        return self.mod.FalMedia(self.ch, self.da)

    def test_kiem_khoa_chi_get_va_khong_tra_du_lieu_tai_khoan(self):
        with patch.object(self.mod, "http_json", return_value={"items": [{"request_id": "private-request"}]}) as get:
            result = self.mod.kiem_tra_khoa_fal('FAL_KEY="Key dummy-key:dummy-secret"')
        args = get.call_args
        self.assertTrue(args.args[0].startswith("https://api.fal.ai/v1/models/requests/by-endpoint?"))
        self.assertEqual(args.kwargs.get("method", "GET"), "GET")
        self.assertNotIn("body", args.kwargs)
        self.assertEqual(args.kwargs["headers"], {"Authorization": "Key dummy-key:dummy-secret"})
        self.assertIn("chưa xác nhận số dư", result)
        self.assertNotIn("private-request", result)
        self.assertNotIn("dummy-secret", result)

    def test_kiem_khoa_401_403_va_loi_mang_khong_lo_khoa(self):
        from whatif.util import LoiHttp
        for err, message in ((LoiHttp(401, "SECRET"), "HTTP 401"), (LoiHttp(403, "SECRET"), "HTTP 403"),
                             (ConnectionError("SECRET"), "kết nối")):
            with self.subTest(err=type(err)), patch.object(self.mod, "http_json", side_effect=err):
                with self.assertRaises(LoiCauHinh) as caught:
                    self.mod.kiem_tra_khoa_fal(KHOA_GIA)
                self.assertIn(message, str(caught.exception))
                self.assertNotIn("SECRET", str(caught.exception))

    def test_khoa_trong_hoac_ky_tu_la_khong_goi_mang(self):
        with patch.object(self.mod, "http_json") as get:
            for key in ("", "Key ", "two words", "line\nbreak", "ký_tự"):
                with self.subTest(key=key), self.assertRaises(LoiCauHinh):
                    self.mod.kiem_tra_khoa_fal(key)
            get.assert_not_called()

    def test_tao_video_401_khong_giu_cho_va_khong_lo_khoa(self):
        from whatif.util import LoiHttp
        with patch.object(self.mod, "http_json", side_effect=LoiHttp(401, "SECRET")):
            with self.assertRaises(LoiCauHinh) as caught:
                self._provider().tao_video("Run", self.anh, 5, self.dich, self.job)
        self.assertIn("HTTP 401", str(caught.exception))
        self.assertNotIn("SECRET", str(caught.exception))
        self.assertEqual(json.loads(self.job.read_text())['status'], 'rejected')
        self.assertEqual(json.loads(self.da.p('media_jobs', 'dat_cho.json').read_text()), {})

    def _http(self, url, *, method="GET", body=None, **kwargs):
        if method == "POST":
            self.gui.append((url, body))
            return {
                "request_id": "unit-job-1",
                "status_url": self.status_url,
                "response_url": self.result_url,
                "cancel_url": self.result_url + "/cancel",
            }
        self.hoi.append(url)
        if url.split("?", 1)[0] == self.status_url:
            return {"status": "COMPLETED", "request_id": "unit-job-1"}
        if url == self.result_url:
            if self.video:
                return {"video": {"url": "https://v3.fal.media/files/test/clip.mp4"}}
            return {"images": [{"url": "https://v3.fal.media/files/test/frame.png"}]}
        self.fail("HTTP không được dự kiến: " + url)

    def _tai(self, url, dich, **kwargs):
        self.tai.append(url)
        dich = Path(dich)
        dich.parent.mkdir(parents=True, exist_ok=True)
        dich.write_bytes(PNG)
        return dich

    def _chi_phi(self):
        if not self.da.chi_phi_file.exists():
            return []
        return [json.loads(x) for x in self.da.chi_phi_file.read_text(encoding="utf-8").splitlines() if x]

    def test_loi_poll_chay_tiep_khong_gui_lai_va_khong_ghi_tien_hai_lan(self):
        def http_loi_poll(url, **kwargs):
            if kwargs.get("method", "GET") != "POST":
                raise ConnectionError("poll tạm lỗi")
            return self._http(url, **kwargs)

        with patch.object(self.mod, "http_json", side_effect=http_loi_poll), patch.object(self.mod, "tai_ve", side_effect=self._tai):
            with self.assertRaises(Exception):
                self._provider().tao_anh("a runner", [], self.dich, self.job)
        self.assertEqual(len(self.gui), 1)
        self.assertTrue(self.job.exists())
        self.assertEqual(len(self._chi_phi()), 1)
        noi_dung_job = self.job.read_text(encoding="utf-8")
        self.assertNotIn(KHOA_GIA, noi_dung_job)
        self.assertNotIn("Authorization", noi_dung_job)
        self.assertIn("unit-job-1", noi_dung_job)

        with patch.object(self.mod, "http_json", side_effect=self._http), patch.object(self.mod, "tai_ve", side_effect=self._tai):
            ra = self._provider().tao_anh("a runner", [], self.dich, self.job)
        self.assertTrue(Path(ra).is_file())
        self.assertEqual(len(self.gui), 1)
        self.assertEqual(len(self._chi_phi()), 1)

    def test_loi_tai_chay_tiep_khong_gui_lai(self):
        with patch.object(self.mod, "http_json", side_effect=self._http), patch.object(self.mod, "tai_ve", side_effect=ConnectionError("tải tạm lỗi")):
            with self.assertRaises(Exception):
                self._provider().tao_anh("a runner", [self.anh], self.dich, self.job)
        self.assertEqual(len(self.gui), 1)
        self.assertEqual(len(self._chi_phi()), 1)

        with patch.object(self.mod, "http_json", side_effect=self._http), patch.object(self.mod, "tai_ve", side_effect=self._tai):
            self._provider().tao_anh("a runner", [self.anh], self.dich, self.job)
        self.assertEqual(len(self.gui), 1)
        self.assertEqual(len(self._chi_phi()), 1)
        self.assertTrue(self.dich.is_file())

    def test_submit_mat_phan_hoi_khong_tu_gui_lai(self):
        def mat_phan_hoi(url, **kwargs):
            self.gui.append((url, kwargs.get("body")))
            raise TimeoutError("không rõ máy chủ đã nhận hay chưa")

        with patch.object(self.mod, "http_json", side_effect=mat_phan_hoi):
            with self.assertRaises(Exception):
                self._provider().tao_anh("a runner", [], self.dich, self.job)
        self.assertEqual(len(self.gui), 1)
        self.assertTrue(self.job.exists())

        with patch.object(self.mod, "http_json", side_effect=self._http) as http:
            with self.assertRaises(Exception):
                self._provider().tao_anh("a runner", [], self.dich, self.job)
        self.assertFalse(any(c.kwargs.get("method") == "POST" for c in http.call_args_list))
        self.assertEqual(len(self.gui), 1)

    def test_tu_choi_hon_bon_anh_tham_chieu_truoc_khi_gui(self):
        with patch.object(self.mod, "http_json") as http:
            with self.assertRaises((LoiCauHinh, ValueError)):
                self._provider().tao_anh("a runner", [self.anh] * 5, self.dich, self.job)
        http.assert_not_called()
        self.assertEqual(self._chi_phi(), [])

    def test_ngan_sach_chan_truoc_khi_gui(self):
        self.ch["chung"]["ngan_sach_moi_video_usd"] = 0.001
        with patch.object(self.mod, "http_json") as http:
            with self.assertRaises(VuotNganSach):
                self._provider().tao_anh("a runner", [], self.dich, self.job)
        http.assert_not_called()
        self.assertEqual(self._chi_phi(), [])

    def test_kiem_tien_truoc_post_va_ghi_tien_truoc_poll(self):
        su_kien = []
        kiem_that = self.da.kiem_ngan_sach
        ghi_that = self.da.ghi_chi_phi

        def kiem(*args, **kwargs):
            su_kien.append("kiem")
            return kiem_that(*args, **kwargs)

        def ghi(*args, **kwargs):
            su_kien.append("ghi")
            return ghi_that(*args, **kwargs)

        def http(url, **kwargs):
            su_kien.append("post" if kwargs.get("method", "GET") == "POST" else "get")
            return self._http(url, **kwargs)

        with patch.object(self.da, "kiem_ngan_sach", side_effect=kiem), patch.object(self.da, "ghi_chi_phi", side_effect=ghi), patch.object(self.mod, "http_json", side_effect=http), patch.object(self.mod, "tai_ve", side_effect=self._tai):
            self._provider().tao_anh("a runner", [], self.dich, self.job)
        self.assertLess(su_kien.index("kiem"), su_kien.index("post"))
        self.assertLess(su_kien.index("ghi"), su_kien.index("get"))
        self.assertEqual(su_kien.count("ghi"), 1)

    def test_video_gui_anh_da_chon_va_dung_thoi_luong(self):
        self.video = True
        dich = self.da.p("video", "S001.mp4")
        with patch.object(self.mod, "http_json", side_effect=self._http), patch.object(self.mod, "tai_ve", side_effect=self._tai):
            self._provider().tao_video("the runner breathes", self.anh, 6, dich, self.job)
        self.assertEqual(len(self.gui), 1)
        url, body = self.gui[0]
        self.assertTrue(url.endswith("minimax/h3-max-turbo/image-to-video"))
        self.assertEqual(body["duration"], 6)
        self.assertEqual(body["prompt_expansion_mode"], "disabled")
        self.assertIn(body["resolution"], ("480P", "768P", "1080P"))
        self.assertTrue(body["image_url"].startswith("data:image/png;base64,"))

    def test_video_khong_co_anh_khong_duoc_chuyen_thanh_text_to_video(self):
        with patch.object(self.mod, "http_json") as http:
            with self.assertRaises((LoiCauHinh, FileNotFoundError, ValueError)):
                self._provider().tao_video("a runner", self.goc / "khong-co.png", 6, self.da.p("S001.mp4"), self.job)
        http.assert_not_called()


if __name__ == "__main__":
    unittest.main()
