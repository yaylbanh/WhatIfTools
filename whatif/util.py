"""M0 - Tiện ích dùng chung: gọi HTTP (chỉ thư viện chuẩn), tải file, thử lại, đọc JSON từ AI, đo thời lượng."""
from __future__ import annotations

import json
import math
import re
import shutil
import subprocess
import time
import urllib.error
import urllib.request
import uuid
import wave
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Callable

from .config import LoiCauHinh
from .project import DuAn, VuotNganSach


class LoiHttp(RuntimeError):
    def __init__(self, ma: int, chi_tiet: str, ten: str = ""):
        self.ma, self.chi_tiet = ma, chi_tiet
        super().__init__(f"{ten} HTTP {ma}: {chi_tiet[:500]}")


# ------------------------------------------------------------------ HTTP
def _gui(req: urllib.request.Request, timeout: float, ten: str) -> bytes:
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read()
    except urllib.error.HTTPError as e:
        raise LoiHttp(e.code, e.read().decode("utf-8", errors="replace"), ten) from e
    except urllib.error.URLError as e:
        raise ConnectionError(f"{ten}: không kết nối được ({e.reason})") from e
    except TimeoutError as e:
        raise TimeoutError(f"{ten}: quá thời gian chờ") from e


def http_json(url: str, *, method: str = "GET", body: dict | None = None, headers: dict | None = None,
              timeout: float = 60, ten: str = "API") -> object:
    h = {"Accept": "application/json", **(headers or {})}
    data = None
    if body is not None:
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        h["Content-Type"] = "application/json"
    raw = _gui(urllib.request.Request(url, data=data, headers=h, method=method), timeout, ten)
    return json.loads(raw.decode("utf-8")) if raw.strip() else {}


def http_bytes(url: str, *, method: str = "POST", body: dict | None = None, headers: dict | None = None,
               timeout: float = 120, ten: str = "API") -> bytes:
    h = dict(headers or {})
    data = None
    if body is not None:
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        h["Content-Type"] = "application/json"
    return _gui(urllib.request.Request(url, data=data, headers=h, method=method), timeout, ten)


def http_form(url: str, truong: dict[str, str], *, headers: dict | None = None, timeout: float = 60,
              ten: str = "API") -> object:
    """POST multipart/form-data (chỉ trường chữ) - dùng cho ai33."""
    ranh_gioi = "----whatif" + uuid.uuid4().hex
    phan = []
    for k, v in truong.items():
        phan.append(f'--{ranh_gioi}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n')
    phan.append(f"--{ranh_gioi}--\r\n")
    h = {"Accept": "application/json", "Content-Type": f"multipart/form-data; boundary={ranh_gioi}",
         **(headers or {})}
    raw = _gui(urllib.request.Request(url, data="".join(phan).encode("utf-8"), headers=h, method="POST"),
               timeout, ten)
    return json.loads(raw.decode("utf-8"))


def tai_ve(url: str, dich: Path, timeout: float = 300) -> Path:
    raw = _gui(urllib.request.Request(url, headers={"User-Agent": "WhatIfTools"}), timeout, "tải file")
    if not raw:
        raise RuntimeError(f"Tải về rỗng: {url[:120]}")
    ghi_an_toan(dich, raw)
    return dich


def ghi_an_toan(dich: Path, du_lieu: bytes) -> None:
    dich.parent.mkdir(parents=True, exist_ok=True)
    tam = dich.with_name(dich.name + ".part")
    tam.write_bytes(du_lieu)
    tam.replace(dich)


def tim_url(obj: object) -> str | None:
    """Tìm URL file đầu tiên trong kết quả API (mỗi nhà cung cấp trả một kiểu)."""
    if isinstance(obj, str):
        return obj if obj.startswith("http") else None
    if isinstance(obj, dict):
        for k in ("url", "audio_url", "audioLink", "output_url", "file_url", "download_url"):
            v = obj.get(k)
            if isinstance(v, str) and v.startswith("http"):
                return v
        for v in obj.values():
            u = tim_url(v)
            if u:
                return u
    if isinstance(obj, list):
        for v in obj:
            u = tim_url(v)
            if u:
                return u
    return None


# ------------------------------------------------------------------ JSON từ AI
def trich_json(van_ban: str) -> object:
    """Lấy khối JSON trong câu trả lời của AI (bỏ ```json, chữ thừa trước/sau)."""
    s = van_ban.strip()
    m = re.search(r"```(?:json)?\s*(.*?)```", s, re.S)
    if m:
        s = m.group(1).strip()
    try:
        return json.loads(s)
    except json.JSONDecodeError:
        pass
    for mo, dong in (("{", "}"), ("[", "]")):
        i, j = s.find(mo), s.rfind(dong)
        if i != -1 and j > i:
            try:
                return json.loads(s[i:j + 1])
            except json.JSONDecodeError:
                continue
    raise ValueError("AI không trả về JSON hợp lệ. Đoạn đầu: " + van_ban[:300])


