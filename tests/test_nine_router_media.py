"""Vòng đời ảnh 9Router: HTTP giả, khóa giả và chặn mọi urlopen thật."""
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
from whatif.util import LoiHttp


PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jf9sAAAAASUVORK5CYII="
)
KHOA_GIA = "dummy-nine-router-unit-test"


class TestNineRouterMedia(unittest.TestCase):
    def setUp(self):
        from whatif.providers import nine_router_media
        self.mod = nine_router_media
        self.tam = tempfile.TemporaryDirectory()
        self.addCleanup(self.tam.cleanup)
        self.goc = Path(self.tam.name)
        self.addCleanup(patch.stopall)
        patch.dict(os.environ, {
            "WHATIF_DU_AN": str(self.goc),
            "NINE_ROUTER_API_KEY": KHOA_GIA,
            "FAL_KEY": "dummy-fal-unused-by-image-tests",
        }).start()
        patch("urllib.request.urlopen", side_effect=AssertionError("Test không được gọi mạng thật")).start()
        self.ch = {
            "chung": {"ngan_sach_moi_video_usd": 10.0},
            "hinh_video": {
                "nha_cung_cap": "9router",
                "9router": {
                    "base_url": "http://localhost:20128/v1",
                    "model": "cx/selected-image-model",
                    "gia_moi_anh_usd": 0.04,
                    "size": "auto",
                },
            },
        }
        self.r = self.ch["hinh_video"]["9router"]
        self.da = DuAn("nine-router-test", self.ch, tao_moi=True)
        self.dich = self.da.p("anh", "S001.png")
        self.job = self.da.p("media_jobs", "S001.json")
        self.anh = self.goc / "tham-chieu.png"
        self.anh.write_bytes(PNG)
        self.base = "http://localhost:20128/v1"
        self.calls = []
        self.caps = ["edit", "multiImage"]
        self.ket_qua = {"created": 123, "data": [{"b64_json": base64.b64encode(PNG).decode()}]}

    def _provider(self):
        return self.mod.NineRouterMedia(self.ch, self.da)

    def _http(self, url, *, method="GET", body=None, **kwargs):
        self.calls.append((method, url, body, kwargs))
        if method == "GET" and url == self.base + "/models/image":
            return {"data": [{"id": "z/image"}, {"id": "a/image"}, {"id": "z/image"}, {}]}
        if method == "GET" and url.startswith(self.base + "/models/info?"):
            return {"capabilities": self.caps}
        if method == "POST" and url == self.base + "/images/generations":
            return self.ket_qua
        self.fail("HTTP không dự kiến: " + method + " " + url)

    def _chi_phi(self):
        if not self.da.chi_phi_file.exists():
            return []
        return [json.loads(x) for x in self.da.chi_phi_file.read_text(encoding="utf-8").splitlines() if x]

    def _posts(self):
        return [c for c in self.calls if c[0] == "POST"]

    def _tai(self, url, dich, **kwargs):
        self.assertNotIn("headers", kwargs, "Không chuyển khóa 9Router tới máy chủ ảnh")
        Path(dich).parent.mkdir(parents=True, exist_ok=True)
        Path(dich).write_bytes(PNG)
        return Path(dich)

    def test_danh_sach_chi_goi_catalog_model_anh(self):
        with patch.object(self.mod, "http_json", side_effect=self._http):
            models = self._provider().danh_sach_model()
        self.assertEqual(models, ["a/image", "z/image"])
        self.assertEqual([(c[0], c[1]) for c in self.calls], [("GET", self.base + "/models/image")])

    def test_catalog_loi_khong_tu_lay_danh_sach_model_chat(self):
        with patch.object(self.mod, "http_json", side_effect=LoiHttp(404, "missing")) as http:
            with self.assertRaises(LoiCauHinh):
                self._provider().danh_sach_model()
        self.assertEqual(http.call_count, 1)
        self.assertEqual(http.call_args.args[0], self.base + "/models/image")

    def test_gui_dung_model_da_chon_va_luu_anh_base64(self):
        with patch.object(self.mod, "http_json", side_effect=self._http):
            out = self._provider().tao_anh("a runner", [], self.dich, self.job)
        self.assertEqual(Path(out).read_bytes(), PNG)
        self.assertEqual(len(self._posts()), 1)
        body = self._posts()[0][2]
        self.assertEqual(body["model"], self.r["model"])
        self.assertEqual(body["prompt"], "a runner")
        self.assertEqual(body["n"], 1)
        self.assertNotIn("size", body)

    def test_chua_chon_model_chan_truoc_mang(self):
        self.r["model"] = ""
        with patch.object(self.mod, "http_json") as http:
            with self.assertRaises(LoiCauHinh):
                self._provider().tao_anh("a runner", [], self.dich, self.job)
        http.assert_not_called()

    def test_kiem_kha_nang_va_gui_anh_tham_chieu(self):
        with patch.object(self.mod, "http_json", side_effect=self._http):
            self._provider().tao_anh("same runner", [self.anh], self.dich, self.job)
        self.assertEqual(self.calls[0][0], "GET")
        self.assertEqual(self.calls[0][1], self.base + "/models/info?id=cx%2Fselected-image-model")
        body = self._posts()[0][2]
        self.assertNotIn("image", body, "Codex nối image vào images nên sẽ nhân đôi ảnh đầu")
        self.assertEqual(base64.b64decode(body["images"][0].split(",", 1)[1]), PNG)

    def test_gui_du_tat_ca_anh_tham_chieu_khi_co_multiimage(self):
        with patch.object(self.mod, "http_json", side_effect=self._http):
            self._provider().tao_anh("same two runners", [self.anh, self.anh], self.dich, self.job)
        self.assertEqual(len(self._posts()[0][2]["images"]), 2)
        self.assertNotIn("image", self._posts()[0][2])

    def test_openai_cong_bo_edit_nhung_adapter_bo_refs_phai_chan_post(self):
        self.r["model"] = "openai/gpt-image-2"
        self.caps = ["text2img", "edit", "multiImage"]
        with patch.object(self.mod, "http_json", side_effect=self._http):
            with self.assertRaises(LoiCauHinh):
                self._provider().tao_anh("same runner", [self.anh], self.dich, self.job)
        self.assertEqual(self._posts(), [])
        self.assertEqual(self._chi_phi(), [])

    def test_adapter_single_chi_gui_image_khong_gui_images(self):
        self.r["model"] = "gemini/gemini-image"
        self.caps = ["edit"]
        with patch.object(self.mod, "http_json", side_effect=self._http):
            self._provider().tao_anh("same runner", [self.anh], self.dich, self.job)
        body = self._posts()[0][2]
        self.assertNotIn("images", body)
        self.assertEqual(base64.b64decode(body["image"].split(",", 1)[1]), PNG)

    def test_adapter_single_khong_duoc_lam_mat_anh_thu_hai(self):
        self.r["model"] = "gemini/gemini-image"
        self.caps = ["edit", "multiImage"]
        with patch.object(self.mod, "http_json", side_effect=self._http):
            with self.assertRaises(LoiCauHinh):
                self._provider().tao_anh("same runners", [self.anh] * 2, self.dich, self.job)
        self.assertEqual(self._posts(), [])

    def test_antigravity_khong_duoc_cat_mat_anh_thu_muoi_mot(self):
        self.r["model"] = "ag/gemini-image"
        with patch.object(self.mod, "http_json", side_effect=self._http):
            with self.assertRaises(LoiCauHinh):
                self._provider().tao_anh("same runners", [self.anh] * 11, self.dich, self.job)
        self.assertEqual(self._posts(), [])
        self.assertEqual(self._chi_phi(), [])

    def test_antigravity_gui_du_muoi_anh_khong_nhan_doi(self):
        self.r["model"] = "ag/gemini-image"
        with patch.object(self.mod, "http_json", side_effect=self._http):
            self._provider().tao_anh("same runners", [self.anh] * 10, self.dich, self.job)
        body = self._posts()[0][2]
        self.assertEqual(len(body["images"]), 10)
        self.assertNotIn("image", body)

    def test_khong_ho_tro_tham_chieu_chan_post(self):
        for caps, refs in (([], [self.anh]), (["edit"], [self.anh, self.anh])):
            with self.subTest(capabilities=caps):
                self.caps = caps
                self.calls.clear()
                with patch.object(self.mod, "http_json", side_effect=self._http):
                    with self.assertRaises(LoiCauHinh):
                        self._provider().tao_anh("same runner", refs, self.dich, self.job)
                self.assertEqual(self._posts(), [])
                self.assertEqual(self._chi_phi(), [])

    def test_khong_xac_minh_duoc_kha_nang_chan_post(self):
        with patch.object(self.mod, "http_json", side_effect=ConnectionError("catalog unavailable")) as http:
            with self.assertRaises(LoiCauHinh):
                self._provider().tao_anh("same runner", [self.anh], self.dich, self.job)
        self.assertEqual(http.call_count, 1)
        self.assertNotEqual(http.call_args.kwargs.get("method"), "POST")

    def test_timeout_khong_tu_post_lan_hai(self):
        with patch.object(self.mod, "http_json", side_effect=TimeoutError("response lost")) as http:
            with self.assertRaises(RuntimeError):
                self._provider().tao_anh("a runner", [], self.dich, self.job)
        self.assertEqual(http.call_count, 1)
        self.assertEqual(http.call_args.kwargs.get("method"), "POST")
        self.assertEqual(json.loads(self.job.read_text(encoding="utf-8"))["status"], "unknown")
        with patch.object(self.mod, "http_json") as second_http:
            with self.assertRaises(LoiCauHinh):
                self._provider().tao_anh("a runner", [], self.dich, self.job)
        second_http.assert_not_called()

    def test_tai_loi_dung_lai_url_cu_ghi_tien_mot_lan(self):
        url = "https://example.test/generated/frame.png"
        self.ket_qua = {"created": 123, "data": [{"url": url}]}
        with patch.object(self.mod, "http_json", side_effect=self._http), patch.object(
            self.mod, "tai_ve", side_effect=ConnectionError("download failed")
        ):
            with self.assertRaises(ConnectionError):
                self._provider().tao_anh("a runner", [], self.dich, self.job)
        job = json.loads(self.job.read_text(encoding="utf-8"))
        self.assertEqual(job["result"]["url"], url)
        self.assertEqual(len(self._chi_phi()), 1)
        self.assertAlmostEqual(self._chi_phi()[0]["usd"], 0.04)

        with patch.object(self.mod, "http_json", side_effect=self._http), patch.object(
            self.mod, "tai_ve", side_effect=self._tai
        ) as download:
            self._provider().tao_anh("a runner", [], self.dich, self.job)
        self.assertEqual(len(self._posts()), 1)
        self.assertEqual(len(self._chi_phi()), 1)
        self.assertEqual(self.dich.read_bytes(), PNG)
        self.assertEqual(download.call_args.args, (url, self.dich))
        self.assertEqual(download.call_args.kwargs, {})

    def test_job_khong_luu_khoa_hoac_authorization(self):
        with patch.object(self.mod, "http_json", side_effect=self._http):
            self._provider().tao_anh("a runner", [], self.dich, self.job)
        text = self.job.read_text(encoding="utf-8")
        self.assertNotIn(KHOA_GIA, text)
        self.assertNotIn("Authorization", text)
        self.assertNotIn("Bearer", text)

    def test_uoc_tinh_theo_gia_da_cau_hinh_khong_mac_dinh_mien_phi(self):
        self.r["gia_moi_anh_usd"] = 0.07
        self.assertAlmostEqual(self._provider().uoc_tinh("anh"), 0.07)

    def test_chua_dat_gia_van_cho_goi_subscription_theo_chinh_sach_ui(self):
        # Giá 0 là "chưa đặt giá / theo gói", UI phải nói rõ trước khi gọi.
        # Không suy ra nhà cung cấp miễn phí từ giá ước tính này.
        self.r.pop("gia_moi_anh_usd")
        self.assertEqual(self._provider().uoc_tinh("anh"), 0.0)
        with patch.object(self.mod, "http_json", side_effect=self._http):
            self._provider().tao_anh("a runner", [], self.dich, self.job)
        self.assertEqual(len(self._posts()), 1)
        self.assertEqual(json.loads(self.job.read_text(encoding="utf-8"))["gia"], 0.0)

    def test_mat_file_sau_khi_xong_tai_lai_ket_qua_cu_khong_post(self):
        self.ket_qua = {"created": 123, "data": [{"url": "https://example.test/generated/frame.png"}]}
        with patch.object(self.mod, "http_json", side_effect=self._http), patch.object(
            self.mod, "tai_ve", side_effect=self._tai
        ):
            self._provider().tao_anh("a runner", [], self.dich, self.job)
        self.dich.unlink()
        with patch.object(self.mod, "http_json", side_effect=self._http), patch.object(
            self.mod, "tai_ve", side_effect=self._tai
        ):
            self._provider().tao_anh("a runner", [], self.dich, self.job)
        self.assertEqual(self.dich.read_bytes(), PNG)
        self.assertEqual(len(self._posts()), 1)
        self.assertEqual(len(self._chi_phi()), 1)

    def test_gia_am_nan_inf_khong_duoc_bo_qua_ngan_sach(self):
        for gia in (-0.1, float("nan"), float("inf")):
            with self.subTest(price=gia):
                self.r["gia_moi_anh_usd"] = gia
                with self.assertRaises(LoiCauHinh):
                    self._provider().uoc_tinh("anh")

    def test_ngan_sach_chan_truoc_post(self):
        self.ch["chung"]["ngan_sach_moi_video_usd"] = 0.01
        with patch.object(self.mod, "http_json", side_effect=self._http):
            with self.assertRaises(VuotNganSach):
                self._provider().tao_anh("a runner", [], self.dich, self.job)
        self.assertEqual(self._posts(), [])
        self.assertEqual(self._chi_phi(), [])


if __name__ == "__main__":
    unittest.main()
