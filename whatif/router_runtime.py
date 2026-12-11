"""Khởi động bản 9Router đã cài trên máy; không cài thêm hoặc gọi model AI."""
from __future__ import annotations

import http.client
import ipaddress
import json
import os
import shutil
import socket
import subprocess
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from .config import LoiCauHinh

_START_TIMEOUT = 25.0
_PROBE_TIMEOUT = 0.75
_start_lock = threading.Lock()
_children: dict[tuple[str, int], tuple[subprocess.Popen, Path]] = {}


def _local_address(base_url: str) -> tuple[str, int]:
    try:
        u = urllib.parse.urlsplit(base_url.strip())
        host = (u.hostname or "").lower()
        port = u.port if u.port is not None else 80
        if (u.scheme != "http" or u.username is not None or u.password is not None
                or u.query or u.fragment or not 1 <= port <= 65535
                or u.path.rstrip("/") not in ("", "/v1")):
            raise ValueError
        if host == "localhost":
            host = "127.0.0.1"
        else:
            address = ipaddress.ip_address(host)
            if not address.is_loopback:
                raise ValueError
            host = address.compressed
        return host, port
    except (AttributeError, ValueError):
        raise LoiCauHinh("Start 9Router chỉ mở dịch vụ trên máy này. Đặt địa chỉ HTTP local trong "
                         "Cài đặt → Phân tích, ví dụ http://localhost:20128/v1.") from None


def _origin(host: str, port: int) -> str:
    return f"http://{'[' + host + ']' if ':' in host else host}:{port}"


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *_args, **_kwargs):
        return None


def _is_ready(host: str, port: int) -> bool:
    # Không chuyển phép kiểm dịch vụ local qua proxy hoặc địa chỉ redirect khác.
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect())
    request = urllib.request.Request(_origin(host, port) + "/api/health",
                                     headers={"Accept": "application/json"})
    try:
        with opener.open(request, timeout=_PROBE_TIMEOUT) as response:
            d = json.loads(response.read(4096).decode("utf-8"))
            return response.status == 200 and isinstance(d, dict) and d.get("ok") is True
    except (OSError, ValueError, urllib.error.URLError, http.client.HTTPException):
        return False


def _port_is_open(host: str, port: int) -> bool:
    try:
        with socket.create_connection((host, port), timeout=_PROBE_TIMEOUT):
            return True
    except OSError:
        return False


def _discover_installation() -> tuple[Path, Path]:
    roots, nodes = [], []
    for name in ("9router", "9router.cmd", "9router.ps1"):
        found = shutil.which(name)
        if found:
            parent = Path(found).resolve().parent
            roots.extend((parent / "node_modules" / "9router", parent))
            nodes.append(parent / "node.exe")
    if os.environ.get("APPDATA"):
        roots.append(Path(os.environ["APPDATA"]) / "npm" / "node_modules" / "9router")
    # Một số máy đã cài Node/9Router qua dub-voice; chỉ tìm file, không import app đó.
    managed = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData/Local") / "dub-voice/tools"
    roots.append(managed / "npm/node_modules/9router")
    for name in ("node", "node.exe"):
        found = shutil.which(name)
        if found:
            nodes.insert(0, Path(found))
    for key in ("ProgramFiles", "ProgramFiles(x86)"):
        if os.environ.get(key):
            nodes.append(Path(os.environ[key]) / "nodejs/node.exe")
    nodes.extend(sorted((managed / "node").glob("node-v*-win-*/node.exe"), reverse=True))
    package = next((p for p in roots if all((p / "app" / f).is_file()
                                           for f in ("custom-server.js", "server.js"))), None)
    if package is None:
        raise LoiCauHinh("Chưa tìm thấy 9Router đã cài. Cài 9Router trên máy rồi bấm Start lại.")
    node = next((p for p in dict.fromkeys(nodes) if p.is_file()), None)
    if node is None:
        raise LoiCauHinh("Chưa tìm thấy Node.js để chạy 9Router. Cài Node.js rồi mở lại app.")
    return node.resolve(), package.resolve()


def _launch(host: str, port: int) -> tuple[subprocess.Popen, Path]:
    node, package = _discover_installation()
    app = package / "app"
    env = os.environ.copy()
    data_dir = Path(env.get("DATA_DIR") or (
        str(Path(env.get("APPDATA") or Path.home()) / "9router") if os.name == "nt"
        else str(Path.home() / ".9router")))
    env.update(PORT=str(port), HOSTNAME=host,
               PATH=str(node.parent) + os.pathsep + env.get("PATH", ""),
               NODE_PATH=os.pathsep.join(filter(None, (
                   str(data_dir / "runtime/node_modules"), str(app / "node_modules"), env.get("NODE_PATH", "")))))
    log_path = Path(os.environ.get("LOCALAPPDATA") or Path.home() / ".local/state") / "WhatIfTools/logs/9router-startup.log"
    options = ({"creationflags": subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP}
               if os.name == "nt" else {"start_new_session": True})
    try:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        with log_path.open("ab") as output:
            # cli.js dừng các tiến trình/cổng cũ; chạy đúng server con của nó để không restart dịch vụ có sẵn.
            process = subprocess.Popen(
                [str(node), "--dns-result-order=ipv4first", str(app / "custom-server.js")],
                cwd=str(app), env=env, stdin=subprocess.DEVNULL, stdout=output,
                stderr=subprocess.STDOUT, close_fds=True, **options)
    except OSError:
        raise RuntimeError(f"Không khởi động được 9Router. Kiểm tra Node.js và quyền ghi log tại {log_path}.") from None
    return process, log_path


def _wait_ready(host: str, port: int, process: subprocess.Popen, log_path: Path) -> None:
    end = time.monotonic() + _START_TIMEOUT
    while True:
        code = process.poll()
        if code is not None:
            raise RuntimeError(f"9Router đã dừng khi khởi động (mã {code}). Xem log: {log_path}")
        if _is_ready(host, port):
            return
        if time.monotonic() >= end:
            raise RuntimeError("9Router chưa sẵn sàng sau 25 giây. Bấm Start để kiểm tra tiếp; "
                               f"không mở thêm tiến trình. Log: {log_path}")
        time.sleep(0.25)


def start_local_router(base_url: str) -> str:
    """Gọi trong worker: kiểm dịch vụ, mở nếu chưa chạy, đợi endpoint health sẵn sàng."""
    host, port = _local_address(base_url)
    address = (host, port)
    with _start_lock:
        if _is_ready(host, port):
            return f"9Router đã chạy tại {_origin(host, port)}."
        old = _children.get(address)
        if old is not None and old[0].poll() is None:
            _wait_ready(host, port, *old)
            return f"9Router đã sẵn sàng tại {_origin(host, port)}."
        _children.pop(address, None)
        if _port_is_open(host, port):
            raise RuntimeError(f"Cổng {port} đang được dùng nhưng 9Router chưa sẵn sàng. "
                               "Chưa mở thêm tiến trình; kiểm tra 9Router đang chạy rồi thử lại.")
        child = _launch(host, port)
        _children[address] = child
        _wait_ready(host, port, *child)
        return f"Đã khởi động 9Router tại {_origin(host, port)}."
