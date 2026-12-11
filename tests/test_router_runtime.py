"""Khởi động 9Router bằng tiến trình giả; không chạy server thật trong test."""
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from whatif import router_runtime as runtime
from whatif.config import LoiCauHinh


class TestRouterRuntime(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(runtime._children, {}, clear=True))
        self.enterContext(patch("socket.create_connection", side_effect=AssertionError("Không mở mạng thật")))
        self.enterContext(patch("urllib.request.OpenerDirector.open", side_effect=AssertionError("Không gọi HTTP thật")))

    def test_chi_start_dia_chi_local_hop_le(self):
        self.assertEqual(runtime._local_address("http://localhost:20128/v1"), ("127.0.0.1", 20128))
        self.assertEqual(runtime._local_address("http://[::1]:20200/v1/"), ("::1", 20200))
        for url in ("https://localhost:20128/v1", "http://example.com:20128/v1", "http://0.0.0.0:20128/v1",
                    "http://localhost:0/v1", "http://localhost:65536/v1", "http://user:pass@localhost/v1",
                    "http://localhost/v1?port=1", "http://localhost/other", "", None):
            with self.subTest(url=url), self.assertRaises(LoiCauHinh):
                runtime.start_local_router(url)

    def test_da_chay_khong_mo_them(self):
        with patch.object(runtime, "_is_ready", return_value=True), patch.object(runtime, "_launch") as launch:
            self.assertIn("đã chạy", runtime.start_local_router("http://localhost:20128/v1"))
            launch.assert_not_called()

    def test_cong_ban_khong_restart_dich_vu_khac(self):
        with patch.object(runtime, "_is_ready", return_value=False), \
             patch.object(runtime, "_port_is_open", return_value=True), patch.object(runtime, "_launch") as launch:
            with self.assertRaisesRegex(RuntimeError, "Cổng 20128"):
                runtime.start_local_router("http://localhost:20128/v1")
            launch.assert_not_called()

    def test_start_dung_cong_va_cho_health(self):
        child = Mock(); child.poll.return_value = None
        with patch.object(runtime, "_is_ready", side_effect=[False, False, True]), \
             patch.object(runtime, "_port_is_open", return_value=False), \
             patch.object(runtime, "_launch", return_value=(child, Path("test.log"))) as launch, \
             patch.object(runtime.time, "sleep"):
            self.assertIn("Đã khởi động", runtime.start_local_router("http://localhost:20202/v1"))
            launch.assert_called_once_with("127.0.0.1", 20202)
            child.terminate.assert_not_called()

    def test_timeout_giu_child_va_bam_lai_chi_kiem_tiep(self):
        child = Mock(); child.poll.return_value = None
        with patch.object(runtime, "_is_ready", return_value=False), \
             patch.object(runtime, "_port_is_open", return_value=False), \
             patch.object(runtime, "_launch", return_value=(child, Path("test.log"))) as launch, \
             patch.object(runtime, "_START_TIMEOUT", 0):
            with self.assertRaisesRegex(RuntimeError, "chưa sẵn sàng"):
                runtime.start_local_router("http://localhost:20128/v1")
            with patch.object(runtime, "_wait_ready") as wait:
                runtime.start_local_router("http://127.0.0.1:20128/v1")
                wait.assert_called_once_with("127.0.0.1", 20128, child, Path("test.log"))
            launch.assert_called_once()
            child.terminate.assert_not_called()

    def test_child_dung_bao_loi_va_cho_phep_thu_lai(self):
        dead = Mock(); dead.poll.return_value = 1
        alive = Mock(); alive.poll.return_value = None
        with patch.object(runtime, "_is_ready", return_value=False), \
             patch.object(runtime, "_port_is_open", return_value=False), \
             patch.object(runtime, "_launch", side_effect=[(dead, Path("a.log")), (alive, Path("b.log"))]) as launch:
            with self.assertRaisesRegex(RuntimeError, "mã 1"):
                runtime.start_local_router("http://localhost:20128/v1")
            with patch.object(runtime, "_wait_ready"):
                runtime.start_local_router("http://localhost:20128/v1")
            self.assertEqual(launch.call_count, 2)

    def test_tim_npm_da_cai_va_chay_server_an_khong_qua_shell(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            package = root / "npm/node_modules/9router"
            app = package / "app"; app.mkdir(parents=True)
            for name in ("server.js", "custom-server.js"):
                (app / name).touch()
            node = root / "node with spaces/node.exe"; node.parent.mkdir(); node.touch()
            env = {"APPDATA": str(root), "LOCALAPPDATA": str(root), "ProgramFiles": str(root),
                   "ProgramFiles(x86)": str(root), "DATA_DIR": str(root / "data"), "NODE_PATH": ""}
            with patch.dict(os.environ, env), \
                 patch.object(runtime.shutil, "which", side_effect=lambda name: str(node) if name == "node" else None), \
                 patch.object(runtime.subprocess, "Popen") as popen:
                self.assertEqual(runtime._discover_installation(), (node.resolve(), package.resolve()))
                child, log = runtime._launch("127.0.0.1", 20202)
                args, kwargs = popen.call_args
                self.assertEqual(args[0], [str(node.resolve()), "--dns-result-order=ipv4first", str(app.resolve() / "custom-server.js")])
                self.assertNotIn("shell", kwargs)
                self.assertEqual(kwargs["env"]["PORT"], "20202")
                self.assertEqual(kwargs["env"]["HOSTNAME"], "127.0.0.1")
                self.assertIn(str(root / "data/runtime/node_modules"), kwargs["env"]["NODE_PATH"])
                self.assertEqual(kwargs["stdin"], subprocess.DEVNULL)
                if os.name == "nt":
                    self.assertTrue(kwargs["creationflags"] & subprocess.CREATE_NO_WINDOW)
                self.assertTrue(log.is_relative_to(root))


if __name__ == "__main__":
    unittest.main()
