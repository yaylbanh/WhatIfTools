"""Kiểm tra luồng media thủ công hoàn toàn offline, dữ liệu và âm thanh trong thư mục tạm."""
from __future__ import annotations

import copy
import json
import os
import subprocess
import tempfile
import unittest
import wave
from pathlib import Path
from unittest.mock import patch

from PySide6.QtGui import QImage

from whatif.buoc import hinh_video as hv
from whatif.buoc.giong import _chu_ky
from whatif.config import LoiCauHinh
from whatif.project import DuAn


def png(path: Path, color=0xFF123456) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    image = QImage(1280, 720, QImage.Format_RGB32)
    image.fill(color)
    if not image.save(str(path), "PNG"):
        raise AssertionError("Không ghi được ảnh test")
    return path


class FakeMedia:
    ten = "mock"

    def __init__(self):
        self.calls = []
        self.fail_once = False

    def tao_anh(self, prompt, refs, dich, job_file):
        self.calls.append(("anh", tuple(refs), dich, job_file, prompt))
        if self.fail_once:
            self.fail_once = False
            job_file.parent.mkdir(parents=True, exist_ok=True)
            job_file.write_text('{"request_id":"paid-once"}', encoding="utf-8")
            raise TimeoutError("poll tạm thời lỗi")
        return png(dich, 0xFF120000 + len(self.calls))

    def tao_video(self, prompt, anh, giay, dich, job_file):
        self.calls.append(("video", anh, dich, job_file, prompt))
        dich.parent.mkdir(parents=True, exist_ok=True)
        dich.write_bytes(b"offline-video")
        return dich


