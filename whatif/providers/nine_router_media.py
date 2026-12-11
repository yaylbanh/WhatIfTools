"""Ảnh qua API images của 9Router; video dùng adapter fal đã chọn riêng."""
from __future__ import annotations

import base64
import math
import time
import urllib.parse
from pathlib import Path

from ..config import LoiCauHinh, lay_khoa
from ..util import LoiHttp, ghi_an_toan, http_json, tai_ve
from .fal_media import BienNhan, FalMedia, anh_data_uri, loai_anh


class NineRouterMedia(FalMedia):
    ten = "Ảnh: 9Router · Video: fal.ai"

    def __init__(self, ch, da=None):
        super().__init__(ch, da)
        self.r = self.ch.get("9router", {})
        self.base = str(self.r.get("base_url") or ch.get("phan_tich", {}).get("9router", {}).get(
            "base_url", "http://localhost:20128/v1")).rstrip("/")
        if not self.base.endswith("/v1"):
            self.base += "/v1"
        u = urllib.parse.urlsplit(self.base)
        if u.scheme not in ("http", "https") or not u.hostname or u.username or u.password or u.query or u.fragment:
            raise LoiCauHinh("Địa chỉ 9Router không hợp lệ. Ví dụ: http://localhost:20128/v1")

    def _headers(self):
        key = lay_khoa("NINE_ROUTER_API_KEY", bat_buoc=False)
        return {"Authorization": "Bearer " + key} if key else {}

    def danh_sach_model(self) -> list[str]:
        try:
            obj = http_json(self.base + "/models/image", headers=self._headers(), timeout=30, ten="9Router ảnh")
        except LoiHttp as e:
            raise LoiCauHinh(f"Không lấy được model ảnh (HTTP {e.ma}). Kiểm tra địa chỉ, khóa và bản 9Router.") from None
        return sorted({x["id"] for x in obj.get("data", []) if isinstance(x, dict) and x.get("id")})

    def thong_tin_model(self, model: str) -> dict:
        return http_json(self.base + "/models/info?" + urllib.parse.urlencode({"id": model}),
                         headers=self._headers(), timeout=30, ten="9Router ảnh")

    def uoc_tinh(self, loai, so_tham_chieu=0, giay=5):
        if loai == "video":
            return super().uoc_tinh(loai, so_tham_chieu, giay)
        try:
            gia = float(self.r.get("gia_moi_anh_usd", 0))
        except (ValueError, TypeError):
            raise LoiCauHinh("Giá ước tính ảnh phải là số hữu hạn, không âm.") from None
        if not math.isfinite(gia) or gia < 0:
            raise LoiCauHinh("Giá ước tính ảnh phải là số hữu hạn, không âm.")
        return gia

    def tao_anh(self, prompt, refs, dich, job_file):
        dich = Path(dich)
        model = str(self.r.get("model", "")).strip()
        if not model:
            raise LoiCauHinh("Chọn model trong Cài đặt → Vẽ ảnh → 9Router trước.")
        if not prompt.strip():
            raise LoiCauHinh("Nhập prompt ảnh trước.")
        bien = BienNhan(self.da, Path(job_file))
        d = bien.doc()
        if d.get("status") == "done" and dich.is_file():
            return dich
        if d.get("status") in ("submitting", "unknown"):
            raise LoiCauHinh("Lượt gửi 9Router trước chưa rõ kết quả. Kiểm tra lịch sử 9Router rồi dùng "
                            "Bắt đầu lượt mới nếu cần; tool không tự gửi lại để tránh tính tiền hai lần.")
        if not d or d.get("status") == "rejected":
            body = {"model": model, "prompt": prompt, "n": 1, "response_format": "b64_json"}
            size = self.r.get("size", "auto")
            if size and size != "auto":
                body["size"] = size
            if refs:
                try:
                    info = self.thong_tin_model(model)
                except Exception:
                    raise LoiCauHinh("Không xác nhận được model có nhận ảnh tham chiếu. Kiểm tra model ảnh trong 9Router.") from None
                caps = info.get("capabilities", [])
                if "edit" not in caps or (len(refs) > 1 and "multiImage" not in caps):
                    raise LoiCauHinh("Model này chưa công bố hỗ trợ số ảnh tham chiếu cần dùng. "
                                    "Chọn model có khả năng edit / multiImage trong 9Router.")
                # Một số adapter công bố edit nhưng bỏ qua refs ở route generations.
                # Chỉ dùng đường truyền đã xác minh, không lặng lẽ làm mất nhân vật.
                owners = {str(info.get("owned_by", "")).lower(), model.split("/", 1)[0].lower()}
                multi = owners & {"cx", "codex", "nanobanana", "nb", "antigravity", "ag"}
                single = owners & {"gemini", "fal-ai", "fal", "black-forest-labs", "bfl", "runwayml", "runway"}
                if not multi and (not single or len(refs) > 1):
                    raise LoiCauHinh("Adapter 9Router của model này chưa hỗ trợ gửi đủ ảnh tham chiếu trong tool. "
                                    "Chọn model Codex (cx/...) hoặc adapter có hỗ trợ ảnh tham chiếu đã xác minh.")
                if owners & {"antigravity", "ag"} and len(refs) > 10:
                    raise LoiCauHinh("Model Antigravity nhận tối đa 10 ảnh tham chiếu.")
                data = [anh_data_uri(p) for p in refs]
                if multi:
                    body["images"] = data  # Không gửi thêm image: Codex sẽ nhận trùng ảnh đầu.
                else:
                    body["image"] = data[0]
            gia = self.uoc_tinh("anh", len(refs))
            bien.dat_cho(gia)
            d = {"status": "submitting", "model": model, "loai": "9router_anh", "gia": gia, "luc": time.time()}
            bien.luu(d)
            try:
                obj = http_json(self.base + "/images/generations", method="POST", body=body,
                                headers=self._headers(), timeout=float(self.r.get("timeout_giay", 600)), ten="9Router ảnh")
            except Exception as e:
                if isinstance(e, LoiHttp) and e.ma in (400, 401, 403, 404, 422, 429):
                    d["status"] = "rejected"; bien.luu(d); bien.bo_dat_cho()
                    raise LoiCauHinh(f"9Router từ chối yêu cầu ảnh (HTTP {e.ma}). Kiểm tra model, kích thước và tài khoản ở 9Router.") from None
                d["status"] = "unknown"; bien.luu(d)
                raise RuntimeError("Không nhận được kết quả 9Router. Kiểm tra lịch sử trước khi bắt đầu lượt mới.") from None
            items = obj.get("data", []) if isinstance(obj, dict) else []
            out = items[0] if items and isinstance(items[0], dict) else {}
            if not (out.get("b64_json") or out.get("url")):
                d["status"] = "unknown"; bien.luu(d)
                raise RuntimeError("9Router chưa trả ảnh theo định dạng được hỗ trợ. Kiểm tra kết quả trên 9Router.")
            d.update(status="received", result={k: out[k] for k in ("b64_json", "url") if out.get(k)})
            bien.luu(d)
        if not d.get("da_ghi_tien"):
            bien.ghi_tien(d)
        out = d.get("result")
        if not out:
            raise LoiCauHinh("File kết quả cũ không còn trên máy. Kiểm tra lịch sử 9Router hoặc Bắt đầu lượt mới.")
        if out.get("b64_json"):
            try:
                raw = base64.b64decode(out["b64_json"], validate=True)
            except (ValueError, TypeError):
                raise RuntimeError("Ảnh 9Router trả về không đọc được; lượt cũ vẫn được giữ lại.") from None
            loai_anh(raw)
            ghi_an_toan(dich, raw)
        else:
            url = out["url"]
            if urllib.parse.urlsplit(url).scheme not in ("https", "http"):
                raise RuntimeError("9Router trả địa chỉ ảnh không hợp lệ.")
            tai_ve(url, dich)  # Không gửi khóa 9Router tới máy chủ lưu ảnh.
            loai_anh(dich.read_bytes())
        d["status"] = "done"
        # Giữ kết quả để phục hồi file bị mất mà không gửi yêu cầu tính phí lần hai.
        bien.luu(d)
        return dich
