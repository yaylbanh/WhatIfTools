"""M3 - Giọng đọc: tạo file giọng cho từng cảnh và đo thời lượng chính xác.

Cảnh nào đã có giọng khớp (cùng lời đọc, nhà cung cấp, giọng, tốc độ) thì bỏ qua.
Sửa lời đọc hoặc đổi giọng trong config thì chạy lại lệnh, tool tự tạo lại đúng những cảnh bị ảnh hưởng.
"""
from __future__ import annotations

import hashlib

from ..project import DuAn
from ..providers import lay_tts
from ..util import chay_song_song, thoi_luong_am_thanh, thu_lai


def _chu_ky(ch: dict, loi_doc: str) -> str:
    g = ch.get("giong", {})
    nha = str(g.get("nha_cung_cap", ""))
    voice = str(g.get(nha, {}).get("voice_id", "")) if isinstance(g.get(nha), dict) else ""
    raw = f"{nha}|{voice}|{g.get('toc_do', 1.0)}|{loi_doc}"
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:16]


def giong(da: DuAn, chi: list[str] | None = None) -> int:
    kh = da.kh
    tts = lay_tts(da.ch, da)
    canh = kh["canh"]

    def can_lam(c: dict) -> bool:
        if chi and c["id"] not in chi:
            return False
        f = c.get("am_thanh")
        return not f or not da.p(f).exists() or c.get("am_thanh_ky") != _chu_ky(da.ch, c["loi_doc"])

    viec = [c for c in canh if can_lam(c)]
    da.ghi(f"Giọng đọc ({tts.ten}): {len(viec)}/{len(canh)} cảnh cần tạo")
    so_lan = int(da.ch.get("chung", {}).get("so_lan_thu_lai", 2))

    def lam(c: dict) -> None:
        f_cu = c.get("am_thanh")
        ra = thu_lai(lambda: tts.tao(c["loi_doc"], da.p("am_thanh", c["id"])), so_lan, da.ghi, c["id"])
        if f_cu and da.p(f_cu) != ra and da.p(f_cu).exists():
            da.p(f_cu).unlink()  # đổi định dạng (vd wav -> mp3) thì xóa file cũ của chính cảnh này
        c["am_thanh"] = da.tuong_doi(ra)
        c["am_thanh_ky"] = _chu_ky(da.ch, c["loi_doc"])
        c["thoi_luong"] = round(thoi_luong_am_thanh(ra), 3)

    loi = chay_song_song(da, viec, lam, "giọng")
    nghi = float(da.ch.get("giong", {}).get("khoang_nghi_giua_canh", 0.25))
    co = [c for c in canh if c.get("thoi_luong")]
    tong = sum(c["thoi_luong"] for c in co) + nghi * len(co)
    da.ghi(f"Giọng: {len(co)}/{len(canh)} cảnh đã có. Tổng thời lượng phim ≈ {int(tong // 60)} phút {int(tong % 60)} giây"
           + (f" | đã tiêu ≈ {da.tong_chi_phi():.2f} USD" if da.tong_chi_phi() else ""))
    return loi
