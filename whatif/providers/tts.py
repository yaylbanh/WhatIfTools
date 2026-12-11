"""Ổ cắm giọng đọc (TTS). Giao diện chung: tao(van_ban, dich_khong_duoi: Path) -> Path (file đã ghi).

- Ai33: ai33.pro (gộp Vbee, ElevenLabs, MiniMax...). Gọi bất đồng bộ: gửi -> nhận task_id -> hỏi trạng thái.
  Mã việc được lưu lại để thử lại không gửi (và trả tiền) lần nữa (xem "việc đang chờ" bên dưới).
- ElevenLabs: API chính hãng.
- Vbee: API chính hãng Vbee (giọng Việt), cách gọi giống tool dub-voice.
- Mock: tạo file WAV giả đúng độ dài ước tính, không tốn tiền.
"""
from __future__ import annotations

import hashlib
import json
import math
import struct
import time
import urllib.parse
import wave
from pathlib import Path

from ..config import LoiCauHinh, lay_khoa
from ..project import DuAn
from ..util import LoiHttp, ghi_an_toan, http_bytes, http_form, http_json, tai_ve, tim_url

_XONG = {"done", "success", "succeeded", "completed", "complete", "finished"}
_HONG = {"failed", "failure", "error", "cancelled", "canceled"}


def _gia(ch: dict, van_ban: str) -> float:
    return float(ch.get("gia_uoc_tinh_usd", {}).get("giong_moi_1000_ky_tu", 0) or 0) * len(van_ban) / 1000


# ------------------------------------------------------------------ việc đang chờ (chống trả tiền 2 lần)
# ai33 và Vbee chạy bất đồng bộ: gửi yêu cầu (bị tính tiền) -> nhận mã việc -> hỏi trạng thái -> tải file.
# Mã việc được ghi ra file <cảnh>.cho.json NGAY sau khi gửi. Nếu khâu hỏi trạng thái / tải file lỗi
# (mạng, 5xx, quá giờ, tắt app giữa chừng), lần thử lại chỉ hỏi tiếp mã việc cũ, KHÔNG gửi yêu cầu mới.
_HAN_VIEC_CHO_GIAY = 6 * 3600  # việc cũ hơn 6 tiếng coi như hết hạn (link tải thường không còn)


def _file_cho(dich: Path) -> Path:
    return dich.with_name(dich.name + ".cho.json")


def _dau_viec(nha: str, voice: str, toc_do: float, van_ban: str) -> str:
    return hashlib.sha1(f"{nha}|{voice}|{toc_do:g}|{van_ban}".encode("utf-8")).hexdigest()[:16]


def _doc_viec_cho(dich: Path, dau: str) -> str | None:
    f = _file_cho(dich)
    try:
        d = json.loads(f.read_text(encoding="utf-8"))
        if d.get("dau") == dau and time.time() - float(d.get("luc", 0)) < _HAN_VIEC_CHO_GIAY and d.get("ma"):
            return str(d["ma"])
    except (OSError, ValueError, TypeError, AttributeError):
        pass
    _xoa_viec_cho(dich)  # không khớp lời đọc/giọng, hết hạn hoặc file hỏng -> bỏ
    return None


def _ghi_viec_cho(dich: Path, dau: str, ma: str) -> None:
    ghi_an_toan(_file_cho(dich), json.dumps({"dau": dau, "ma": ma, "luc": time.time()}).encode("utf-8"))


def _xoa_viec_cho(dich: Path) -> None:
    _file_cho(dich).unlink(missing_ok=True)


