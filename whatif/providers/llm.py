"""Ổ cắm AI phân tích (LLM). Giao diện chung: hoi(prompt: str) -> str.

- NineRouter: proxy 9Router chạy trên máy (chuẩn OpenAI /v1/chat/completions), giống tool dub-voice.
- Mock: chia cảnh máy móc theo câu, không gọi AI, để thử tool miễn phí.
"""
from __future__ import annotations

import json
import math
import re
import urllib.parse

from ..config import LoiCauHinh, lay_khoa
from ..project import DuAn
from ..util import LoiHttp, http_bytes, http_json


def _doc_json_9router(raw: str) -> dict:
    """Một số nhà cung cấp trong 9Router gắn thêm 'data: [DONE]' sau JSON (giống dub-voice xử lý)."""
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        kq, _ = json.JSONDecoder().raw_decode(raw.lstrip())
        return kq


def _chu_trong_message(noi_dung: object) -> str:
    if isinstance(noi_dung, str):
        return noi_dung
    if isinstance(noi_dung, list):
        return "".join(str(p.get("text", "")) if isinstance(p, dict) else str(p) for p in noi_dung)
    return ""


class NineRouter:
    ten = "9router"

    def __init__(self, ch: dict, da: DuAn | None = None):
        c = ch.get("phan_tich", {}).get("9router", {})
        self.base_url = str(c.get("base_url") or "http://localhost:20128/v1").rstrip("/")
        self.model = str(c.get("model") or "").strip()
        self.timeout = float(c.get("timeout_giay", 600))
        self.temperature = c.get("temperature", 0.2)
        self.ep_json = bool(c.get("ep_tra_json", True))
        self.api_key = lay_khoa("NINE_ROUTER_API_KEY", bat_buoc=False)
        self.da = da
        self.gia = float(ch.get("gia_uoc_tinh_usd", {}).get("phan_tich_moi_lan", 0) or 0)
        if not self.model:
            raise LoiCauHinh("Chưa chọn model 9Router: điền [phan_tich.9router] model trong config.toml "
                             "(dùng đúng tên model như trong dub-voice).")

    def _headers(self) -> dict:
        return {"Authorization": f"Bearer {self.api_key}"} if self.api_key else {}

    def kiem_tra(self) -> str:
        """Kiểm tra 9Router đang chạy (GET /api/health ở gốc, giống dub-voice)."""
        u = urllib.parse.urlsplit(self.base_url)
        goc = f"{u.scheme}://{u.netloc}"
        try:
            kq = http_json(goc + "/api/health", timeout=5, ten="9Router")
        except ConnectionError as e:
            raise LoiCauHinh(f"Không kết nối được 9Router tại {goc}. Mở 9Router (hoặc bấm Start trong dub-voice) "
                             f"rồi thử lại. Chi tiết: {e}") from e
        if not (isinstance(kq, dict) and kq.get("ok") is True):
            raise LoiCauHinh(f"9Router trả lời lạ ở /api/health: {str(kq)[:200]}")
        return f"9Router đang chạy tại {goc}, model: {self.model}"

    def hoi(self, prompt: str) -> str:
        if self.da and self.gia:
            self.da.kiem_ngan_sach(self.gia)
        body: dict = {"model": self.model, "messages": [{"role": "user", "content": prompt}], "stream": False}
        if self.temperature is not None and not re.fullmatch(r"openai/gpt-6\.1-sol(\(.*\))?", self.model):
            body["temperature"] = self.temperature
        if self.ep_json:
            body["response_format"] = {"type": "json_object"}
        try:
            raw = http_bytes(f"{self.base_url}/chat/completions", body=body, headers=self._headers(),
                             timeout=self.timeout, ten="9Router")
        except ConnectionError as e:
            raise LoiCauHinh(f"Không kết nối được 9Router ({self.base_url}). Kiểm tra 9Router đang chạy.") from e
        except LoiHttp as e:
            if "no credentials for provider" in e.chi_tiet.casefold():
                raise LoiCauHinh(f"9Router chưa có kết nối nào đang bật cho model {self.model}. "
                                 "Mở trang 9Router, bật hoặc đăng nhập lại kết nối đó.") from e
            raise
        kq = _doc_json_9router(raw.decode("utf-8"))
        lua_chon = kq.get("choices") if isinstance(kq, dict) else None
        if lua_chon and (lua_chon[0] or {}).get("finish_reason") == "length":
            raise LoiCauHinh("Model đã chạm giới hạn đầu ra nên kết quả bị cắt. Chọn model hỗ trợ đầu ra dài hơn "
                             "hoặc tăng giới hạn đầu ra tại nhà cung cấp; không lưu kế hoạch thiếu cảnh.")
        msg = (lua_chon[0] or {}).get("message", {}) if lua_chon else {}
        if isinstance(msg, dict) and (msg.get("refusal") or any(
                isinstance(p, dict) and p.get("type") == "refusal"
                for p in (msg.get("content") if isinstance(msg.get("content"), list) else []))):
            raise LoiCauHinh("Model từ chối yêu cầu phân tích. Chưa có kế hoạch mới; không tự gửi lại cùng yêu cầu. "
                             "Chọn model khác trong Cài đặt → Phân tích nếu lỗi tiếp tục.")
        chu = _chu_trong_message(msg.get("content") if isinstance(msg, dict) else "")
        if not chu.strip():
            raise RuntimeError("9Router trả về câu trả lời rỗng.")
        if self.da and self.gia:
            self.da.ghi_chi_phi("phan_tich", self.gia, self.model)
        return chu


