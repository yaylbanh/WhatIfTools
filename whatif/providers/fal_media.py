"""Ảnh/video: fal queue, bản thử và bộ chọn nhà cung cấp.

Mỗi yêu cầu có biên nhận lưu trước khi gửi. Lỗi hỏi trạng thái/tải file không
gửi lại yêu cầu trả phí; mất phản hồi lúc gửi phải được người dùng xử lý riêng.
"""
from __future__ import annotations

import base64
import hashlib
import json
import math
import shutil
import struct
import subprocess
import threading
import time
import urllib.parse
import uuid
import zlib
from pathlib import Path

from ..config import LoiCauHinh, lay_khoa
from ..util import LoiHttp, ghi_an_toan, http_json, tai_ve

_KHOA = threading.RLock()
ANH_MODEL = "fal-ai/flux-2/flash"
ANH_SUA_MODEL = "fal-ai/flux-2/flash/edit"
VIDEO_MODEL = "minimax/h3-max-turbo/image-to-video"
PHONG_CACH = ("Original 2D cel-shaded animation, clean expressive outlines, consistent character "
              "proportions, detailed painted Vietnamese environments, cinematic composition. "
              "No photorealism, no 3D render, no logos, no text or watermark.")


def chuan_hoa_khoa_fal(value: str) -> str:
    """Bỏ phần bao ngoài khi dán từ hướng dẫn; không ghi khóa vào lỗi/nhật ký."""
    key = value.strip()
    for _ in range(4):
        if len(key) >= 2 and key[0] == key[-1] and key[0] in ('"', "'"):
            key = key[1:-1].strip()
        elif key.upper().startswith("FAL_KEY="):
            key = key.split("=", 1)[1].strip()
        elif key.lower().startswith("key "):
            key = key[4:].strip()
        else:
            break
    if not key or key.lower() == "key":
        raise LoiCauHinh("Chưa nhập API key fal.ai.")
    if any(c.isspace() or ord(c) < 33 or ord(c) > 126 for c in key):
        raise LoiCauHinh("Khóa fal có khoảng trắng hoặc ký tự lạ bên trong. Copy lại đầy đủ giá trị khóa.")
    return key


def _loi_xac_thuc_fal(code: int) -> str:
    if code == 401:
        return ("fal.ai không chấp nhận khóa đang gửi (HTTP 401). Kiểm tra khóa tại dashboard fal.ai, "
                "dán đầy đủ vào Cài đặt → Video (fal.ai), bấm Kiểm tra khóa rồi Lưu. "
                "Đây là lỗi xác thực; chưa đủ căn cứ kết luận thiếu số dư hoặc sai model.")
    return ("fal.ai từ chối quyền truy cập (HTTP 403). Kiểm tra quyền của khóa và trạng thái tài khoản. "
            "Chưa thể kết luận khóa sai chỉ từ mã lỗi này.")


def kiem_tra_khoa_fal(key: str, model: str = VIDEO_MODEL) -> str:
    """GET API yêu cầu xác thực; không POST tạo ảnh/video, không trả dữ liệu tài khoản ra UI."""
    key = chuan_hoa_khoa_fal(key)
    url = "https://api.fal.ai/v1/models/requests/by-endpoint?" + urllib.parse.urlencode(
        {"endpoint_id": model, "limit": 1})
    try:
        result = http_json(url, headers={"Authorization": "Key " + key}, timeout=20, ten="fal.ai")
    except LoiHttp as e:
        if e.ma in (401, 403):
            raise LoiCauHinh(_loi_xac_thuc_fal(e.ma)) from None
        raise LoiCauHinh(f"Kiểm tra fal nhận HTTP {e.ma}; chưa xác minh được khóa. Không tạo video.") from None
    except Exception:
        raise LoiCauHinh("Không kiểm tra được fal do kết nối hoặc phản hồi lỗi. Chưa kết luận khóa sai; thử lại sau.") from None
    if not isinstance(result, dict) or not isinstance(result.get("items"), list):
        raise LoiCauHinh("Phản hồi fal không đúng định dạng; chưa xác minh được khóa.")
    return ("fal đã chấp nhận khóa cho API kiểm tra. Bấm Lưu để dùng khóa này. "
            "Không tạo ảnh/video; kiểm tra này chưa xác nhận số dư hay quyền chạy model video.")


