"""Bảng đăng ký ổ cắm AI. Thêm AI mới: viết lớp trong llm.py/tts.py rồi thêm vào bảng dưới (skill them-nha-cung-cap-ai)."""
from __future__ import annotations

from ..config import LoiCauHinh
from ..project import DuAn
from .llm import MockLLM, NineRouter
from .tts import Ai33, ElevenLabs, MockTTS, Vbee

LLM = {"9router": NineRouter, "mock": MockLLM}
TTS = {"ai33": Ai33, "elevenlabs": ElevenLabs, "vbee": Vbee, "mock": MockTTS}


def _lay(bang: dict, buoc: str, ch: dict, da: DuAn | None):
    ten = str(ch.get(buoc, {}).get("nha_cung_cap", "")).strip()
    if ten not in bang:
        raise LoiCauHinh(f"[{buoc}] nha_cung_cap = '{ten}' không hợp lệ. Chọn một trong: {', '.join(bang)}")
    return bang[ten](ch, da)


def lay_llm(ch: dict, da: DuAn | None = None):
    return _lay(LLM, "phan_tich", ch, da)


def lay_tts(ch: dict, da: DuAn | None = None):
    return _lay(TTS, "giong", ch, da)