class Ai33:
    ten = "ai33"

    def __init__(self, ch: dict, da: DuAn | None = None):
        c = ch.get("giong", {}).get("ai33", {})
        self.ch, self.da = ch, da
        self.base = str(c.get("base_url") or "https://api.ai33.pro").rstrip("/")
        self.voice_id = str(c.get("voice_id") or "").strip()
        self.task_url = str(c.get("task_url") or "")
        self.dict_id = int(c.get("pronunciation_dictionary_id") or 0)
        self.toc_do = float(ch.get("giong", {}).get("toc_do", 1.0))
        self.h = {"xi-api-key": lay_khoa("AI33_API_KEY")}

    def danh_sach_giong(self, nha: str, ngon_ngu: str = "Vietnamese", tim: str = "") -> list[dict]:
        q = {"provider": nha, "page_size": 100}
        if ngon_ngu:
            q["language"] = ngon_ngu
        if tim:
            q["search"] = tim
        kq = http_json(f"{self.base}/v3/voices?{urllib.parse.urlencode(q)}", headers=self.h, ten="ai33")
        return kq.get("data", []) if isinstance(kq, dict) else []

    def tao(self, van_ban: str, dich: Path) -> Path:
        if not self.voice_id:
            raise LoiCauHinh("Chưa chọn giọng ai33: điền [giong.ai33] voice_id trong config.toml "
                             "(xem danh sách bằng lệnh: whatif ds-giong ai33 --nha vbee).")
        gia = _gia(self.ch, van_ban)
        if self.da:
            self.da.kiem_ngan_sach(gia)
        dau = _dau_viec("ai33", f"{self.voice_id}|{self.dict_id}", self.toc_do, van_ban)
        task = _doc_viec_cho(dich, dau)
        tiep_tuc = task is not None
        if tiep_tuc:
            if self.da:
                self.da.ghi(f"  … {dich.name}: hỏi tiếp việc ai33 đã gửi trước đó ({task}), không gửi lại")
        else:
            truong = {"text": van_ban, "voice_id": self.voice_id, "speed": f"{self.toc_do:g}",
                      "with_transcript": "false"}
            if self.dict_id:
                truong["pronunciation_dictionary_id"] = str(self.dict_id)
            kq = http_form(f"{self.base}/v3/text-to-speech", truong, headers=self.h, ten="ai33")
            task = kq.get("task_id") if isinstance(kq, dict) else None
            if not task:
                raise RuntimeError(f"ai33 không trả task_id: {str(kq)[:300]}")
            task = str(task)
            _ghi_viec_cho(dich, dau, task)
        han = time.monotonic() + 600
        while time.monotonic() < han:
            time.sleep(2.5)
            try:
                tt = http_json(self.task_url.format(task_id=task), headers=self.h, ten="ai33")
            except LoiHttp as e:
                if e.ma == 404 and tiep_tuc:  # việc cũ không còn trên máy chủ -> lần thử sau gửi mới
                    _xoa_viec_cho(dich)
                    raise RuntimeError(f"ai33: việc cũ {task} không còn, sẽ gửi lại") from e
                if e.ma == 404:
                    _xoa_viec_cho(dich)
                    raise LoiCauHinh("ai33: task_url trong config.toml không đúng (404). Mở trang API Document "
                                     "của ai33, mục Common / GET Task, rồi sửa [giong.ai33] task_url.") from e
                raise
            goc = tt.get("data", tt) if isinstance(tt, dict) else {}
            trang_thai = str((goc if isinstance(goc, dict) else {}).get("status") or tt.get("status") or "").lower()
            if trang_thai in _HONG:
                _xoa_viec_cho(dich)
                raise RuntimeError(f"ai33 báo lỗi task: {str(tt)[:300]}")
            url = tim_url(tt)
            if url and (not trang_thai or trang_thai in _XONG):
                duoi = Path(urllib.parse.urlsplit(url).path).suffix.lower()
                ra = dich.with_suffix(duoi if duoi in (".mp3", ".wav", ".m4a", ".ogg") else ".mp3")
                tai_ve(url, ra)
                _xoa_viec_cho(dich)
                if self.da:
                    self.da.ghi_chi_phi("giong", gia, ra.name)
                return ra
        raise TimeoutError("ai33: chờ quá 10 phút chưa xong")


class ElevenLabs:
    ten = "elevenlabs"

    def __init__(self, ch: dict, da: DuAn | None = None):
        c = ch.get("giong", {}).get("elevenlabs", {})
        self.ch, self.da = ch, da
        self.voice_id = str(c.get("voice_id") or "").strip()
        self.model_id = str(c.get("model_id") or "eleven_multilingual_v2")
        self.toc_do = float(ch.get("giong", {}).get("toc_do", 1.0))
        self.h = {"xi-api-key": lay_khoa("ELEVENLABS_API_KEY"), "Accept": "audio/mpeg"}

    def tao(self, van_ban: str, dich: Path) -> Path:
        if not self.voice_id:
            raise LoiCauHinh("Chưa chọn giọng ElevenLabs: điền [giong.elevenlabs] voice_id trong config.toml.")
        gia = _gia(self.ch, van_ban)
        if self.da:
            self.da.kiem_ngan_sach(gia)
        vid = urllib.parse.quote(self.voice_id, safe="")
        body = {"text": van_ban, "model_id": self.model_id}
        if self.toc_do != 1.0:
            body["voice_settings"] = {"speed": max(0.7, min(1.2, self.toc_do))}
        raw = http_bytes(f"https://api.elevenlabs.io/v1/text-to-speech/{vid}?output_format=mp3_44100_128",
                         body=body, headers=self.h, timeout=180, ten="ElevenLabs")
        ra = dich.with_suffix(".mp3")
        ghi_an_toan(ra, raw)
        if self.da:
            self.da.ghi_chi_phi("giong", gia, ra.name)
        return ra


VBEE_GIONG_MAC_DINH = [  # danh sách giọng có sẵn, giống tool dub-voice
    ("hn_female_ngochuyen_full_48k-fhg", "Ngọc Huyền (HN - Nữ)"),
    ("sg_female_tuongvy_call_44k-fhg", "Tường Vy (SG - Nữ)"),
    ("hn_female_maiphuong_vdts_48k-fhg", "Mai Phương (HN - Nữ)"),
    ("sg_female_lantrinh_vdts_48k-fhg", "Lan Trinh (SG - Nữ)"),
    ("sg_male_trungkien_vdts_48k-fhg", "Trung Kiên (SG - Nam)"),
    ("hn_male_manhdung_news_48k-fhg", "Mạnh Dũng (HN - Nam)"),
]