def luu_json(p: Path, d: dict) -> None:
    ghi_an_toan(Path(p), json.dumps(d, ensure_ascii=False, indent=2).encode("utf-8"))


def loai_anh(raw: bytes) -> str:
    if raw.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if raw.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if raw[:4] == b"RIFF" and raw[8:12] == b"WEBP":
        return "image/webp"
    raise LoiCauHinh("File không phải ảnh PNG, JPEG hoặc WebP hợp lệ.")


def anh_data_uri(p: Path) -> str:
    p = Path(p)
    if not p.is_file():
        raise LoiCauHinh("Chưa có ảnh đầu vào. Chọn và duyệt ảnh trước.")
    if p.stat().st_size > 20 * 1024 * 1024:
        raise LoiCauHinh("Ảnh đầu vào quá 20 MB. Hãy dùng ảnh nhỏ hơn.")
    raw = p.read_bytes()
    return f"data:{loai_anh(raw)};base64,{base64.b64encode(raw).decode('ascii')}"


def ffmpeg_exe() -> str:
    p = shutil.which("ffmpeg")
    if p:
        return p
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except (ImportError, RuntimeError) as e:
        raise LoiCauHinh("Cần FFmpeg để ghép xem trước. Mở lại WhatIfTools.bat để cài thư viện cần thiết.") from e


def chay_ffmpeg(args: list[str]) -> None:
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    kq = subprocess.run([ffmpeg_exe(), "-hide_banner", "-loglevel", "error", "-nostdin", *args],
                        capture_output=True, timeout=180, creationflags=flags)
    if kq.returncode:
        raise RuntimeError("Không dựng được bản xem trước. " + kq.stderr.decode("utf-8", errors="replace")[-500:])


class BienNhan:
    """Giữ chỗ chi phí cho yêu cầu đang chạy, kể cả sau khi tắt app."""

    def __init__(self, da, p: Path):
        self.da, self.p = da, Path(p)
        self.id = hashlib.sha256(str(self.p.resolve()).encode()).hexdigest()[:24]
        self.reservations = da.p("media_jobs", "dat_cho.json") if da else None

    def doc(self) -> dict:
        return json.loads(self.p.read_text(encoding="utf-8")) if self.p.exists() else {}

    def luu(self, d: dict) -> None:
        luu_json(self.p, d)

    def _reservations(self):
        return json.loads(self.reservations.read_text(encoding="utf-8")) if self.reservations.exists() else {}

    def dat_cho(self, gia: float) -> None:
        if not math.isfinite(gia) or gia < 0:
            raise LoiCauHinh("Giá ước tính phải là số hữu hạn, không âm.")
        if not self.da:
            return
        with _KHOA:
            ds = self._reservations()
            self.da.kiem_ngan_sach(gia + sum(float(v) for k, v in ds.items() if k != self.id))
            ds[self.id] = gia
            luu_json(self.reservations, ds)

    def bo_dat_cho(self) -> None:
        if self.da:
            with _KHOA:
                ds = self._reservations()
                ds.pop(self.id, None)
                luu_json(self.reservations, ds)

    def ghi_tien(self, d: dict) -> None:
        if self.da:
            with _KHOA:
                tag = "media:" + self.id
                cu = self.da.chi_phi_file.read_text(encoding="utf-8") if self.da.chi_phi_file.exists() else ""
                if tag not in cu:
                    self.da.ghi_chi_phi(d["loai"], float(d["gia"]), tag + " (ước tính)")
                self.bo_dat_cho()
        d["da_ghi_tien"] = True
        self.luu(d)


