"""Video APIMart từ prompt hoặc ảnh: giá theo tài khoản, task có thể tiếp tục.

Tài liệu: docs.apimart.ai/en/api-reference/videos/minimax-h3/max.md.
Không đọc .env ở adapter; khóa chỉ lấy từ biến môi trường APIMART_API_KEY.
"""
from __future__ import annotations

import hashlib
import ipaddress
import json
import math
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

from ..config import LoiCauHinh, lay_khoa
from ..util import LoiHttp, ghi_an_toan
from .fal_media import BienNhan, loai_anh

API = "https://api.apimart.ai"
VIDEO_MODEL = "MiniMax-H3-Max"
_KHOA = threading.RLock()


def chuan_hoa_khoa_apimart(value: str) -> str:
    key = value.strip()
    for _ in range(4):
        if len(key) >= 2 and key[0] == key[-1] and key[0] in ('"', "'"):
            key = key[1:-1].strip()
        elif key.upper().startswith("APIMART_API_KEY="):
            key = key.split("=", 1)[1].strip()
        elif key.lower().startswith("bearer "):
            key = key[7:].strip()
        else:
            break
    if not key or key.lower() == "bearer":
        raise LoiCauHinh("Chưa nhập khóa APIMart trong Cài đặt → Video → APIMart.")
    if any(ord(c) < 33 or ord(c) > 126 for c in key):
        raise LoiCauHinh("Khóa APIMart có khoảng trắng hoặc ký tự lạ. Dán lại đầy đủ khóa.")
    return key


def chuan_hoa_giay(giay: float) -> int:
    try:
        value = float(giay)
        if not math.isfinite(value) or not 0 < value <= 15:
            raise ValueError
        return max(5, math.ceil(value))
    except (TypeError, ValueError, OverflowError):
        raise LoiCauHinh("MiniMax trên APIMart tạo clip 5–15 giây; cảnh dài hơn cần tách nhỏ.") from None


def _so_tien(value) -> float:
    if isinstance(value, bool):
        raise ValueError
    value = float(value)
    if not math.isfinite(value) or value < 0:
        raise ValueError
    return value


def _model_res(model, resolution):
    if str(model).lower() != VIDEO_MODEL.lower():
        raise LoiCauHinh("APIMart hiện hỗ trợ profile video MiniMax-H3-Max. Chọn lại model trong Cài đặt.")
    resolution = str(resolution).upper()
    if resolution not in ("480P", "768P", "1080P"):
        raise LoiCauHinh("Video APIMart cần độ phân giải 480P, 768P hoặc 1080P.")
    return VIDEO_MODEL, resolution


def _url_cong_khai(url) -> str:
    if not isinstance(url, str):
        raise ValueError
    u = urllib.parse.urlsplit(url)
    if (u.scheme != "https" or not u.hostname or u.username or u.password
            or u.port not in (None, 443) or any(ord(c) < 33 for c in url)):
        raise ValueError
    if u.hostname.lower() == "localhost" or u.hostname.lower().endswith((".localhost", ".local")):
        raise ValueError
    try:
        address = ipaddress.ip_address(u.hostname)
    except ValueError:
        address = None
    if address is not None and not address.is_global:
        raise ValueError
    return url