class Vbee:
    """API chính hãng Vbee (api.vbee.vn), gọi bất đồng bộ giống tool dub-voice:
    gửi -> nhận requestId -> hỏi trạng thái tới COMPLETED -> tải audioLink (WAV)."""
    ten = "vbee"
    _WEBHOOK_GIA = "https://webhook.vbee-callback.invalid/noop"  # Vbee bắt buộc có webhook; ta tự hỏi trạng thái

    def __init__(self, ch: dict, da: DuAn | None = None):
        c = ch.get("giong", {}).get("vbee", {})
        self.ch, self.da = ch, da
        self.base = str(c.get("base_url") or "https://api.vbee.vn").rstrip("/")
        self.voice_id = str(c.get("voice_id") or "").strip()
        self.toc_do = float(ch.get("giong", {}).get("toc_do", 1.0))
        self.h = {"Authorization": f"Bearer {lay_khoa('VBEE_TOKEN')}", "App-Id": lay_khoa("VBEE_APP_ID")}

    def tao(self, van_ban: str, dich: Path) -> Path:
        if not self.voice_id:
            raise LoiCauHinh("Chưa chọn giọng Vbee: điền [giong.vbee] voice_id trong config.toml (hoặc chọn trong Cài đặt).")
        gia = _gia(self.ch, van_ban)
        if self.da:
            self.da.kiem_ngan_sach(gia)
        dau = _dau_viec("vbee", self.voice_id, self.toc_do, van_ban)
        rid = _doc_viec_cho(dich, dau)
        tiep_tuc = rid is not None
        if tiep_tuc:
            if self.da:
                self.da.ghi(f"  … {dich.name}: hỏi tiếp việc Vbee đã gửi trước đó ({rid}), không gửi lại")
        else:
            kq = http_json(f"{self.base}/v1/tts", method="POST", headers=self.h, timeout=30, ten="Vbee", body={
                "text": van_ban.strip() or " ", "mode": "async", "voiceCode": self.voice_id,
                "webhookUrl": self._WEBHOOK_GIA, "speed": round(self.toc_do, 2), "outputFormat": "wav"})
            rid = str((kq or {}).get("requestId") or "").strip() if isinstance(kq, dict) else ""
            if not rid:
                raise RuntimeError(f"Vbee không trả requestId: {str(kq)[:300]}")
            _ghi_viec_cho(dich, dau, rid)
        han = time.monotonic() + 300
        while time.monotonic() < han:
            time.sleep(2)
            try:
                tt = http_json(f"{self.base}/v1/tts/requests/{urllib.parse.quote(rid, safe='')}", headers=self.h,
                               timeout=15, ten="Vbee")
            except LoiHttp as e:
                if e.ma == 404 and tiep_tuc:  # việc cũ không còn -> lần thử sau gửi mới
                    _xoa_viec_cho(dich)
                    raise RuntimeError(f"Vbee: việc cũ {rid} không còn, sẽ gửi lại") from e
                raise
            trang_thai = str(tt.get("status") or "").upper() if isinstance(tt, dict) else ""
            if trang_thai == "COMPLETED":
                link = str(tt.get("audioLink") or "").strip()
                if not link:
                    _xoa_viec_cho(dich)
                    raise RuntimeError("Vbee báo xong nhưng không có audioLink.")
                ra = tai_ve(link, dich.with_suffix(".wav"))
                _xoa_viec_cho(dich)
                if self.da:
                    self.da.ghi_chi_phi("giong", gia, ra.name)
                return ra
            if trang_thai == "FAILED":
                _xoa_viec_cho(dich)
                raise RuntimeError(f"Vbee báo lỗi: {tt.get('error') or str(tt)[:300]}")
        raise TimeoutError("Vbee: chờ quá 5 phút chưa xong")


class MockTTS:
    """File WAV giả (tiếng bíp nhỏ) dài theo số từ, để chạy thử cả quy trình miễn phí."""
    ten = "mock"

    def __init__(self, ch: dict, da: DuAn | None = None):
        self.toc_do = float(ch.get("giong", {}).get("toc_do", 1.0)) or 1.0

    def tao(self, van_ban: str, dich: Path) -> Path:
        giay = max(1.0, len(van_ban.split()) / (3.0 * self.toc_do))
        tan_so, rate = 330.0, 16000
        n = int(giay * rate)
        mau = b"".join(struct.pack("<h", int(800 * math.sin(2 * math.pi * tan_so * i / rate))) for i in range(n))
        ra = dich.with_suffix(".wav")
        ra.parent.mkdir(parents=True, exist_ok=True)
        tam = ra.with_name(ra.name + ".part")
        with wave.open(str(tam), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(rate)
            w.writeframes(mau)
        tam.replace(ra)
        return ra