class FalMedia:
    ten = "fal.ai"

    def __init__(self, ch: dict, da=None):
        self.ch, self.da = ch.get("hinh_video", {}), da
        self.anh_ch = self.ch.get("fal", {})

    def uoc_tinh(self, loai: str, so_tham_chieu: int = 0, giay: int = 5) -> float:
        if loai == "video":
            res = self.ch.get("video_do_phan_giai", "768P")
            gia = self.ch.get("gia_video_moi_giay_usd", {"480P": .025, "768P": .04, "1080P": .08}.get(res, .04))
            return round(float(gia) * giay, 5)
        return round(float(self.anh_ch.get("gia_moi_mp_usd", self.ch.get("gia_anh_moi_mp_usd", .005))) * (1 + so_tham_chieu), 5)

    def tao_anh(self, prompt: str, refs: list[Path], dich: Path, job_file: Path) -> Path:
        if len(refs) > 4:
            raise LoiCauHinh("Model ảnh fal hiện tại hỗ trợ tối đa 4 ảnh tham chiếu. Hãy chọn model phù hợp hơn.")
        body = {"prompt": prompt, "image_size": {"width": 1280, "height": 720}, "num_images": 1,
                "enable_prompt_expansion": False, "enable_safety_checker": True,
                "output_format": "png", "sync_mode": False}
        if refs:
            body["image_urls"] = [anh_data_uri(p) for p in refs]
        model = (self.anh_ch.get("model_tham_chieu", self.ch.get("anh_sua_model", ANH_SUA_MODEL)) if refs
                 else self.anh_ch.get("model", self.ch.get("fal_anh_model", ANH_MODEL)))
        return self._tao(model, body, Path(dich), Path(job_file), "anh", self.uoc_tinh("anh", len(refs)))

    def tao_video(self, prompt: str, anh: Path | None, giay: int, dich: Path, job_file: Path) -> Path:
        if anh is None:
            raise LoiCauHinh("Model fal hiện tại cần ảnh đầu vào. Để tạo video trực tiếp từ prompt, chọn APIMart trong Cài đặt → Video.")
        if not .92 <= giay <= 15:
            raise LoiCauHinh("Clip xem trước cần dài từ 1 đến 15 giây.")
        res = self.ch.get("video_do_phan_giai", "768P")
        if res not in ("480P", "768P", "1080P"):
            raise LoiCauHinh("Độ phân giải video phải là 480P, 768P hoặc 1080P.")
        body = {"prompt": prompt, "image_url": anh_data_uri(anh), "duration": giay, "resolution": res,
                "prompt_expansion_mode": "disabled", "enable_safety_checker": True}
        return self._tao(self.ch.get("video_model", VIDEO_MODEL), body, Path(dich), Path(job_file),
                         "video", self.uoc_tinh("video", giay=giay))

    @staticmethod
    def _queue_url(url: str) -> str:
        u = urllib.parse.urlsplit(url)
        if u.scheme != "https" or u.hostname != "queue.fal.run" or u.username or u.password:
            raise RuntimeError("fal trả địa chỉ trạng thái không hợp lệ.")
        return url

    def _tao(self, model, body, dich, job_file, loai, gia):
        if not body.get("prompt", "").strip():
            raise LoiCauHinh("Nhập prompt trước khi tạo.")
        h = {"Authorization": "Key " + chuan_hoa_khoa_fal(lay_khoa("FAL_KEY"))}
        bien = BienNhan(self.da, job_file)
        d = bien.doc()
        if d.get("status") == "done" and dich.is_file():
            return dich
        if d and d.get("status") in ("submitting", "unknown") and not d.get("request_id"):
            raise LoiCauHinh("Lượt gửi trước chưa rõ kết quả; tool không tự gửi lại để tránh tính tiền hai lần. "
                            "Kiểm tra lịch sử fal.ai rồi dùng nút Bắt đầu lượt mới nếu cần.")
        if d.get("status") == "failed":
            raise LoiCauHinh("fal báo lượt này thất bại. Kiểm tra lịch sử rồi chọn Bắt đầu lượt mới để thử lại.")
        if not d or d.get("status") == "rejected":
            bien.dat_cho(gia)
            d = {"status": "submitting", "model": model, "loai": "fal_" + loai,
                 "gia": gia, "luc": time.time()}
            bien.luu(d)
            try:
                kq = http_json("https://queue.fal.run/" + model, method="POST", body=body, headers=h,
                               timeout=120, ten="fal.ai")
            except Exception as e:
                if isinstance(e, LoiHttp) and e.ma in (400, 401, 403, 404, 422, 429):
                    d["status"] = "rejected"
                    bien.luu(d); bien.bo_dat_cho()
                    if e.ma in (401, 403):
                        raise LoiCauHinh(_loi_xac_thuc_fal(e.ma)) from None
                    raise LoiCauHinh(f"fal từ chối yêu cầu (HTTP {e.ma}). Kiểm tra khóa, model và số dư.") from None
                d["status"] = "unknown"; bien.luu(d)
                raise RuntimeError("Mất phản hồi khi gửi fal. Lượt này được giữ lại; không tự gửi lần hai.") from None
            if not isinstance(kq, dict) or not kq.get("request_id"):
                d["status"] = "unknown"; bien.luu(d)
                raise RuntimeError("fal chưa trả mã yêu cầu. Kiểm tra lịch sử trước khi tạo lượt mới.")
            d.update({k: kq.get(k) for k in ("request_id", "status_url", "response_url")})
            d["status"] = "pending"; bien.luu(d)
        if not d.get("da_ghi_tien"):
            bien.ghi_tien(d)
        if not d.get("output_url"):
            het = time.monotonic() + max(1, float(self.ch.get("timeout_giay", 900)))
            while time.monotonic() < het:
                tt = http_json(self._queue_url(d["status_url"]), headers=h, timeout=60, ten="fal.ai")
                if tt.get("error") or tt.get("status") in ("FAILED", "CANCELLED"):
                    d["status"] = "failed"; bien.luu(d)
                    raise RuntimeError("fal báo yêu cầu không hoàn thành. Xem lịch sử fal trước khi tạo lại.")
                if tt.get("status") == "COMPLETED":
                    kq = http_json(self._queue_url(d["response_url"]), headers=h, timeout=60, ten="fal.ai")
                    if kq.get("error"):
                        d["status"] = "failed"; bien.luu(d)
                        raise RuntimeError("fal báo lỗi tạo nội dung. Kiểm tra prompt trên lịch sử fal.")
                    out = kq.get("video") if loai == "video" else (kq.get("images") or [{}])[0]
                    url = (out or {}).get("url")
                    if not url or urllib.parse.urlsplit(url).scheme != "https":
                        raise RuntimeError("fal chưa trả file kết quả hợp lệ; bấm lại để lấy kết quả cũ.")
                    d["output_url"] = url; bien.luu(d)
                    break
                time.sleep(max(.01, float(self.ch.get("poll_giay", 3))))
            else:
                raise TimeoutError("fal vẫn đang xử lý. Bấm lại để hỏi tiếp lượt đã gửi, không tạo lượt mới.")
        tai_ve(d["output_url"], dich)
        if loai == "anh":
            loai_anh(dich.read_bytes())
        d["status"] = "done"; bien.luu(d)
        return dich


