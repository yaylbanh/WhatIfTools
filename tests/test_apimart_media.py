"""APIMart: HTTP giả lập, không đọc khóa thật hay tạo media trả phí."""
from __future__ import annotations

import base64
import io
import json
import os
import tempfile
import time
import unittest
import urllib.error
import urllib.parse
from pathlib import Path
from unittest.mock import Mock, patch

from whatif.config import LoiCauHinh
from whatif.project import DuAn, VuotNganSach
from whatif.util import LoiHttp

PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jf9sAAAAASUVORK5CYII=")

# Dạng báo giá thực tế đã lọc: chỉ spec/giá, không có thông tin khóa/tài khoản.
GIA_MINIMAX_THEO_SPEC = {
    "model": "MiniMax-H3-Max", "canonical_model": "MiniMax-H3-Max",
    "currency": "USD", "unit": "per_second", "billing_type": "per_second",
    "spec": {"resolution": "480P", "duration": 5}, "estimated": False,
    "unit_price_usd": .1884, "total_usd": .1884, "quantity": 5,
}


class TestApiMartMedia(unittest.TestCase):
    def setUp(self):
        from whatif.providers import apimart_media
        self.mod = apimart_media
        self.tam = tempfile.TemporaryDirectory(); self.addCleanup(self.tam.cleanup)
        self.goc = Path(self.tam.name)
        for p in (patch.dict(os.environ, {"WHATIF_DU_AN": str(self.goc), "APIMART_API_KEY": "dummy-apimart-key", "FAL_KEY": "wrong-provider-key"}),
                  patch("urllib.request.urlopen", side_effect=AssertionError("Không gọi mạng thật")),
                  patch("urllib.request.OpenerDirector.open", side_effect=AssertionError("Không gọi mạng thật"))):
            p.start(); self.addCleanup(p.stop)
        self.ch = {"chung": {"ngan_sach_moi_video_usd": 10}, "hinh_video": {
            "apimart": {"model": "MiniMax-H3-Max", "resolution": "480P", "gia_moi_giay_usd": .05,
                        "gia_da_xac_nhan_usd": .75}}}
        self.da = DuAn("test-apimart", self.ch, tao_moi=True)
        self.anh = self.goc / "frame.png"; self.anh.write_bytes(PNG)
        self.job = self.da.p("jobs", "sample.json")
        self.dich = self.da.p("video", "sample.mp4")
        self.calls = []; self.downloads = []
        self.quote_unit = .05
        self.upload_cost = 0
        self.status = "completed"
        self.task_url = "https://upload.apimart.ai/fixture/clip.mp4"

    def provider(self):
        return self.mod.ApiMartMedia(self.ch, self.da)

    def _http(self, path, key, **kwargs):
        self.calls.append((path, key, kwargs))
        self.assertEqual(key, "dummy-apimart-key")
        if path.startswith("/v1/pricing/model?"):
            query = urllib.parse.parse_qs(urllib.parse.urlsplit(path).query)
            duration = int(query["duration"][0])
            return {"currency": "USD", "unit": "per_second", "unit_price_usd": self.quote_unit,
                    "total_usd": round(self.quote_unit * duration, 8)}
        if path.startswith("/v1/uploads/images?"):
            return {"url": "https://upload.apimart.ai/fixture/frame.png", "expires_at": time.time() + 10000,
                    "overage": {"cost_usd": self.upload_cost}}
        if path == "/v1/videos/generations":
            return {"code": 200, "data": [{"task_id": "task-fixture-1", "status": "submitted"}]}
        if path == "/v1/tasks/task-fixture-1?language=en":
            return {"code": 200, "data": {"status": self.status, "result": {"videos": [{"url": self.task_url}]}}}
        self.fail("Unexpected API path: " + path)

    def _download(self, url, target):
        self.downloads.append(url)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(b"\x00\x00\x00\x18ftypmp42fixture")

    def _run(self, **kwargs):
        return self.provider().tao_video(kwargs.get("prompt", "Runner keeps running"), kwargs.get("anh", self.anh),
                                        kwargs.get("giay", 5), self.dich, self.job)

    def _post_count(self, endpoint):
        return sum(path.startswith(endpoint) for path, _, args in self.calls)

    def _receipt(self):
        return json.loads(self.job.read_text(encoding="utf-8"))

    def test_happy_path_ceil_duration_price_multipart_and_first_frame(self):
        with patch.object(self.mod, "_api_json", side_effect=self._http), patch.object(self.mod, "_tai_video", side_effect=self._download):
            self._run(giay=5.1)
        post = next(args for path, _, args in self.calls if path == "/v1/videos/generations")
        self.assertEqual(post["body"], {"model": "MiniMax-H3-Max", "prompt": "Runner keeps running",
                         "first_frame_image": "https://upload.apimart.ai/fixture/frame.png", "duration": 6, "resolution": "480P"})
        upload = next((path, args) for path, _, args in self.calls if path.startswith("/v1/uploads/images?"))
        self.assertEqual(upload[0], "/v1/uploads/images?retention_days=3")
        self.assertIn(PNG, upload[1]["raw"])
        self.assertIn(b'name="file"; filename="frame.png"', upload[1]["raw"])
        self.assertIn("multipart/form-data; boundary=", upload[1]["content_type"])
        self.assertEqual(self._receipt()["giay"], 6)
        self.assertEqual(self._receipt()["status"], "done")
        self.assertEqual(self.da.tong_chi_phi(), .3)
        self.assertTrue(self.dich.is_file())
        for forbidden in ("dummy-apimart-key", "wrong-provider-key", "Authorization"):
            self.assertNotIn(forbidden, self.job.read_text(encoding="utf-8"))

    def test_text_to_video_has_no_image_upload_and_explicit_landscape(self):
        self.anh.unlink()
        prompt = "Người que áo xanh chạy cạnh xe buýt vàng; máy quay bám theo."
        with patch.object(self.mod, "_api_json", side_effect=self._http), \
             patch.object(self.mod, "_tai_video", side_effect=self._download), \
             patch.object(self.mod, "_upload", side_effect=AssertionError("T2V không tải ảnh")):
            self._run(anh=None, prompt=prompt)
        post = next(args["body"] for path, _, args in self.calls if path == "/v1/videos/generations")
        self.assertEqual(post, {"model": "MiniMax-H3-Max", "prompt": prompt,
                               "duration": 5, "resolution": "480P", "aspect_ratio": "16:9"})
        self.assertEqual(self._receipt()["dau_vao"], "prompt")
        self.assertNotIn("upload_url", self._receipt())
        self.assertEqual(self.da.tong_chi_phi(), .25)
        self.assertTrue(self.dich.is_file())

    def test_text_to_video_resume_does_not_repeat_quote_submit_or_charge(self):
        def fail_poll(path, key, **kwargs):
            if path.startswith("/v1/tasks/"):
                raise RuntimeError("offline")
            return self._http(path, key, **kwargs)
        with patch.object(self.mod, "_api_json", side_effect=fail_poll):
            with self.assertRaises(RuntimeError): self._run(anh=None)
        self.ch["hinh_video"]["apimart"]["gia_da_xac_nhan_usd"] = 0
        with patch.object(self.mod, "_api_json", side_effect=self._http), \
             patch.object(self.mod, "_tai_video", side_effect=self._download):
            self._run(anh=None)
            self._run(anh=None)
        self.assertEqual(self._post_count("/v1/pricing/model"), 1)
        self.assertEqual(self._post_count("/v1/videos/generations"), 1)
        self.assertEqual(self._post_count("/v1/uploads"), 0)
        self.assertEqual(self.da.tong_chi_phi(), .25)
        self.assertEqual(len(self.downloads), 1)

    def test_text_to_video_unknown_submission_blocks_retry(self):
        def uncertain(path, key, **kwargs):
            if path == "/v1/videos/generations":
                raise TimeoutError("SECRET")
            return self._http(path, key, **kwargs)
        with patch.object(self.mod, "_api_json", side_effect=uncertain):
            with self.assertRaises(RuntimeError) as caught: self._run(anh=None)
        self.assertNotIn("SECRET", str(caught.exception))
        self.assertEqual(self._receipt()["status"], "unknown")
        with patch.object(self.mod, "_api_json") as api:
            with self.assertRaises(LoiCauHinh): self._run(anh=None)
            api.assert_not_called()

    def test_text_to_video_cannot_resume_an_image_job(self):
        with patch.object(self.mod, "_api_json", side_effect=self._http), \
             patch.object(self.mod, "_tai_video", side_effect=self._download):
            self._run()
        # Biên nhận cũ chưa có trường dau_vao vẫn được nhận là image-to-video.
        receipt = self._receipt(); receipt.pop("dau_vao")
        self.job.write_text(json.dumps(receipt), encoding="utf-8")
        with patch.object(self.mod, "_api_json") as api:
            with self.assertRaisesRegex(LoiCauHinh, "kiểu đầu vào khác"):
                self._run(anh=None)
            api.assert_not_called()
        self.assertTrue(self.dich.is_file())
        self.assertEqual(self.da.tong_chi_phi(), .25)

    def test_text_to_video_checks_prompt_price_and_budget_before_submission(self):
        with patch.object(self.mod, "_api_json") as api:
            for prompt in (" ", "x" * 7001):
                with self.subTest(prompt_length=len(prompt)), self.assertRaises(LoiCauHinh):
                    self._run(anh=None, prompt=prompt)
            api.assert_not_called()
        self.ch["hinh_video"]["apimart"]["gia_da_xac_nhan_usd"] = .2
        with patch.object(self.mod, "_api_json", side_effect=self._http):
            with self.assertRaises(LoiCauHinh): self._run(anh=None)
        self.ch["hinh_video"]["apimart"]["gia_da_xac_nhan_usd"] = .5
        self.ch["chung"]["ngan_sach_moi_video_usd"] = .2
        with patch.object(self.mod, "_api_json", side_effect=self._http):
            with self.assertRaises(VuotNganSach): self._run(anh=None)
        self.assertEqual(self._post_count("/v1/videos/generations"), 0)
        self.assertEqual(self._post_count("/v1/uploads"), 0)

    def test_text_video_fal_rejects_before_request_and_mock_needs_no_image(self):
        from whatif.providers.fal_media import FalMedia, MockMedia
        with patch.object(FalMedia, "_tao") as create:
            with self.assertRaisesRegex(LoiCauHinh, "APIMart"):
                FalMedia(self.ch, self.da).tao_video("Run", None, 5, self.dich, self.job)
            create.assert_not_called()
        with patch("whatif.providers.fal_media.chay_ffmpeg") as ffmpeg:
            MockMedia(self.ch, self.da).tao_video("Run", None, 5, self.dich, self.job)
            args = ffmpeg.call_args.args[0]
            self.assertIn("lavfi", args)
            self.assertNotIn("None", args)
            self.assertNotIn(str(self.anh), args)

    def test_local_estimate_no_key_no_network_and_short_scene_minimum(self):
        with patch.dict(os.environ, {"APIMART_API_KEY": ""}), patch.object(self.mod, "_api_json") as api:
            self.assertEqual(self.provider().uoc_tinh("video", giay=.9), .25)
            api.assert_not_called()
        with patch.object(self.mod, "_api_json", side_effect=self._http), patch.object(self.mod, "_tai_video", side_effect=self._download):
            self._run(giay=.9)
        self.assertEqual(self._receipt()["giay"], 5)

    def test_no_fallback_to_fal_key(self):
        with patch.dict(os.environ, {"APIMART_API_KEY": ""}), patch.object(self.mod, "_api_json") as api:
            with self.assertRaises(LoiCauHinh):
                self._run()
            api.assert_not_called()

    def test_quote_readonly_currency_unit_and_bad_prices_rejected(self):
        with patch.object(self.mod, "_api_json", side_effect=self._http):
            self.assertEqual(self.provider().lay_gia(7), .35)
        self.assertEqual(len(self.calls), 1)
        self.assertNotIn("body", self.calls[0][2]); self.assertNotIn("raw", self.calls[0][2])
        for response in ({"currency": "CNY", "unit": "per_second", "unit_price_usd": .05, "total_usd": .25},
                         {"currency": "USD", "unit": "per_call", "unit_price_usd": .05, "total_usd": .25},
                         {"currency": "USD", "unit": "per_second", "unit_price_usd": 0, "total_usd": 0},
                         {"currency": "USD", "unit": "per_second", "unit_price_usd": .05, "total_usd": float("nan")},
                         {"currency": "USD", "unit": "per_second", "unit_price_usd": .05, "total_usd": -1},
                         {"currency": "USD", "unit": "per_second", "unit_price_usd": .05, "total_usd": True},
                         {"currency": "USD", "unit": "per_second", "unit_price_usd": .05}):
            with self.subTest(response=response), patch.object(self.mod, "_api_json", return_value=response):
                with self.assertRaises(LoiCauHinh): self.provider().lay_gia(5)

    def test_quote_uses_explicit_total_when_unit_field_is_already_for_full_clip(self):
        with patch.object(self.mod, "_api_json", return_value=GIA_MINIMAX_THEO_SPEC) as api:
            self.assertEqual(self.provider().lay_gia(5), .1884)
        self.assertEqual(api.call_count, 1)
        self.assertNotIn("body", api.call_args.kwargs)
        self.assertIn("duration=5", api.call_args.args[0])

    def test_text_video_uses_confirmed_spec_total_for_budget_and_receipt(self):
        self.ch["hinh_video"]["apimart"]["gia_da_xac_nhan_usd"] = .1884
        self.ch["chung"]["ngan_sach_moi_video_usd"] = .2
        def api(path, key, **kwargs):
            if path.startswith("/v1/pricing/model?"):
                self.calls.append((path, key, kwargs))
                return GIA_MINIMAX_THEO_SPEC
            return self._http(path, key, **kwargs)
        with patch.object(self.mod, "_api_json", side_effect=api), \
             patch.object(self.mod, "_tai_video", side_effect=self._download):
            self._run(anh=None)
            self._run(anh=None)  # tải/lượt đã xong không tính phí lần nữa
        self.assertEqual(self._receipt()["gia"], .1884)
        self.assertEqual(self.da.tong_chi_phi(), .1884)
        self.assertEqual(self._post_count("/v1/videos/generations"), 1)
        self.assertEqual(self._post_count("/v1/uploads"), 0)

    def test_price_increase_and_unconfirmed_price_stop_before_upload(self):
        for approved in (0, .2):
            with self.subTest(approved=approved):
                self.ch["hinh_video"]["apimart"]["gia_da_xac_nhan_usd"] = approved
                with patch.object(self.mod, "_api_json", side_effect=self._http):
                    with self.assertRaises(LoiCauHinh): self._run()
        self.assertEqual(self._post_count("/v1/uploads"), 0)
        self.assertEqual(self._post_count("/v1/videos/generations"), 0)

    def test_quote_wrong_spec_or_estimated_not_accepted(self):
        good = {"currency": "USD", "unit": "per_second", "unit_price_usd": .05, "total_usd": .25}
        for wrong in ({"estimated": True}, {"model": "another-model"}, {"canonical_model": "another-model"},
                      {"quantity": 10}, {"spec": {"resolution": "1080P"}}, {"spec": {"duration": 10}},
                      {"spec": []}):
            with self.subTest(wrong=wrong), patch.object(self.mod, "_api_json", return_value=good | wrong):
                with self.assertRaises(LoiCauHinh): self.provider().lay_gia(5)
        with patch.object(self.mod, "_api_json", return_value=good | {"estimated": False, "model": "minimax-h3-max",
                          "spec": {"resolution": "480p", "duration": 5}, "quantity": 5}):
            self.assertEqual(self.provider().lay_gia(5), .25)

    def test_budget_checked_before_upload_and_after_actual_overage(self):
        self.ch["chung"]["ngan_sach_moi_video_usd"] = .2
        with patch.object(self.mod, "_api_json", side_effect=self._http):
            with self.assertRaises(VuotNganSach): self._run()
        self.assertEqual(self._post_count("/v1/uploads"), 0)
        self.ch["chung"]["ngan_sach_moi_video_usd"] = .3
        self.upload_cost = .1
        with patch.object(self.mod, "_api_json", side_effect=self._http):
            with self.assertRaises(VuotNganSach): self._run()
        self.assertEqual(self._post_count("/v1/uploads"), 1)
        self.assertEqual(self._post_count("/v1/videos/generations"), 0)
        self.assertEqual(self.da.tong_chi_phi(), .1)
        self.assertEqual(self._receipt()["status"], "uploaded")
        self.ch["chung"]["ngan_sach_moi_video_usd"] = 1
        with patch.object(self.mod, "_api_json", side_effect=self._http), patch.object(self.mod, "_tai_video", side_effect=self._download):
            self._run()
        self.assertEqual(self._post_count("/v1/uploads"), 1)
        self.assertEqual(self.da.tong_chi_phi(), .35)

    def test_poll_failure_resume_no_upload_submit_or_quote(self):
        def fail_poll(path, key, **kw):
            if path.startswith("/v1/tasks/"): raise RuntimeError("SECRET")
            return self._http(path, key, **kw)
        with patch.object(self.mod, "_api_json", side_effect=fail_poll):
            with self.assertRaises(RuntimeError) as caught: self._run()
        self.assertNotIn("SECRET", str(caught.exception))
        self.assertEqual(self._receipt()["status"], "pending")
        self.assertEqual(self.da.tong_chi_phi(), 0)
        self.ch["hinh_video"]["apimart"]["gia_da_xac_nhan_usd"] = 0
        with patch.object(self.mod, "_api_json", side_effect=self._http), patch.object(self.mod, "_tai_video", side_effect=self._download):
            self._run()
        self.assertEqual(self._post_count("/v1/pricing/model"), 1)
        self.assertEqual(self._post_count("/v1/uploads"), 1)
        self.assertEqual(self._post_count("/v1/videos/generations"), 1)
        self.assertEqual(self.da.tong_chi_phi(), .25)

    def test_download_failure_resume_no_api_no_double_charge(self):
        with patch.object(self.mod, "_api_json", side_effect=self._http), patch.object(self.mod, "_tai_video", side_effect=RuntimeError("offline")):
            with self.assertRaises(RuntimeError): self._run()
        self.assertEqual(self._receipt()["status"], "completed")
        with patch.object(self.mod, "_api_json") as api, patch.object(self.mod, "_tai_video", side_effect=self._download):
            self._run(); self._run()
            api.assert_not_called()
        self.assertEqual(self.da.tong_chi_phi(), .25)
        self.assertEqual(len(self.downloads), 1)

    def test_unknown_submit_blocks_repeat(self):
        def uncertain(path, key, **kwargs):
            if path == "/v1/videos/generations": raise TimeoutError("SECRET")
            return self._http(path, key, **kwargs)
        with patch.object(self.mod, "_api_json", side_effect=uncertain):
            with self.assertRaises(RuntimeError) as caught: self._run()
        self.assertNotIn("SECRET", str(caught.exception))
        self.assertEqual(self._receipt()["status"], "unknown")
        with patch.object(self.mod, "_api_json") as api:
            with self.assertRaises(LoiCauHinh): self._run()
            api.assert_not_called()

    def test_auth_rejection_safe_and_retry_reuses_uploaded_image(self):
        def rejected(path, key, **kw):
            if path == "/v1/videos/generations": raise LoiHttp(401, "SECRET")
            return self._http(path, key, **kw)
        with patch.object(self.mod, "_api_json", side_effect=rejected):
            with self.assertRaises(LoiCauHinh) as caught: self._run()
        self.assertIn("401", str(caught.exception)); self.assertNotIn("SECRET", str(caught.exception))
        self.assertEqual(json.loads(self.da.p("media_jobs", "dat_cho.json").read_text()), {})
        with patch.object(self.mod, "_api_json", side_effect=self._http), patch.object(self.mod, "_tai_video", side_effect=self._download):
            self._run()
        self.assertEqual(self._post_count("/v1/uploads"), 1)

    def test_failed_task_releases_hold_never_resubmits(self):
        self.status = "failed"
        with patch.object(self.mod, "_api_json", side_effect=self._http):
            with self.assertRaises(RuntimeError): self._run()
        self.assertEqual(json.loads(self.da.p("media_jobs", "dat_cho.json").read_text()), {})
        self.assertEqual(self.da.tong_chi_phi(), 0)
        with patch.object(self.mod, "_api_json") as api:
            with self.assertRaises(LoiCauHinh): self._run()
            api.assert_not_called()

    def test_bad_output_url_keeps_task_and_no_new_submission(self):
        self.task_url = "https://user:secret@evil.invalid/video.mp4"
        with patch.object(self.mod, "_api_json", side_effect=self._http), patch.object(self.mod, "_tai_video") as download:
            with self.assertRaises(RuntimeError) as caught: self._run()
            download.assert_not_called()
        self.assertNotIn("secret", str(caught.exception))
        self.task_url = ["https://upload.apimart.ai/video.mp4"]
        with patch.object(self.mod, "_api_json", side_effect=self._http), patch.object(self.mod, "_tai_video", side_effect=self._download):
            self._run()
        self.assertEqual(self._post_count("/v1/videos/generations"), 1)
        self.assertEqual(self.da.tong_chi_phi(), .25)

    def test_unknown_upload_does_not_retry_automatically(self):
        with patch.object(self.mod, "_api_json", side_effect=self._http), patch.object(self.mod, "_upload", side_effect=TimeoutError("SECRET")):
            with self.assertRaises(RuntimeError) as caught: self._run()
        self.assertNotIn("SECRET", str(caught.exception))
        with patch.object(self.mod, "_api_json") as api:
            with self.assertRaises(LoiCauHinh): self._run()
            api.assert_not_called()

    def test_invalid_duration_image_and_missing_confirmation_never_submit(self):
        with patch.object(self.mod, "_api_json") as api:
            for duration in (-1, 0, 15.1, float("inf"), float("nan")):
                with self.subTest(duration=duration), self.assertRaises(LoiCauHinh): self._run(giay=duration)
            self.anh.write_text("not an image")
            with self.assertRaises(LoiCauHinh): self._run()
            api.assert_not_called()

    def test_api_does_not_expose_response_body_or_follow_auth_redirect(self):
        error = urllib.error.HTTPError("https://api.apimart.ai/v1/balance", 401, "secret", {}, io.BytesIO(b"SECRET"))
        opener = Mock(); opener.open.side_effect = error
        with patch("urllib.request.build_opener", return_value=opener):
            with self.assertRaises(LoiHttp) as caught:
                self.mod._api_json("/v1/balance", "dummy-apimart-key")
        self.assertNotIn("SECRET", str(caught.exception))
        self.assertIsNone(self.mod._KhongChuyenHuong().redirect_request(None, None, 302, "", {}, "https://evil.invalid"))
        for value in ("http://example.com/video.mp4", "https://localhost/a", "https://127.0.0.1/a", "https://name:pass@host/a"):
            with self.subTest(value=value), self.assertRaises(ValueError): self.mod._url_cong_khai(value)


if __name__ == "__main__":
    unittest.main()
