"""Đổi provider ảnh không làm đổi tuyến video hoặc cần sửa pipeline."""
import unittest
from unittest.mock import Mock, patch

from whatif.config import LoiCauHinh
from whatif.providers.media import NHA_CUNG_CAP_ANH, NHA_CUNG_CAP_VIDEO
from whatif.providers.fal_media import FalMedia, MockMedia, lay_media


class TestMediaProviders(unittest.TestCase):
    def test_text_video_does_not_construct_or_validate_unused_image_provider(self):
        video = Mock()
        for image_provider in ("9router", "missing"):
            with self.subTest(image_provider=image_provider), \
                 patch.dict(NHA_CUNG_CAP_VIDEO, {"apimart": {"ten": "APIMart", "tao": lambda ch, da: video}}), \
                 patch("socket.create_connection", side_effect=AssertionError("Không được gọi mạng")), \
                 patch("whatif.providers.nine_router_media.NineRouterMedia", side_effect=AssertionError("Không cần provider ảnh")):
                p = lay_media({"hinh_video": {"nha_cung_cap": image_provider, "video_nha_cung_cap": "apimart",
                                               "video_dau_vao": "prompt", "9router": {"base_url": "not-a-url"}}})
                p.tao_video("full prompt", None, 5, "clip", "job")
                p.uoc_tinh("video", 0, 5)
        self.assertEqual(video.tao_video.call_count, 2)

    def test_new_image_adapter_leaves_video_independent(self):
        image, video = Mock(), Mock()
        with patch.dict(NHA_CUNG_CAP_ANH, {"new": {"ten": "New", "tao": lambda ch, da: image}}), \
                patch("whatif.providers.media._fal", return_value=video):
            p = lay_media({"hinh_video": {"nha_cung_cap": "new"}})
            p.tao_anh("prompt", ["ref"], "image", "job-image")
            p.tao_video("motion", "image", 5, "clip", "job-video")
            p.uoc_tinh("anh", 2, 5); p.uoc_tinh("video", 2, 5)
        image.tao_anh.assert_called_once_with("prompt", ["ref"], "image", "job-image")
        video.tao_video.assert_called_once_with("motion", "image", 5, "clip", "job-video")
        image.tao_video.assert_not_called()
        video.tao_anh.assert_not_called()
        image.uoc_tinh.assert_called_once_with("anh", 2, 5)
        video.uoc_tinh.assert_called_once_with("video", 2, 5)

    def test_fal_settings_are_separate_and_legacy_still_loads(self):
        ch = {"hinh_video": {"nha_cung_cap": "fal", "gia_anh_moi_mp_usd": .02,
                             "fal": {"gia_moi_mp_usd": .007},
                             "9router": {"gia_moi_anh_usd": .1}}}
        self.assertEqual(lay_media(ch).uoc_tinh("anh", 2), .021)
        del ch["hinh_video"]["fal"]
        self.assertEqual(FalMedia(ch).uoc_tinh("anh", 2), .06)

    def test_mock_and_unknown_provider(self):
        self.assertIsInstance(lay_media({"hinh_video": {"nha_cung_cap": "mock"}}), MockMedia)
        with self.assertRaises(LoiCauHinh):
            lay_media({"hinh_video": {"nha_cung_cap": "missing"}})

    def test_video_provider_is_independent_of_images(self):
        from whatif.providers.media import NHA_CUNG_CAP_VIDEO
        image, video = Mock(), Mock()
        with patch.dict(NHA_CUNG_CAP_ANH, {"test": {"ten": "Image", "tao": lambda ch, da: image}}), \
             patch.dict(NHA_CUNG_CAP_VIDEO, {"test": {"ten": "Video", "tao": lambda ch, da: video}}):
            p = lay_media({"hinh_video": {"nha_cung_cap": "test", "video_nha_cung_cap": "test"}})
            p.tao_video("move", "image", 5, "clip", "job")
            video.tao_video.assert_called_once_with("move", "image", 5, "clip", "job")
            image.tao_video.assert_not_called()
        with self.assertRaises(LoiCauHinh):
            lay_media({"hinh_video": {"nha_cung_cap": "fal", "video_nha_cung_cap": "missing"}})
