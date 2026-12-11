"""Đo thời lượng offline: không cần ffprobe hoặc API thật."""
from __future__ import annotations

import subprocess
import sys
import tempfile
import types
import unittest
import wave
from pathlib import Path
from unittest.mock import patch

from whatif import util
from whatif.config import LoiCauHinh


class TestDoThoiLuong(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="whatif-audio-test-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.mp3 = self.root / "giong.mp3"
        self.mp3.write_bytes(b"offline fixture")

    def test_wav_direct_does_not_need_external_process(self):
        p = self.root / "voice.wav"
        with wave.open(str(p), "wb") as w:
            w.setparams((1, 2, 8000, 0, "NONE", "not compressed"))
            w.writeframes(b"\0\0" * 10000)
        with patch.object(util.subprocess, "run") as run:
            self.assertEqual(util.thoi_luong_am_thanh(p), 1.25)
            run.assert_not_called()

    def test_uses_bundled_ffmpeg_without_ffprobe(self):
        fake = types.SimpleNamespace(get_ffmpeg_exe=lambda: "bundled-ffmpeg.exe")
        result = subprocess.CompletedProcess([], 1, "", "Duration: 01:02:03.45, start: 0.000000, bitrate: 128 kb/s")
        with patch.object(util.shutil, "which", return_value=None), \
                patch.dict(sys.modules, {"imageio_ffmpeg": fake}), \
                patch.object(util.subprocess, "run", return_value=result) as run:
            self.assertAlmostEqual(util.thoi_luong_am_thanh(self.mp3), 3723.45)
            args, kw = run.call_args
            self.assertEqual(args[0][0], "bundled-ffmpeg.exe")
            self.assertIn("-nostdin", args[0])
            self.assertEqual(kw["timeout"], 30)
            self.assertEqual(kw["creationflags"], getattr(subprocess, "CREATE_NO_WINDOW", 0))

    def test_prefers_existing_ffprobe(self):
        result = subprocess.CompletedProcess([], 0, "2.125\n", "")
        with patch.object(util.shutil, "which", return_value="C:/ffprobe.exe"), \
                patch.object(util.subprocess, "run", return_value=result) as run:
            self.assertEqual(util.thoi_luong_am_thanh(self.mp3), 2.125)
            self.assertEqual(run.call_args.args[0][0], "C:/ffprobe.exe")

    def test_rejects_nonfinite_zero_negative_and_invalid_probe(self):
        for value in ("nan", "inf", "-1", "0", "N/A"):
            with self.subTest(value=value), patch.object(util.shutil, "which", return_value="ffprobe"), \
                    patch.object(util.subprocess, "run", return_value=subprocess.CompletedProcess([], 0, value, "")):
                with self.assertRaises(RuntimeError):
                    util.thoi_luong_am_thanh(self.mp3)

    def test_no_duration_and_zero_duration_are_rejected(self):
        for stderr in ("Invalid data found when processing input", "Duration: 00:00:00.00"):
            with self.subTest(stderr=stderr), patch.object(util.shutil, "which", return_value=None), \
                    patch.object(util, "_ffmpeg_do_thoi_luong", return_value="ffmpeg"), \
                    patch.object(util.subprocess, "run", return_value=subprocess.CompletedProcess([], 1, "", stderr)):
                with self.assertRaises(RuntimeError):
                    util.thoi_luong_am_thanh(self.mp3)

    def test_probe_timeout_has_clear_error(self):
        with patch.object(util.shutil, "which", return_value="ffprobe"), \
                patch.object(util.subprocess, "run", side_effect=subprocess.TimeoutExpired("ffprobe", 30)):
            with self.assertRaisesRegex(RuntimeError, "30 giây"):
                util.thoi_luong_am_thanh(self.mp3)

    def test_missing_all_executables_has_install_guidance(self):
        with patch.object(util.shutil, "which", return_value=None), \
                patch.dict(sys.modules, {"imageio_ffmpeg": None}):
            with self.assertRaisesRegex(LoiCauHinh, "WhatIfTools.bat"):
                util.thoi_luong_am_thanh(self.mp3)

    def test_real_local_mp3_works_with_no_ffprobe_on_path(self):
        try:
            import imageio_ffmpeg
            exe = imageio_ffmpeg.get_ffmpeg_exe()
        except (ImportError, RuntimeError):
            self.skipTest("Máy test không có FFmpeg đi kèm")
        self.mp3.unlink()
        made = subprocess.run([exe, "-hide_banner", "-loglevel", "error", "-nostdin", "-n", "-f", "lavfi",
                               "-i", "sine=frequency=440:duration=0.8", "-c:a", "libmp3lame", str(self.mp3)],
                              capture_output=True, timeout=30,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        self.assertEqual(made.returncode, 0, made.stderr.decode(errors="replace"))
        with patch.object(util.shutil, "which", return_value=None):
            self.assertAlmostEqual(util.thoi_luong_am_thanh(self.mp3), 0.8, delta=0.1)


if __name__ == "__main__":
    unittest.main()