class TestHinhVideo(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="whatif-media-test-")
        self.root = Path(self.tmp.name)
        self.env = patch.dict(os.environ, {"WHATIF_DU_AN": str(self.root / "projects")})
        self.env.start()
        self.addCleanup(self.env.stop)
        self.addCleanup(self.tmp.cleanup)
        self.ch = {"hinh_video": {"nha_cung_cap": "mock", "phong_cach": "2D cartoon"},
                   "giong": {"nha_cung_cap": "mock", "toc_do": 1.0}}
        self.da = DuAn("test", self.ch, tao_moi=True)
        self.da.luu({"nhan_vat": [{"id": "hero", "ten": "Bạn", "mo_ta_hinh": "Young runner wearing a blue shirt."}],
                     "dao_cu": [{"id": "bus", "ten": "Xe buýt", "mo_ta_hinh": "Yellow city bus."}],
                     "canh": [{"id": "S001", "loi_doc": "Bạn chạy theo xe buýt.", "nhan_vat": ["hero"],
                               "dao_cu": ["bus"], "keyframe_prompt": "A runner beside a bus on a road.",
                               "motion_prompt": "The runner runs while the camera tracks."},
                              {"id": "S002", "loi_doc": "Bạn dừng lại.", "nhan_vat": ["hero"], "dao_cu": [],
                               "keyframe_prompt": "The runner resting.", "motion_prompt": "The runner breathes."}]})
        self.fake = FakeMedia()
        p = patch.object(hv, "_provider", return_value=self.fake)
        p.start()
        self.addCleanup(p.stop)

    def references(self):
        for loai, ma in (("nhan_vat", "hero"), ("dao_cu", "bus")):
            hv.tao_anh(self.da, loai, ma)
            hv.duyet_anh(self.da, loai, ma)

    def test_input_samples_copied_persisted_forwarded_and_separate(self):
        a, b = png(self.root / "a.png"), png(self.root / "b.png", 0xff567890)
        hv.them_anh_mau(self.da, "nhan_vat", "hero", [a, b])
        samples = hv.anh_mau_dau_vao(self.da, "nhan_vat", "hero")
        self.assertEqual(hv.cac_ban(self.da, "nhan_vat", "hero"), [])
        self.assertEqual(len(samples), 2)
        a.unlink(); b.unlink()
        fresh = DuAn("test", self.ch)
        result = hv.tao_anh(fresh, "nhan_vat", "hero")
        paths = tuple(hv.duong_dan_media(fresh, x["file"]) for x in samples)
        self.assertEqual(self.fake.calls[-1][1], paths)
        self.assertIn("distinctive", self.fake.calls[-1][4])
        self.assertEqual(len(result["anh_mau_dau_vao"]), 2)
        self.assertFalse(hv.anh_da_duyet(fresh, "nhan_vat", "hero"))
        self.assertEqual(hv.anh_mau_dau_vao(fresh, "dao_cu", "bus"), [])

    def test_sample_change_invalidates_approval_and_pending_request(self):
        hv.tao_anh(self.da, "nhan_vat", "hero"); hv.duyet_anh(self.da, "nhan_vat", "hero")
        sample = png(self.root / "sample.png")
        hv.them_anh_mau(self.da, "nhan_vat", "hero", [sample])
        self.assertFalse(hv.anh_da_duyet(self.da, "nhan_vat", "hero"))
        with self.assertRaises(LoiCauHinh): hv.duyet_anh(self.da, "nhan_vat", "hero")
        self.fake.fail_once = True
        with self.assertRaises(TimeoutError): hv.tao_anh(self.da, "nhan_vat", "hero")
        old_job = self.fake.calls[-1][3]
        entry = hv.anh_mau_dau_vao(self.da, "nhan_vat", "hero")[0]
        hv.go_anh_mau(self.da, "nhan_vat", "hero", entry["id"])
        self.assertTrue(hv.duong_dan_media(self.da, entry["file"]).exists())
        hv.tao_anh(self.da, "nhan_vat", "hero")
        self.assertNotEqual(self.fake.calls[-1][3], old_job)
        self.assertEqual(self.fake.calls[-1][1], ())

    def test_sample_validation_before_provider_and_batch_is_atomic(self):
        a = png(self.root / "a.png")
        bad = self.root / "bad.png"; bad.write_text("not an image")
        with self.assertRaises(LoiCauHinh): hv.them_anh_mau(self.da, "nhan_vat", "hero", [a, bad])
        self.assertEqual(hv.anh_mau_dau_vao(self.da, "nhan_vat", "hero"), [])
        with self.assertRaises(LoiCauHinh): hv.them_anh_mau(self.da, "nhan_vat", "hero", [a] * 5)
        hv.them_anh_mau(self.da, "nhan_vat", "hero", [a])
        sample = hv.anh_mau_dau_vao(self.da, "nhan_vat", "hero")[0]
        hv.duong_dan_media(self.da, sample["file"]).unlink()
        with self.assertRaises(LoiCauHinh): hv.tao_anh(self.da, "nhan_vat", "hero")
        self.assertEqual(self.fake.calls, [])

    def image(self):
        self.references()
        result = hv.tao_anh(self.da, "canh", "S001")
        hv.duyet_anh(self.da, "canh", "S001")
        return result

    def voice(self, seconds=0.5):
        p = self.da.p("am_thanh", "S001.wav")
        with wave.open(str(p), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(8000)
            w.writeframes(b"\0\0" * round(8000 * seconds))
        c = hv.tim_muc(self.da, "canh", "S001")
        c.update(am_thanh=self.da.tuong_doi(p), am_thanh_ky=_chu_ky(self.da.ch, c["loi_doc"]), thoi_luong=seconds)
        self.da.luu()
        return p

    def test_requires_every_approved_reference(self):
        hv.tao_anh(self.da, "nhan_vat", "hero")
        with self.assertRaisesRegex(LoiCauHinh, "duyệt ảnh tham chiếu"):
            hv.tao_anh(self.da, "canh", "S001")
        hv.duyet_anh(self.da, "nhan_vat", "hero")
        with self.assertRaisesRegex(LoiCauHinh, "bus"):
            hv.tao_anh(self.da, "canh", "S001")
        self.assertEqual(len(self.fake.calls), 1)

    def test_default_references_and_explicit_all_preserve_legacy_approval(self):
        result = self.image()
        scene = hv.tim_muc(self.da, "canh", "S001")
        chosen = {"nhan_vat": ["hero"], "dao_cu": ["bus"]}
        self.assertEqual(hv.tham_chieu_anh(self.da, "S001"), chosen)
        refs = [(x["id"], b["id"], hv._hash_file(p)) for x, b, p in hv._refs(self.da, scene)]
        legacy_hash = hv._hash(["canh", "S001", scene["keyframe_prompt"], "2D cartoon", refs])
        self.assertEqual(result["dau"], legacy_hash)
        hv.luu_prompt(self.da, "canh", "S001", scene["keyframe_prompt"], tham_chieu=chosen)
        fresh = DuAn("test", self.ch)
        self.assertEqual(hv.tham_chieu_anh(fresh, "S001"), chosen)
        self.assertTrue(hv.anh_da_duyet(fresh, "canh", "S001"))

    def test_deselected_missing_reference_becomes_text_and_does_not_block(self):
        hv.tao_anh(self.da, "nhan_vat", "hero")
        hv.duyet_anh(self.da, "nhan_vat", "hero")
        scene = hv.tim_muc(self.da, "canh", "S001")
        hv.luu_prompt(self.da, "canh", "S001", scene["keyframe_prompt"],
                      tham_chieu={"nhan_vat": ["hero"], "dao_cu": []})
        fresh = DuAn("test", self.ch)
        result = hv.tao_anh(fresh, "canh", "S001")
        hero = hv.ban_dang_chon(fresh, "nhan_vat", "hero")
        self.assertEqual(self.fake.calls[-1][1], (fresh.p(hero["file"]).resolve(),))
        self.assertIn("Xe buýt (bus): Yellow city bus.", result["prompt_gui"])
        self.assertIn("Apply the shared art style", result["prompt_gui"])
        self.assertIn("Image 1: Bạn (hero)", result["prompt_gui"])
        self.assertNotIn("Image 2:", result["prompt_gui"])
        self.assertEqual(hv.tim_muc(fresh, "canh", "S001")["dao_cu"], ["bus"])
        hv.duyet_anh(fresh, "canh", "S001")
        self.assertTrue(hv.anh_da_duyet(fresh, "canh", "S001"))

    def test_selected_missing_reference_still_blocks_after_optional_save(self):
        scene = hv.tim_muc(self.da, "canh", "S001")
        hv.luu_prompt(self.da, "canh", "S001", scene["keyframe_prompt"],
                      tham_chieu={"nhan_vat": [], "dao_cu": ["bus"]})
        with self.assertRaisesRegex(LoiCauHinh, "bus"):
            hv.tao_anh(self.da, "canh", "S001")
        self.assertEqual(self.fake.calls, [])

    def test_explicit_empty_references_can_generate_and_tracks_text_changes(self):
        scene = hv.tim_muc(self.da, "canh", "S001")
        hv.luu_prompt(self.da, "canh", "S001", scene["keyframe_prompt"],
                      tham_chieu={"nhan_vat": [], "dao_cu": []})
        result = hv.tao_anh(self.da, "canh", "S001")
        hv.duyet_anh(self.da, "canh", "S001")
        self.assertEqual(self.fake.calls[-1][1], ())
        self.assertIn("Bạn (hero): Young runner wearing a blue shirt.", result["prompt_gui"])
        self.assertNotIn("Reference images, in order:", result["prompt_gui"])
        self.assertTrue(hv.anh_da_duyet(self.da, "canh", "S001"))
        hv.luu_prompt(self.da, "nhan_vat", "hero", "Stick figure wearing a red shirt.")
        self.assertFalse(hv.anh_da_duyet(self.da, "canh", "S001"))
        with self.assertRaisesRegex(LoiCauHinh, "cũ"):
            hv.duyet_anh(self.da, "canh", "S001")
        self.assertTrue(self.da.p(result["file"]).exists())

    def test_reference_change_invalidates_media_and_keeps_history(self):
        image = self.image()
        self.voice()
        video = hv.tao_video(self.da, "S001", 1)
        scene = hv.tim_muc(self.da, "canh", "S001")
        hv.luu_prompt(self.da, "canh", "S001", scene["keyframe_prompt"],
                      tham_chieu={"nhan_vat": ["hero"], "dao_cu": []})
        self.assertFalse(hv.anh_da_duyet(self.da, "canh", "S001"))
        self.assertFalse(hv.video_hop_le(self.da, "S001"))
        self.assertTrue(hv.giong_hien_tai(self.da, "S001"))
        self.assertTrue(self.da.p(image["file"]).exists())
        self.assertTrue(self.da.p(video["file"]).exists())
        self.assertEqual(len(hv.cac_ban(self.da, "canh", "S001")), 1)
        self.assertEqual(len(hv.cac_ban(self.da, "canh", "S001", "video")), 1)

    def test_reference_selection_validation_does_not_partially_save(self):
        original = self.da.ke_hoach_file.read_bytes()
        bad_values = [False, [], {}, {"nhan_vat": [], "dao_cu": [], "other": []},
                      {"nhan_vat": "hero", "dao_cu": []}, {"nhan_vat": [True], "dao_cu": []},
                      {"nhan_vat": ["missing"], "dao_cu": []}, {"nhan_vat": ["bus"], "dao_cu": []}]
        for value in bad_values:
            with self.subTest(value=value), self.assertRaises(LoiCauHinh):
                hv.luu_prompt(self.da, "canh", "S001", "A different image.", "Different motion.",
                              tham_chieu=value)
            self.assertEqual(self.da.ke_hoach_file.read_bytes(), original)
            self.assertNotEqual(hv.tim_muc(self.da, "canh", "S001")["keyframe_prompt"], "A different image.")
        with self.assertRaises(LoiCauHinh):
            hv.luu_prompt(self.da, "nhan_vat", "hero", "A different image.",
                          tham_chieu={"nhan_vat": [], "dao_cu": []})
        self.assertEqual(self.da.ke_hoach_file.read_bytes(), original)

    def test_reference_order_and_duplicates_follow_scene_order(self):
        self.da.kh["nhan_vat"].append({"id": "rival", "ten": "Khang", "mo_ta_hinh": "White shirt."})
        scene = hv.tim_muc(self.da, "canh", "S001")
        scene["nhan_vat"].append("rival")
        self.da.luu()
        self.references()
        hv.tao_anh(self.da, "nhan_vat", "rival")
        hv.duyet_anh(self.da, "nhan_vat", "rival")
        hv.luu_prompt(self.da, "canh", "S001", scene["keyframe_prompt"],
                      tham_chieu={"nhan_vat": ["rival", "hero", "hero"], "dao_cu": ["bus", "bus"]})
        self.assertEqual(hv.tham_chieu_anh(self.da, "S001"),
                         {"nhan_vat": ["hero", "rival"], "dao_cu": ["bus"]})
        result = hv.tao_anh(self.da, "canh", "S001")
        self.assertIn("Image 1: Bạn (hero)", result["prompt_gui"])
        self.assertIn("Image 2: Khang (rival)", result["prompt_gui"])
        self.assertIn("Image 3: Xe buýt (bus)", result["prompt_gui"])
        self.assertEqual(len(self.fake.calls[-1][1]), 3)

    def test_one_click_generates_only_selected_and_keeps_versions(self):
        self.references()
        one = hv.tao_anh(self.da, "canh", "S001")
        self.assertFalse(hv.anh_da_duyet(self.da, "canh", "S001"))
        two = hv.tao_anh(self.da, "canh", "S001")
        self.assertNotEqual(one["file"], two["file"])
        self.assertTrue(self.da.p(one["file"]).exists())
        self.assertTrue(self.da.p(two["file"]).exists())
        self.assertEqual(len(self.fake.calls[-1][1]), 2)
        self.assertEqual(hv.cac_ban(self.da, "canh", "S002"), [])
        self.assertEqual(hv.cac_ban(self.da, "canh", "S001", "video"), [])
        hv.chon_ban(self.da, "canh", "S001", "anh", one["id"])
        self.assertEqual(hv.ban_dang_chon(self.da, "canh", "S001")["id"], one["id"])

    def test_retry_and_reload_keep_same_job_path(self):
        self.fake.fail_once = True
        with self.assertRaises(TimeoutError):
            hv.tao_anh(self.da, "nhan_vat", "hero")
        before = self.fake.calls[-1]
        reloaded = DuAn("test", self.ch)
        hv.tao_anh(reloaded, "nhan_vat", "hero")
        after = self.fake.calls[-1]
        self.assertEqual(before[2:4], after[2:4])
        hv.tao_anh(reloaded, "nhan_vat", "hero")
        self.assertNotEqual(after[2], self.fake.calls[-1][2])

    def test_generated_square_image_is_saved_but_cannot_be_approved(self):
        self.references()

        def square(prompt, refs, dich, job_file):
            dich.parent.mkdir(parents=True, exist_ok=True)
            image = QImage(1024, 1024, QImage.Format_RGB32)
            image.fill(0xFF345678)
            self.assertTrue(image.save(str(dich), "PNG"))
            return dich

        with patch.object(self.fake, "tao_anh", side_effect=square):
            result = hv.tao_anh(self.da, "canh", "S001")
        self.assertTrue(self.da.p(result["file"]).is_file())
        self.assertEqual(hv.ban_dang_chon(self.da, "canh", "S001")["id"], result["id"])
        self.assertEqual(len(hv.cac_ban(self.da, "canh", "S001")), 1)
        self.assertFalse(hv.tim_muc(self.da, "canh", "S001")["media"]["dang_cho"]["anh"])
        with self.assertRaisesRegex(LoiCauHinh, "16:9"):
            hv.duyet_anh(self.da, "canh", "S001")
        self.assertFalse(hv.anh_da_duyet(self.da, "canh", "S001"))
        with self.assertRaisesRegex(LoiCauHinh, "16:9"):
            hv.nhap_anh(self.da, "canh", "S001", self.da.p(result["file"]))

    def test_reset_unknown_job_keeps_receipt_and_makes_new_attempt(self):
        self.fake.fail_once = True
        with self.assertRaises(TimeoutError):
            hv.tao_anh(self.da, "nhan_vat", "hero")
        old = self.fake.calls[-1]
        hv.bo_luot_cho(self.da, "nhan_vat", "hero")
        self.assertTrue(old[3].exists())
        self.assertTrue(hv.tim_muc(self.da, "nhan_vat", "hero")["media"]["luot_bo_qua"])
        hv.tao_anh(self.da, "nhan_vat", "hero")
        self.assertNotEqual(old[3], self.fake.calls[-1][3])

    def test_approval_tracks_prompt_refs_style_and_not_motion(self):
        self.image()
        self.assertTrue(hv.anh_da_duyet(self.da, "canh", "S001"))
        c = hv.tim_muc(self.da, "canh", "S001")
        hv.luu_prompt(self.da, "canh", "S001", c["keyframe_prompt"], "A new camera motion.")
        self.assertTrue(hv.anh_da_duyet(self.da, "canh", "S001"))
        hv.tao_anh(self.da, "nhan_vat", "hero")
        hv.duyet_anh(self.da, "nhan_vat", "hero")
        self.assertFalse(hv.anh_da_duyet(self.da, "canh", "S001"))
        with self.assertRaisesRegex(LoiCauHinh, "cũ"):
            hv.duyet_anh(self.da, "canh", "S001")
        self.da.ch["hinh_video"]["phong_cach"] = "Different style"
        self.assertFalse(hv.anh_da_duyet(self.da, "nhan_vat", "hero"))

    def test_import_copies_file_and_checks_image_and_path(self):
        src = png(self.root / "mine.png")
        b = hv.nhap_anh(self.da, "nhan_vat", "hero", src)
        self.assertNotEqual(src, self.da.p(b["file"]))
        self.assertFalse(b["mock"])
        hv.duyet_anh(self.da, "nhan_vat", "hero")
        self.assertTrue(hv.anh_da_duyet(self.da, "nhan_vat", "hero"))
        fake = self.root / "fake.png"
        fake.write_bytes(b"not an image")
        with self.assertRaises(LoiCauHinh):
            hv.nhap_anh(self.da, "nhan_vat", "hero", fake)
        with self.assertRaises(LoiCauHinh):
            hv.duong_dan_media(self.da, "../escape.png")
        with self.assertRaises(LoiCauHinh):
            hv.tim_muc(self.da, "nhan_vat", "../../escape")

    def test_mock_references_cannot_be_used_for_real_generation(self):
        self.references()
        self.da.ch["hinh_video"]["nha_cung_cap"] = "9router"
        with self.assertRaisesRegex(LoiCauHinh, "ảnh thử"):
            hv.tao_anh(self.da, "canh", "S001")
        self.assertEqual(len(self.fake.calls), 2)

    def test_video_requires_approval_current_voice_and_full_duration(self):
        self.references()
        hv.tao_anh(self.da, "canh", "S001")
        with self.assertRaisesRegex(LoiCauHinh, "duyệt ảnh"):
            hv.tao_video(self.da, "S001", 1)
        hv.duyet_anh(self.da, "canh", "S001")
        with self.assertRaisesRegex(LoiCauHinh, "tạo giọng"):
            hv.tao_video(self.da, "S001", 1)
        self.voice(1.2)
        self.assertEqual(hv.giay_goi_y(self.da, "S001"), 2)
        with self.assertRaisesRegex(LoiCauHinh, "ít nhất 2"):
            hv.tao_video(self.da, "S001", 1)
        video = hv.tao_video(self.da, "S001", 2)
        self.assertEqual(video["giay"], 2)
        self.assertTrue(hv.video_hop_le(self.da, "S001"))
        c = hv.tim_muc(self.da, "canh", "S001")
        c["loi_doc"] += " Lời mới."
        self.da.luu()
        self.assertFalse(hv.giong_hien_tai(self.da, "S001"))
        self.assertFalse(hv.video_hop_le(self.da, "S001"))

    def test_complete_video_prompt_uses_style_and_only_current_scene_cast(self):
        self.da.kh["nhan_vat"].append({"id": "stranger", "ten": "Người khác", "mo_ta_hinh": "UNUSED PERSON"})
        self.da.kh["canh"][0]["tham_chieu_anh"] = {"nhan_vat": [], "dao_cu": []}
        self.da.luu()
        prompt = hv.prompt_video_mac_dinh(self.da, "S001")
        for text in ("2D cartoon", "Bạn (hero)", "Young runner wearing a blue shirt.",
                     "Xe buýt (bus)", "Yellow city bus.", "A runner beside a bus on a road.",
                     "The runner runs while the camera tracks.", "16:9"):
            self.assertIn(text, prompt)
        self.assertNotIn("UNUSED PERSON", prompt)
        self.assertNotIn("The runner resting.", prompt)
        second = hv.prompt_video_day_du(self.da, "S002")
        self.assertNotIn("Yellow city bus.", second)
        self.assertIn("The runner resting.", second)

    def test_text_video_needs_voice_but_no_images_or_approvals(self):
        self.da.ch["hinh_video"]["video_dau_vao"] = "prompt"
        with self.assertRaisesRegex(LoiCauHinh, "tạo giọng"):
            hv.tao_video(self.da, "S001", 1)
        self.voice(1.2)
        with self.assertRaisesRegex(LoiCauHinh, "ít nhất 2"):
            hv.tao_video(self.da, "S001", 1)
        with patch.object(hv, "_refs", side_effect=AssertionError("Không dùng ảnh mẫu")), \
             patch.object(hv, "anh_da_duyet", side_effect=AssertionError("Không kiểm ảnh")):
            video = hv.tao_video(self.da, "S001", 2)
            self.assertTrue(hv.video_hop_le(self.da, "S001"))
        self.assertIsNone(self.fake.calls[-1][1])
        self.assertEqual(self.fake.calls[-1][4], hv.prompt_video_day_du(self.da, "S001"))
        self.assertIsNone(video["anh_id"])
        self.assertEqual(video["dau_vao"], "prompt")
        self.assertEqual([call[0] for call in self.fake.calls], ["video"])
        self.assertEqual(hv.cac_ban(self.da, "canh", "S001"), [])
        self.assertEqual(hv.cac_ban(self.da, "nhan_vat", "hero"), [])

    def test_native_video_sends_exact_narration_without_tts_or_images(self):
        self.da.ch["hinh_video"].update(video_dau_vao="prompt", video_am_thanh="ai")
        expected = hv.prompt_video_day_du(self.da, "S001")
        self.assertIn("Bạn chạy theo xe buýt.", expected)
        self.assertIn("giọng kể tiếng Việt", expected)
        self.assertNotIn("giọng đọc sẽ được ghép riêng", expected)
        with patch.object(hv, "giong_hien_tai", side_effect=AssertionError("Không cần TTS")), \
             patch.object(hv, "_do_giay", side_effect=AssertionError("Không đo file TTS")), \
             patch.object(hv, "anh_da_duyet", side_effect=AssertionError("Không cần ảnh")):
            video = hv.tao_video(self.da, "S001", 5)
            self.assertTrue(hv.video_hop_le(self.da, "S001"))
            self.assertGreaterEqual(hv.giay_goi_y(self.da, "S001"), 5)
        self.assertEqual(self.fake.calls[-1][4], expected)
        self.assertIsNone(self.fake.calls[-1][1])
        self.assertEqual(video["am_thanh_video"], "ai")
        self.assertNotIn("am_thanh", hv.tim_muc(self.da, "canh", "S001"))
        with self.assertRaisesRegex(LoiCauHinh, "Không cần ghép giọng riêng"):
            hv.ghep_xem_truoc(self.da, "S001")

    def test_native_prompt_custom_edits_keep_live_narration_without_duplicates(self):
        old_default = hv.prompt_video_mac_dinh(self.da, "S001")
        custom = old_default + "\nMáy quay nhìn ngang; giữ chiếc xe màu vàng."
        hv.luu_prompt_video(self.da, "S001", custom)
        self.da.ch["hinh_video"].update(video_dau_vao="prompt", video_am_thanh="ai")
        current = hv.prompt_video_day_du(self.da, "S001")
        self.assertNotIn("giọng đọc sẽ được ghép riêng", current)
        self.assertIn("Máy quay nhìn ngang; giữ chiếc xe màu vàng.", current)
        self.assertEqual(hv.tim_muc(self.da, "canh", "S001")["video_prompt"], custom)
        # Repeatedly save the complete visible prompt; store only its editable visual portion.
        for _ in range(3):
            hv.luu_prompt_video(self.da, "S001", hv.prompt_video_day_du(self.da, "S001"))
        fresh = DuAn("test", self.ch)
        self.assertNotIn(hv._DAU_LOI, hv.tim_muc(fresh, "canh", "S001")["video_prompt"])
        fresh.kh["canh"][0]["loi_doc"] = "Chiếc xe buýt chạy đi."
        fresh.luu()
        updated = hv.prompt_video_day_du(fresh, "S001")
        self.assertEqual(updated.count(hv._DAU_LOI), 1)
        self.assertNotIn("Bạn chạy theo xe buýt.", updated)
        self.assertIn("Chiếc xe buýt chạy đi.", updated)
        self.assertIn("Máy quay nhìn ngang; giữ chiếc xe màu vàng.", updated)
        hv.luu_prompt_video(fresh, "S001", hv.prompt_video_mac_dinh(fresh, "S001"))
        self.assertNotIn("video_prompt", hv.tim_muc(fresh, "canh", "S001"))

    def test_native_voice_changes_invalidate_clip_but_tts_changes_do_not(self):
        self.da.ch["hinh_video"].update(video_dau_vao="prompt", video_am_thanh="ai")
        audio = self.voice(12)
        video = hv.tao_video(self.da, "S001", 5)
        audio.unlink()
        self.da.ch["giong"]["toc_do"] = 1.5
        self.assertTrue(hv.video_hop_le(self.da, "S001"))
        self.da.kh["canh"][0]["loi_doc"] = "Bạn chạy nhanh hơn."
        self.da.luu()
        self.assertFalse(hv.video_hop_le(self.da, "S001"))
        self.assertTrue(self.da.p(video["file"]).is_file())
        self.assertEqual(len(hv.cac_ban(self.da, "canh", "S001", "video")), 1)

    def test_native_pending_job_resumes_for_same_narration_and_mode_only(self):
        self.da.ch["hinh_video"].update(video_dau_vao="prompt", video_am_thanh="ai", video_nha_cung_cap="apimart")
        original = self.da.kh["canh"][0]["loi_doc"]
        job = hv._moi(self.da, "canh", "S001", "video", hv._hash([hv._dau_video(self.da, "S001"), 5]))
        receipt = self.da.p(job["job"]); receipt.parent.mkdir(parents=True, exist_ok=True)
        receipt.write_text(json.dumps({"loai": "apimart_video", "task_id": "native-task", "status": "pending"}))
        fresh = DuAn("test", self.ch)
        self.assertTrue(hv.video_co_task_cu(fresh, "S001", 5))
        fresh.kh["canh"][0]["loi_doc"] = "Lời đọc khác."
        fresh.luu()
        self.assertFalse(hv.video_co_task_cu(fresh, "S001", 5))
        fresh.kh["canh"][0]["loi_doc"] = original
        fresh.luu()
        self.assertTrue(hv.video_co_task_cu(fresh, "S001", 5))
        self.voice()
        fresh._kh = None
        fresh.ch["hinh_video"]["video_am_thanh"] = "tts"
        self.assertFalse(hv.video_co_task_cu(fresh, "S001", 5))
        self.assertTrue(receipt.exists())

    def test_native_image_video_keeps_approved_image_and_adds_narration(self):
        image = self.image()
        self.da.ch["hinh_video"]["video_am_thanh"] = "ai"
        video = hv.tao_video(self.da, "S001", 5)
        self.assertEqual(self.fake.calls[-1][1], self.da.p(image["file"]).resolve())
        self.assertIn("Bạn chạy theo xe buýt.", self.fake.calls[-1][4])
        self.assertIn("The runner runs while the camera tracks.", self.fake.calls[-1][4])
        self.assertEqual(video["anh_id"], image["id"])
        self.assertEqual(video["am_thanh_video"], "ai")
        self.assertTrue(hv.video_hop_le(self.da, "S001"))
        hv.luu_prompt(self.da, "canh", "S001", "Changed scene", "Camera pulls back")
        with self.assertRaisesRegex(LoiCauHinh, "duyệt ảnh"):
            hv.tao_video(self.da, "S001", 5)

    def test_native_rejects_missing_narration_and_unsupported_provider_before_work(self):
        self.da.ch["hinh_video"].update(video_dau_vao="prompt", video_am_thanh="ai")
        self.da.kh["canh"][0]["loi_doc"] = "  "
        self.da.luu()
        with self.assertRaisesRegex(LoiCauHinh, "Cần lời đọc"):
            hv.tao_video(self.da, "S001", 5)
        self.da.kh["canh"][0]["loi_doc"] = "Bạn chạy theo xe buýt."
        self.da.luu()
        self.da.ch["hinh_video"].update(nha_cung_cap="9router", video_nha_cung_cap="fal")
        with self.assertRaisesRegex(LoiCauHinh, "hỗ trợ APIMart"):
            hv.tao_video(self.da, "S001", 5)
        self.assertEqual(self.fake.calls, [])
        self.assertNotIn("media", hv.tim_muc(self.da, "canh", "S001"))

    def test_directing_reaches_video_provider_and_invalidates_changed_performance_or_voice(self):
        self.da.ch["hinh_video"].update(video_dau_vao="prompt", video_am_thanh="ai",
                                       video_nha_cung_cap="apimart")
        c = hv.tim_muc(self.da, "canh", "S001")
        c.update(dien_xuat="Vai sụp, mặt nhăn, chân kéo lê rồi cố gượng chạy tiếp.",
                 cam_xuc="cang_thang", giong_doc="Ngắt ngắn sau câu đầu; nhấn chậm ở câu cuối.",
                 thoi_luong_goi_y=8)
        self.da.luu()
        hv.luu_prompt_video(self.da, "S001", hv.prompt_video_mac_dinh(self.da, "S001"))
        self.assertNotIn("video_prompt", hv.tim_muc(self.da, "canh", "S001"))
        video = hv.tao_video(self.da, "S001", hv.giay_goi_y(self.da, "S001"))
        sent = self.fake.calls[-1][4]
        self.assertEqual(sent, hv.prompt_video_day_du(self.da, "S001"))
        for text in (c["dien_xuat"], c["giong_doc"], c["loi_doc"], "Sắc thái cảnh: căng thẳng"):
            self.assertIn(text, sent)
        self.assertLess(sent.index(c["giong_doc"]), sent.index("Lời đọc nguyên văn:"))
        self.assertEqual(video["giay"], 8)
        job = hv._moi(self.da, "canh", "S001", "video", hv._hash([hv._dau_video(self.da, "S001"), 8]))
        receipt = self.da.p(job["job"]); receipt.parent.mkdir(parents=True, exist_ok=True)
        receipt.write_text(json.dumps({"loai": "apimart_video", "task_id": "directed-task"}))
        self.assertTrue(hv.video_co_task_cu(self.da, "S001", 8))
        original = copy.deepcopy(self.da.kh)
        for field, value in (("dien_xuat", "Mắt chùng xuống, bàn tay run."),
                             ("giong_doc", "Hạ thấp giọng, ngắt lâu ở cuối câu.")):
            self.da.kh["canh"][0][field] = value; self.da.luu()
            self.assertFalse(hv.video_hop_le(self.da, "S001"))
            self.assertFalse(hv.video_co_task_cu(self.da, "S001", 8))
            self.assertTrue(self.da.p(video["file"]).exists())
            self.da.luu(copy.deepcopy(original))
        self.assertTrue(hv.video_hop_le(self.da, "S001"))

    def test_directing_keeps_manual_visual_edits_and_refreshes_voice_delivery(self):
        self.da.ch["hinh_video"].update(video_dau_vao="prompt", video_am_thanh="ai")
        c = hv.tim_muc(self.da, "canh", "S001")
        c.update(dien_xuat="Nhân vật cúi đầu, vai sụp.", giong_doc="Giọng buồn, ngắt dài.")
        self.da.luu()
        custom = "Giữ toàn cảnh con đường vắng. Nhân vật chạy lệch nhịp."
        hv.luu_prompt_video(self.da, "S001", custom)
        for _ in range(3):
            hv.luu_prompt_video(self.da, "S001", hv.prompt_video_day_du(self.da, "S001"))
        c = hv.tim_muc(self.da, "canh", "S001")
        c.update(dien_xuat="Nắm chặt tay, bước mạnh trở lại.", giong_doc="Giọng chắc hơn, nhấn cuối câu.")
        self.da.luu()
        updated = hv.prompt_video_day_du(self.da, "S001")
        self.assertTrue(updated.startswith(custom))
        self.assertEqual(updated.count("Giọng chắc hơn, nhấn cuối câu."), 1)
        self.assertNotIn("Giọng buồn, ngắt dài.", updated)
        self.assertNotIn("Nắm chặt tay", updated)  # User controls the visual override until rebuild.
        hv.luu_prompt_video(self.da, "S001", hv.prompt_video_mac_dinh(self.da, "S001"))
        self.assertIn("Nắm chặt tay", hv.prompt_video_day_du(self.da, "S001"))
        self.assertNotIn("video_prompt", hv.tim_muc(self.da, "canh", "S001"))

    def test_directing_image_video_uses_performance_with_tts_and_native_audio(self):
        image = self.image(); self.voice()
        c = hv.tim_muc(self.da, "canh", "S001")
        c.update(dien_xuat="Hai vai hạ thấp; bàn chân kéo lê trên đường.", cam_xuc="buon",
                 giong_doc="Giọng trầm, chậm dần ở cuối câu.")
        self.da.luu()
        for mode in ("tts", "ai"):
            self.da.ch["hinh_video"]["video_am_thanh"] = mode
            result = hv.tao_video(self.da, "S001", 5)
            sent = self.fake.calls[-1][4]
            self.assertIn(c["dien_xuat"], sent)
            self.assertIn("Sắc thái cảnh: buồn", sent)
            self.assertEqual(c["giong_doc"] in sent, mode == "ai")
            self.assertEqual(result["anh_id"], image["id"])
            self.assertTrue(hv.video_hop_le(self.da, "S001"))
            baseline = hv.tim_muc(self.da, "canh", "S001")["dien_xuat"]
            self.da.kh["canh"][0]["dien_xuat"] = "Gối chùng xuống rồi gượng dậy."
            self.da.luu()
            self.assertTrue(hv.anh_da_duyet(self.da, "canh", "S001"))
            self.assertFalse(hv.video_hop_le(self.da, "S001"))
            self.da.kh["canh"][0]["dien_xuat"] = baseline; self.da.luu()

    def test_directing_duration_and_legacy_prompt_compatibility(self):
        self.da.ch["hinh_video"].update(video_dau_vao="prompt", video_am_thanh="ai")
        legacy_prompt = hv.prompt_video_day_du(self.da, "S001")
        legacy_hash = hv._dau_video(self.da, "S001")
        self.da.kh["canh"][0]["cam_xuc"] = "buon"
        self.da.luu()
        self.assertEqual(hv.prompt_video_day_du(self.da, "S001"), legacy_prompt)
        self.assertEqual(hv._dau_video(self.da, "S001"), legacy_hash)
        for bad in (None, True, 0, 16, "8", 8.5, float("nan")):
            self.da.kh["canh"][0]["thoi_luong_goi_y"] = bad
            self.assertEqual(hv.giay_goi_y(self.da, "S001"), 5)
        self.da.kh["canh"][0]["thoi_luong_goi_y"] = 9
        self.assertEqual(hv.giay_goi_y(self.da, "S001"), 9)
        self.da.kh["canh"][0]["loi_doc"] = "Bạn " * 30
        self.assertEqual(hv.giay_goi_y(self.da, "S001"), 11)

    def test_custom_video_prompt_persists_and_reset_restores_live_composition(self):
        initial = hv.prompt_video_mac_dinh(self.da, "S001")
        hv.luu_prompt_video(self.da, "S001", initial)
        self.assertNotIn("video_prompt", hv.tim_muc(self.da, "canh", "S001"))
        custom = "Người que áo xanh chạy đuổi theo xe buýt vàng. Máy quay đi ngang."
        hv.luu_prompt_video(self.da, "S001", custom)
        fresh = DuAn("test", self.ch)
        self.assertEqual(hv.prompt_video_day_du(fresh, "S001"), custom)
        fresh.ch["hinh_video"]["phong_cach"] = "New drawing style"
        self.assertEqual(hv.prompt_video_day_du(fresh, "S001"), custom)
        current_default = hv.prompt_video_mac_dinh(fresh, "S001")
        hv.luu_prompt_video(fresh, "S001", current_default)
        self.assertNotIn("video_prompt", hv.tim_muc(fresh, "canh", "S001"))
        hv.luu_prompt(fresh, "nhan_vat", "hero", "Stick figure with a green cap.")
        self.assertIn("Stick figure with a green cap.", hv.prompt_video_day_du(fresh, "S001"))
        original_file = fresh.ke_hoach_file.read_bytes()
        for bad in ("", " \n ", None, False):
            with self.subTest(value=bad), self.assertRaises(LoiCauHinh):
                hv.luu_prompt_video(fresh, "S001", bad)
            self.assertEqual(fresh.ke_hoach_file.read_bytes(), original_file)

    def test_text_video_tracks_effective_prompt_and_keeps_voice_and_history(self):
        self.da.ch["hinh_video"]["video_dau_vao"] = "prompt"
        voice = self.voice(); original_audio = voice.read_bytes()
        video = hv.tao_video(self.da, "S001", 1)
        baseline = copy.deepcopy(self.da.kh)
        edits = (("nhan_vat", "mo_ta_hinh", "Red shirt."), ("dao_cu", "mo_ta_hinh", "Blue bus."),
                 ("canh", "keyframe_prompt", "Runner on a bridge."),
                 ("canh", "motion_prompt", "Camera follows from behind."))
        for loai, field, value in edits:
            with self.subTest(field=field, loai=loai):
                self.da.kh[loai][0][field] = value; self.da.luu()
                self.assertFalse(hv.video_hop_le(self.da, "S001"))
                self.assertTrue(hv.giong_hien_tai(self.da, "S001"))
                self.assertEqual(voice.read_bytes(), original_audio)
                self.assertTrue(self.da.p(video["file"]).is_file())
                self.da.luu(copy.deepcopy(baseline))
                self.assertTrue(hv.video_hop_le(self.da, "S001"))
        self.da.ch["hinh_video"]["phong_cach"] = "Pencil drawing"
        self.assertFalse(hv.video_hop_le(self.da, "S001"))
        self.da.ch["hinh_video"]["phong_cach"] = "2D cartoon"
        hv.luu_prompt_video(self.da, "S001", "A new full video prompt.")
        self.assertFalse(hv.video_hop_le(self.da, "S001"))
        self.assertEqual(len(hv.cac_ban(self.da, "canh", "S001", "video")), 1)

    def test_text_video_pending_job_resumes_only_for_same_complete_prompt(self):
        self.da.ch["hinh_video"].update(video_dau_vao="prompt", video_nha_cung_cap="apimart")
        self.voice()
        original = hv.prompt_video_day_du(self.da, "S001")
        job = hv._moi(self.da, "canh", "S001", "video", hv._hash([hv._dau_video(self.da, "S001"), 5]))
        receipt = self.da.p(job["job"]); receipt.parent.mkdir(parents=True, exist_ok=True)
        receipt.write_text(json.dumps({"loai": "apimart_video", "dau_vao": "prompt", "task_id": "text-task", "status": "pending"}))
        fresh = DuAn("test", self.ch)
        self.assertTrue(hv.video_co_task_cu(fresh, "S001", 5))
        hv.luu_prompt_video(fresh, "S001", original + " Camera from overhead.")
        self.assertFalse(hv.video_co_task_cu(fresh, "S001", 5))
        hv.luu_prompt_video(fresh, "S001", original)
        self.assertTrue(hv.video_co_task_cu(fresh, "S001", 5))
        self.assertFalse(hv.video_co_task_cu(fresh, "S001", 6))
        self.assertTrue(receipt.is_file())

    def test_image_video_hash_and_pending_key_remain_compatible(self):
        image = self.image(); audio = self.voice()
        scene = hv.tim_muc(self.da, "canh", "S001")
        legacy = hv._hash([image["id"], hv._hash_file(self.da.p(image["file"])),
                          hv._dau_anh(self.da, "canh", "S001"), scene["motion_prompt"],
                          scene["am_thanh_ky"], hv._hash_file(audio)])
        self.assertFalse(hv.video_tu_prompt(self.da))
        self.assertEqual(hv._dau_video(self.da, "S001"), legacy)
        before = hv._khoa_viec(self.da, legacy)
        self.da.ch["hinh_video"]["video_dau_vao"] = "anh"
        self.assertEqual(hv._khoa_viec(self.da, legacy), before)
        self.assertEqual(hv._dau_video(self.da, "S001"), legacy)
        self.da.ch["hinh_video"]["video_am_thanh"] = "tts"
        self.assertEqual(hv._khoa_viec(self.da, legacy), before)
        self.assertEqual(hv._dau_video(self.da, "S001"), legacy)
        self.da.ch["hinh_video"]["video_dau_vao"] = "prompt"
        self.assertNotEqual(hv._dau_video(self.da, "S001"), legacy)

    def test_motion_change_marks_existing_video_stale(self):
        self.image()
        self.voice()
        video = hv.tao_video(self.da, "S001", 1)
        c = hv.tim_muc(self.da, "canh", "S001")
        hv.luu_prompt(self.da, "canh", "S001", c["keyframe_prompt"], "Camera pulls back.")
        self.assertTrue(hv.anh_da_duyet(self.da, "canh", "S001"))
        self.assertFalse(hv.video_hop_le(self.da, "S001"))
        self.assertTrue(self.da.p(video["file"]).exists())

    def test_requote_does_not_create_another_pending_job(self):
        self.da.ch["hinh_video"]["apimart"] = {"model": "MiniMax-H3-Max", "gia_da_xac_nhan_usd": .1}
        first = hv._moi(self.da, "canh", "S001", "video", "same-content")
        self.da.ch["hinh_video"]["apimart"]["gia_da_xac_nhan_usd"] = .2
        second = hv._moi(self.da, "canh", "S001", "video", "same-content")
        self.assertEqual(first["job"], second["job"])
        self.da.ch["hinh_video"]["apimart"].pop("gia_da_xac_nhan_usd")
        self.assertEqual(first["job"], hv._moi(self.da, "canh", "S001", "video", "same-content")["job"])

    def test_find_existing_video_task_matches_provider_content_and_duration(self):
        self.da.ch["hinh_video"]["video_nha_cung_cap"] = "apimart"
        with patch.object(hv, "_dau_video", return_value="content"):
            job = hv._moi(self.da, "canh", "S001", "video", hv._hash(["content", 5]))
            receipt = self.da.p(job["job"])
            receipt.parent.mkdir(parents=True, exist_ok=True)
            receipt.write_text(json.dumps({"loai": "apimart_video", "task_id": "old-task", "status": "pending"}))
            self.assertTrue(hv.video_co_task_cu(self.da, "S001", 5))
            self.assertFalse(hv.video_co_task_cu(self.da, "S001", 6))
        with patch.object(hv, "_dau_video", return_value="changed-content"):
            self.assertFalse(hv.video_co_task_cu(self.da, "S001", 5))

    def test_preview_muxes_voice_and_invalidates_after_audio_changes(self):
        try:
            ff = hv._ffmpeg()
        except LoiCauHinh:
            self.skipTest("FFmpeg không có trên máy test")
        self.image()
        audio = self.voice(0.5)

        def video(prompt, anh, giay, dich, job_file):
            dich.parent.mkdir(parents=True, exist_ok=True)
            result = subprocess.run([ff, "-hide_banner", "-loglevel", "error", "-nostdin", "-n", "-loop", "1",
                                     "-i", str(anh), "-t", str(giay), "-r", "12", "-c:v", "libx264",
                                     "-pix_fmt", "yuv420p", "-preset", "ultrafast", str(dich)],
                                    capture_output=True, timeout=60,
                                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            self.assertEqual(result.returncode, 0, result.stderr.decode(errors="replace"))
            return dich

        with patch.object(self.fake, "tao_video", side_effect=video):
            hv.tao_video(self.da, "S001", 1)
        out = hv.ghep_xem_truoc(self.da, "S001")
        self.assertTrue(out.is_file())
        probe = subprocess.run([ff, "-hide_banner", "-i", str(out)], capture_output=True, text=True,
                               encoding="utf-8", errors="replace", timeout=30,
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        self.assertIn("Audio: aac", probe.stderr)
        self.assertIn("Video: h264", probe.stderr)
        self.assertAlmostEqual(hv._do_giay(out), 0.75, delta=0.15)
        self.assertEqual(hv.preview_hien_tai(self.da, "S001"), out)
        self.assertEqual(hv.ghep_xem_truoc(self.da, "S001"), out)
        with audio.open("ab") as f:
            f.write(b"changed audio bytes")
        self.assertIsNone(hv.preview_hien_tai(self.da, "S001"))
        self.assertFalse(hv.video_hop_le(self.da, "S001"))
        self.assertTrue(out.exists())


if __name__ == "__main__":
    unittest.main()