class _KhongChuyenHuong(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        # Không chuyển Authorization đến một máy chủ khác.
        return None


def _api_json(path: str, key: str, *, body=None, raw=None, content_type=None, timeout=30):
    """Chỉ gọi host APIMart cố định, không theo redirect có mang khóa."""
    if not path.startswith("/v1/") or "://" in path or "\r" in path or "\n" in path:
        raise LoiCauHinh("Địa chỉ API APIMart không hợp lệ.")
    headers = {"Authorization": "Bearer " + key, "Accept": "application/json"}
    if body is not None:
        raw = json.dumps(body, ensure_ascii=False).encode("utf-8")
        content_type = "application/json"
    if content_type:
        headers["Content-Type"] = content_type
    req = urllib.request.Request(API + path, data=raw, headers=headers,
                                 method="POST" if raw is not None else "GET")
    try:
        with urllib.request.build_opener(_KhongChuyenHuong()).open(req, timeout=timeout) as reply:
            result = json.loads(reply.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        # Không dùng response body: máy chủ/proxy có thể phản chiếu khóa.
        raise LoiHttp(e.code, "Yêu cầu APIMart không thành công.", "APIMart") from None
    except Exception:
        raise RuntimeError("Không nhận được phản hồi hợp lệ từ APIMart.") from None
    if isinstance(result, dict) and (result.get("error") or result.get("code", 200) != 200):
        error = result.get("error") or {}
        code = error.get("code", result.get("code", 500)) if isinstance(error, dict) else 500
        try:
            code = int(code)
        except (ValueError, TypeError):
            code = 500
        raise LoiHttp(code, "APIMart từ chối yêu cầu.", "APIMart")
    return result


def _loi_http(code: int) -> str:
    if code == 401:
        return "APIMart không chấp nhận khóa (HTTP 401). Dán khóa từ apimart.ai vào Cài đặt → Video → APIMart."
    if code == 402:
        return "APIMart báo thiếu số dư hoặc hạn mức khóa (HTTP 402). Kiểm tra tài khoản APIMart."
    if code == 403:
        return "APIMart từ chối quyền truy cập (HTTP 403). Kiểm tra quyền khóa hoặc trạng thái tài khoản."
    if code == 429:
        return "APIMart đang giới hạn lượt gọi hoặc hạn mức tải ảnh (HTTP 429). Thử lại sau hoặc kiểm tra hạn mức."
    return f"APIMart từ chối yêu cầu (HTTP {code}). Kiểm tra model, ảnh đầu vào và cấu hình."


def lay_gia_apimart(key: str, model: str = VIDEO_MODEL, resolution: str = "480P", giay: float = 5) -> float:
    """Một GET xác thực và lấy tổng giá USD; không tạo media, không upload."""
    key = chuan_hoa_khoa_apimart(key)
    model, resolution = _model_res(model, resolution)
    giay = chuan_hoa_giay(giay)
    query = urllib.parse.urlencode({"model": model, "resolution": resolution, "duration": giay})
    try:
        d = _api_json("/v1/pricing/model?" + query, key)
    except LoiHttp as e:
        raise LoiCauHinh(_loi_http(e.ma)) from None
    except Exception:
        raise LoiCauHinh("Chưa lấy được giá APIMart do kết nối hoặc phản hồi lỗi. Chưa tạo video.") from None
    try:
        if not isinstance(d, dict) or d.get("currency") != "USD" or d.get("unit") != "per_second":
            raise ValueError
        if d.get("estimated", False) is not False:
            raise ValueError
        for field in ("model", "canonical_model"):
            if field in d and str(d[field]).lower() != model.lower():
                raise ValueError
        if "quantity" in d and d["quantity"] != giay:
            raise ValueError
        spec = d.get("spec", {})
        if not isinstance(spec, dict):
            raise ValueError
        if "resolution" in spec and str(spec["resolution"]).upper() != resolution:
            raise ValueError
        if "duration" in spec and spec["duration"] != giay:
            raise ValueError
        unit = _so_tien(d["unit_price_usd"])
        total = _so_tien(d["total_usd"])
        # total_usd là tổng báo giá cho spec đã kiểm ở trên. MiniMax thực tế có
        # thể trả unit_price_usd bằng tổng này, dù unit vẫn là per_second.
        # Không nhân lại hoặc suy ra tổng từ đơn giá của phản hồi.
        if unit <= 0 or total <= 0:
            raise ValueError
        return total
    except (TypeError, ValueError, KeyError, OverflowError):
        raise LoiCauHinh("APIMart chưa trả giá USD hợp lệ cho clip này. Chưa gửi yêu cầu trả phí.") from None


def _upload(anh: Path, key: str) -> dict:
    raw = anh.read_bytes()
    mime = loai_anh(raw)
    boundary = "----whatif" + uuid.uuid4().hex
    suffix = {"image/png": ".png", "image/jpeg": ".jpg", "image/webp": ".webp"}[mime]
    # Tên trung tính, tránh gửi đường dẫn/tên file cá nhân hoặc chèn multipart header.
    body = (f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="frame{suffix}"\r\n'
            f'Content-Type: {mime}\r\n\r\n').encode() + raw + f"\r\n--{boundary}--\r\n".encode()
    return _api_json("/v1/uploads/images?retention_days=3", key, raw=body,
                     content_type="multipart/form-data; boundary=" + boundary, timeout=120)


class _RedirectTai(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        _url_cong_khai(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _tai_video(url: str, dich: Path) -> None:
    _url_cong_khai(url)
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "WhatIfTools"})
        with urllib.request.build_opener(_RedirectTai()).open(req, timeout=300) as reply:
            raw = reply.read()
        if len(raw) < 12 or raw[4:8] != b"ftyp":
            raise ValueError
        ghi_an_toan(dich, raw)
    except Exception:
        raise RuntimeError("Chưa tải được MP4 từ APIMart. Bấm lại để tải kết quả cũ, không tạo clip mới.") from None


class ApiMartMedia:
    ten = "APIMart"

    def __init__(self, ch: dict, da=None):
        self.hv = ch.get("hinh_video", {})
        self.ch = self.hv.get("apimart", {})
        self.da = da

    def _profile(self):
        return _model_res(self.ch.get("model", VIDEO_MODEL), self.ch.get("resolution", "480P"))

    def uoc_tinh(self, loai: str, so_tham_chieu: int = 0, giay: float = 5) -> float:
        if loai != "video":
            raise LoiCauHinh("Adapter APIMart này chỉ tạo video.")
        try:
            return round(_so_tien(self.ch.get("gia_moi_giay_usd", 0)) * chuan_hoa_giay(giay), 8)
        except (TypeError, ValueError, OverflowError):
            raise LoiCauHinh("Giá APIMart trong cài đặt không hợp lệ.") from None

    def lay_gia(self, giay: float = 5) -> float:
        model, resolution = self._profile()
        return lay_gia_apimart(lay_khoa("APIMART_API_KEY"), model, resolution, giay)

    def tao_video(self, prompt: str, anh: Path | None, giay: float, dich: Path, job_file: Path) -> Path:
        # Cửa sổ app vốn chạy từng cảnh; khóa này còn ngăn hai click/caller gửi trùng biên nhận.
        with _KHOA:
            return self._tao_video(prompt, Path(anh) if anh is not None else None, giay, Path(dich), Path(job_file))

    def _ghi_upload(self, bien: BienNhan, d: dict):
        if d.get("upload_cost_usd", 0) and not d.get("upload_cost_recorded"):
            if self.da:
                tag = f"apimart-upload:{bien.id}:{d['upload_attempt']}"
                old = self.da.chi_phi_file.read_text(encoding="utf-8") if self.da.chi_phi_file.exists() else ""
                if tag not in old:
                    self.da.ghi_chi_phi("apimart_upload", d["upload_cost_usd"], tag)
            d["upload_cost_recorded"] = True
            bien.luu(d)

    def _tao_video(self, prompt, anh, giay, dich, job_file):
        bien = BienNhan(self.da, job_file)
        d = bien.doc()
        if d and d.get("loai") != "apimart_video":
            raise LoiCauHinh("Biên nhận thuộc nhà cung cấp khác. Tạo lượt APIMart riêng.")
        dau_vao = "prompt" if anh is None else "anh"
        if d and d.get("dau_vao", "anh") != dau_vao:
            raise LoiCauHinh("Lượt video này dùng kiểu đầu vào khác. Giữ lượt cũ và tạo lượt riêng cho prompt hoặc ảnh.")
        if d.get("status") == "done" and dich.is_file():
            return dich
        if d.get("status") in ("uploading", "upload_unknown", "submitting", "unknown"):
            raise LoiCauHinh("Lượt APIMart trước chưa rõ kết quả. Kiểm tra lịch sử APIMart trước khi bắt đầu lượt mới; tool không tự gửi lại.")
        if d.get("status") in ("failed", "cancelled"):
            raise LoiCauHinh("Lượt APIMart này đã thất bại hoặc bị hủy. Xem lịch sử rồi bắt đầu lượt mới nếu cần.")
        self._ghi_upload(bien, d)
        if d.get("output_url"):
            _tai_video(d["output_url"], dich)
            d["status"] = "done"; bien.luu(d)
            return dich
        key = chuan_hoa_khoa_apimart(lay_khoa("APIMART_API_KEY"))
        if not d.get("task_id"):
            model, resolution = self._profile()
            duration = chuan_hoa_giay(giay)
            if not prompt.strip() or len(prompt) > 7000:
                raise LoiCauHinh("Prompt video phải có nội dung và không quá 7000 ký tự.")
            image_mark = {"text_to_video": True, "aspect_ratio": "16:9"}
            if anh is not None:
                if not anh.is_file() or anh.stat().st_size > 30 * 1024 * 1024:
                    raise LoiCauHinh("Cần ảnh PNG/JPEG/WebP có sẵn, tối đa 30 MB.")
                image_bytes = anh.read_bytes()
                loai_anh(image_bytes)
                image_mark = hashlib.sha256(image_bytes).hexdigest()
            fingerprint = hashlib.sha256(json.dumps([model, resolution, duration, prompt,
                image_mark], ensure_ascii=False).encode()).hexdigest()
            if d and d.get("fingerprint") != fingerprint:
                raise LoiCauHinh("Đầu vào đã đổi. Tạo lượt mới để giữ đúng ảnh và prompt.")
            price = lay_gia_apimart(key, model, resolution, duration)
            try:
                approved = _so_tien(self.ch.get("gia_da_xac_nhan_usd", 0))
                if approved <= 0 or price > approved + 1e-8:
                    raise ValueError
            except (TypeError, ValueError, OverflowError):
                raise LoiCauHinh("Giá APIMart chưa được xác nhận hoặc đã tăng. Bấm Tạo video để xem và xác nhận giá mới.") from None
            bien.dat_cho(price)
            d.update({"loai": "apimart_video", "model": model, "resolution": resolution,
                      "giay": duration, "gia": price, "fingerprint": fingerprint, "dau_vao": dau_vao})
            if anh is not None and (not d.get("upload_url") or d.get("upload_expires_at", 0) <= time.time() + 60):
                d.update(status="uploading", upload_attempt=uuid.uuid4().hex,
                         upload_cost_usd=0, upload_cost_recorded=False)
                bien.luu(d)
                try:
                    uploaded = _upload(anh, key)
                except LoiHttp as e:
                    if e.ma in (400, 401, 402, 403, 404, 413, 422, 429):
                        d["status"] = "rejected"; bien.luu(d); bien.bo_dat_cho()
                        raise LoiCauHinh(_loi_http(e.ma)) from None
                    d["status"] = "upload_unknown"; bien.luu(d)
                    raise RuntimeError("Chưa rõ kết quả tải ảnh lên APIMart. Kiểm tra lịch sử trước khi bắt đầu lượt mới.") from None
                except Exception:
                    d["status"] = "upload_unknown"; bien.luu(d)
                    raise RuntimeError("Mất phản hồi khi tải ảnh lên APIMart. Tool không tự upload lại.") from None
                try:
                    url = _url_cong_khai(uploaded["url"])
                    expires = float(uploaded["expires_at"])
                    if not math.isfinite(expires) or expires <= time.time() + 60:
                        raise ValueError
                    overage = uploaded.get("overage") or {}
                    upload_cost = _so_tien(overage["cost_usd"] if overage else 0)
                except (TypeError, ValueError, KeyError, AttributeError, OverflowError):
                    d["status"] = "upload_unknown"; bien.luu(d)
                    raise RuntimeError("APIMart trả thông tin tải ảnh không hợp lệ. Kiểm tra lịch sử trước khi thử lượt mới.") from None
                d.update(status="uploaded", upload_url=url, upload_expires_at=expires, upload_cost_usd=upload_cost)
                bien.luu(d)
                self._ghi_upload(bien, d)
                try:
                    bien.dat_cho(price)  # tính cả phí upload vừa phát sinh, nếu có
                except Exception:
                    bien.bo_dat_cho()
                    raise
            d["status"] = "submitting"; bien.luu(d)
            body = {"model": model, "prompt": prompt, "duration": duration, "resolution": resolution}
            if anh is None:
                body["aspect_ratio"] = "16:9"
            else:
                body["first_frame_image"] = d["upload_url"]
            try:
                response = _api_json("/v1/videos/generations", key, body=body, timeout=120)
            except LoiHttp as e:
                if e.ma in (400, 401, 402, 403, 404, 413, 422, 429):
                    d["status"] = "rejected"; bien.luu(d); bien.bo_dat_cho()
                    raise LoiCauHinh(_loi_http(e.ma)) from None
                d["status"] = "unknown"; bien.luu(d)
                raise RuntimeError("Chưa rõ APIMart đã nhận yêu cầu tạo video hay chưa. Tool không tự gửi lại.") from None
            except Exception:
                d["status"] = "unknown"; bien.luu(d)
                raise RuntimeError("Mất phản hồi khi gửi video APIMart. Tool giữ lượt này và không gửi lại.") from None
            try:
                task_id = response["data"][0]["task_id"]
                if not isinstance(task_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,200}", task_id):
                    raise ValueError
            except (TypeError, ValueError, KeyError, IndexError):
                d["status"] = "unknown"; bien.luu(d)
                raise RuntimeError("APIMart chưa trả mã task hợp lệ. Kiểm tra lịch sử trước khi bắt đầu lượt mới.") from None
            d.update(status="pending", task_id=task_id); bien.luu(d)
        task_id = d.get("task_id", "")
        if not isinstance(task_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,200}", task_id):
            raise LoiCauHinh("Mã task APIMart lưu trong biên nhận không hợp lệ.")
        deadline = time.monotonic() + max(1, float(self.hv.get("timeout_giay", 900)))
        while time.monotonic() < deadline:
            try:
                response = _api_json("/v1/tasks/" + task_id + "?language=en", key, timeout=60)
            except LoiHttp as e:
                raise LoiCauHinh(_loi_http(e.ma) + " Bấm lại để hỏi tiếp task cũ.") from None
            except Exception:
                raise RuntimeError("Chưa hỏi được tiến độ APIMart. Bấm lại để tiếp tục task cũ, không tạo lượt mới.") from None
            task = response.get("data") if isinstance(response, dict) else None
            if not isinstance(task, dict):
                raise RuntimeError("APIMart trả trạng thái chưa hợp lệ. Bấm lại để hỏi tiếp task cũ.")
            status = task.get("status")
            if status in ("failed", "cancelled"):
                d["status"] = status; bien.luu(d); bien.bo_dat_cho()
                raise RuntimeError("APIMart báo task thất bại hoặc bị hủy. Kiểm tra lịch sử APIMart trước khi tạo lại.")
            if status == "completed":
                # Giữ chi phí ước tính đã được báo trước, không tin đơn vị ngoài schema.
                if not d.get("da_ghi_tien"):
                    bien.ghi_tien(d)
                try:
                    url = task["result"]["videos"][0]["url"]
                    if isinstance(url, list):
                        url = url[0]
                    url = _url_cong_khai(url)
                except (KeyError, TypeError, ValueError, IndexError):
                    raise RuntimeError("APIMart đã xong nhưng chưa trả URL video hợp lệ. Bấm lại để lấy task cũ.") from None
                d.update(output_url=url, status="completed"); bien.luu(d)
                _tai_video(url, dich)
                d["status"] = "done"; bien.luu(d)
                return dich
            if status not in ("pending", "processing", "submitted"):
                raise RuntimeError("APIMart trả trạng thái chưa được hỗ trợ. Giữ task cũ để kiểm tra, không gửi lại.")
            time.sleep(max(5, float(self.hv.get("poll_giay", 5))))
        raise TimeoutError("APIMart vẫn đang xử lý. Bấm lại để hỏi tiếp task cũ, không tạo lượt mới.")