class MockMedia:
    ten = "Chế độ thử"

    def __init__(self, ch, da=None):
        self.ch, self.da = ch, da

    def uoc_tinh(self, loai, so_tham_chieu=0, giay=5):
        return 0.0

    def tao_anh(self, prompt, refs, dich, job_file):
        # Hình kiểm tra giao diện, không phải ảnh AI và không dùng làm tham chiếu thật.
        w, h = 640, 360
        def chunk(kind, data):
            return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xffffffff)
        raw = b"".join(b"\0" + bytes((40 + y // 4, 70, 120)) * w for y in range(h))
        png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
        png += chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")
        ghi_an_toan(Path(dich), png)
        return Path(dich)

    def tao_video(self, prompt, anh, giay, dich, job_file):
        Path(dich).parent.mkdir(parents=True, exist_ok=True)
        dau_vao = (["-f", "lavfi", "-i", "testsrc2=size=1280x720:rate=24"] if anh is None
                   else ["-loop", "1", "-i", str(anh)])
        chay_ffmpeg(["-y", *dau_vao, "-t", str(giay), "-vf", "scale=1280:720,fps=24",
                     "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-an", str(dich)])
        return Path(dich)


def lay_media(ch: dict, da=None):
    ten = ch.get("hinh_video", {}).get("nha_cung_cap", "9router")
    if ten == "mock":
        return MockMedia(ch, da)
    from .media import Media
    return Media(ch, da)