class MockLLM:
    """Không gọi AI. Nhận biết loại yêu cầu qua dòng NHIEM_VU trong prompt."""
    ten = "mock"

    def __init__(self, ch: dict, da: DuAn | None = None):
        self.min_tu = int(ch.get("phan_tich", {}).get("so_tu_moi_canh", [8, 22])[0])

    def kiem_tra(self) -> str:
        return "mock: không cần kết nối"

    def hoi(self, prompt: str) -> str:
        if "NHIEM_VU: PHAN_TICH_TOAN_TRUYEN" in prompt:
            du_lieu = json.loads(prompt.split("=== DU LIEU KICH BAN JSON ===", 1)[1])
            canh = []
            if "nguon_loi" in du_lieu:
                gom = []
                def them():
                    if not gom:
                        return
                    c = self._canh_mock(" ".join(x["van_ban"] for x in gom))
                    c.pop("loi_doc")
                    c.update(loi_tu=gom[0]["ma"], loi_den=gom[-1]["ma"])
                    canh.append(c)
                    gom.clear()
                for x in du_lieu["nguon_loi"]:
                    if gom and gom[-1]["doan"] != x["doan"]:
                        them()
                    gom.append(x)
                    if sum(len(g["van_ban"].split()) for g in gom) >= self.min_tu:
                        them()
                them()
            else:
                for d in du_lieu["doan"]:
                    # Mock chỉ tách câu để kiểm luồng, không giả làm phân tích ngữ nghĩa.
                    rieng = json.loads(self.hoi("=== ĐOẠN CẦN CHIA CẢNH ===\n" + d["van_ban"]))
                    canh.extend({"doan": d["so"], **c} for c in rieng["canh"])
            return json.dumps({"nhan_vat": [{"id": "nhan_vat_chinh", "ten": "Bạn",
                                              "mo_ta_hinh": "Thiếu niên Việt Nam gầy, áo học sinh trắng"}],
                               "dao_cu": [], "canh": canh}, ensure_ascii=False)
        if "NHIEM_VU: KINH_THANH" in prompt:
            return json.dumps({"nhan_vat": [{"id": "nhan_vat_chinh", "ten": "Bạn",
                                             "mo_ta_hinh": "thin Vietnamese boy, white school shirt"}],
                               "dao_cu": []}, ensure_ascii=False)
        doan = prompt.split("=== ĐOẠN CẦN CHIA CẢNH ===", 1)[-1].strip()
        cau = [c for c in re.split(r"(?<=[.!?…\"”])\s+|\n", doan) if c.strip()]
        canh, gom = [], []
        for c in cau:
            gom.append(c.strip())
            if len(" ".join(gom).split()) >= self.min_tu:
                canh.append(" ".join(gom))
                gom = []
        if gom:
            canh.append(" ".join(gom))
        return json.dumps({"canh": [self._canh_mock(c) for c in canh]}, ensure_ascii=False)

    @staticmethod
    def _canh_mock(c: str) -> dict:
        return {
            "loi_doc": c, "nhan_vat": ["nhan_vat_chinh"], "dao_cu": [], "hang": "nen",
            "keyframe_prompt": "mock frame", "motion_prompt": "slow push in",
            "dien_xuat": "Chuyển động minh họa để kiểm thử luồng, chưa phân tích diễn xuất thật.",
            "giong_doc": "Đọc rõ ràng, ngắt theo dấu câu của lời đọc.",
            "thoi_luong_goi_y": min(15, max(5, math.ceil(len(c.split()) / 3) + 1)),
            "chu_tren_man_hinh": None, "sfx": [], "cam_xuc": "binh_thuong"}