# ------------------------------------------------------------------ thử lại & song song
def thu_lai(ham: Callable, so_lan: int, ghi: Callable = print, ten: str = ""):
    """Lỗi tạm thời (mạng, 5xx, 429, JSON hỏng...) thì thử lại. Lỗi cấu hình/ngân sách/4xx khác thì dừng ngay."""
    loi_cuoi: Exception | None = None
    for lan in range(so_lan + 1):
        try:
            return ham()
        except (VuotNganSach, LoiCauHinh):
            raise
        except LoiHttp as e:
            if e.ma not in (408, 409, 425, 429) and e.ma < 500:
                raise
            loi_cuoi = e
        except Exception as e:  # noqa: BLE001
            loi_cuoi = e
        if lan < so_lan:
            cho = 4 * (lan + 1)
            ghi(f"  ! {ten}: {str(loi_cuoi)[:200]} - thử lại sau {cho}s")
            time.sleep(cho)
    assert loi_cuoi is not None
    raise loi_cuoi


def chay_song_song(da: DuAn, viec: list, ham: Callable, ten: str, nhan: Callable = lambda v: v["id"]) -> int:
    """Chạy nhiều việc cùng lúc, lưu kế hoạch sau mỗi việc xong. Trả về số việc lỗi."""
    if not viec:
        return 0
    so_luong = max(1, int(da.ch.get("chung", {}).get("chay_song_song", 3)))
    loi = xong = 0
    with ThreadPoolExecutor(max_workers=so_luong) as ex:
        tuong_lai = {ex.submit(ham, v): v for v in viec}
        for f in as_completed(tuong_lai):
            v = tuong_lai[f]
            try:
                f.result()
                xong += 1
                da.luu()
                da.ghi(f"  ✓ {ten} {nhan(v)} ({xong}/{len(viec)})")
            except VuotNganSach as e:
                da.ghi("  ■", e)
                for t in tuong_lai:
                    t.cancel()
                loi += 1
                break
            except Exception as e:  # noqa: BLE001
                loi += 1
                da.ghi(f"  ✗ {ten} {nhan(v)}: {str(e)[:300]}")
    da.luu()
    if loi:
        da.ghi(f"  {loi} việc lỗi. Chạy lại đúng lệnh này để làm tiếp phần còn thiếu.")
    return loi


# ------------------------------------------------------------------ âm thanh
def _kiem_thoi_luong(gia_tri: float, duong_dan: Path) -> float:
    if not math.isfinite(gia_tri) or gia_tri <= 0:
        raise RuntimeError(f"Thời lượng {duong_dan.name} không hợp lệ.")
    return gia_tri


def _ffmpeg_do_thoi_luong() -> str:
    ff = shutil.which("ffmpeg")
    if ff:
        return ff
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except (ImportError, RuntimeError) as e:
        raise LoiCauHinh("Cần FFmpeg để đo thời lượng. Mở lại WhatIfTools.bat để cài thư viện cần thiết, "
                         "hoặc cài FFmpeg và thêm vào PATH.") from e


def thoi_luong_am_thanh(duong_dan: Path) -> float:
    """Đọc WAV trực tiếp; ưu tiên ffprobe, dùng FFmpeg đi kèm app nếu thiếu ffprobe."""
    duong_dan = Path(duong_dan)
    if not duong_dan.is_file():
        raise RuntimeError(f"Không thấy file âm thanh: {duong_dan.name}")
    if duong_dan.suffix.lower() == ".wav":
        try:
            with wave.open(str(duong_dan), "rb") as w:
                return _kiem_thoi_luong(w.getnframes() / float(w.getframerate()), duong_dan)
        except (wave.Error, EOFError, ZeroDivisionError):
            pass
    probe = shutil.which("ffprobe")
    args = ([probe, "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(duong_dan)]
            if probe else [_ffmpeg_do_thoi_luong(), "-hide_banner", "-nostdin", "-i", str(duong_dan)])
    try:
        kq = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30,
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except subprocess.TimeoutExpired as e:
        raise RuntimeError(f"Quá thời gian đo thời lượng {duong_dan.name} (30 giây).") from e
    except OSError as e:
        raise LoiCauHinh("Không chạy được FFmpeg/ffprobe. Mở lại WhatIfTools.bat hoặc kiểm tra đường dẫn FFmpeg.") from e
    if probe:
        try:
            if kq.returncode:
                raise ValueError("ffprobe báo lỗi")
            return _kiem_thoi_luong(float(kq.stdout.strip()), duong_dan)
        except ValueError as e:
            raise RuntimeError(f"Không đọc được thời lượng {duong_dan.name}: {kq.stderr.strip()[:200]}") from e
    # FFmpeg -i không có đầu ra trả mã 1 dù đọc metadata thành công.
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", kq.stderr)
    if not m:
        raise RuntimeError(f"Không đọc được thời lượng {duong_dan.name}: {kq.stderr.strip()[:200]}")
    return _kiem_thoi_luong(int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3]), duong_dan)
