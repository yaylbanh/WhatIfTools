"""M1 - Đọc kịch bản: tách đoạn theo tiêu đề "Đoạn N: ...", làm sạch ký hiệu định dạng.

Không gọi AI. Kịch bản có tiêu đề đoạn thì phần chữ đứng trước đoạn đầu tiên (tên phim, ghi chú
trạng thái...) bị bỏ qua. Kịch bản không có tiêu đề đoạn thì tự cắt khoảng 1.500 ký tự một phần.
"""
from __future__ import annotations

import re

_TIEU_DE_DOAN = re.compile(
    r"^\s*[#>*_\s]*Đoạn\s+(\d+)\s*[:：.\-–—]?\s*(.*?)\s*(?:\(\s*\d{1,2}:\d{2}\s*\))?\s*[*_]*\s*$",
    re.IGNORECASE)
_DANH_DAU_KIEM_TRA = re.compile(r"[*_]{0,2}\[\s*CẦN\s+KIỂM\s+TRA\s*\][*_]{0,2}", re.IGNORECASE)
_DO_DAI_PHAN = 1500


def lam_sach(dong: str) -> str:
    dong = _DANH_DAU_KIEM_TRA.sub("", dong)
    dong = dong.replace("**", "").replace("__", "")
    dong = re.sub(r"^\s*[>#]+\s*", "", dong)
    return re.sub(r"\s+", " ", dong).strip()


def _bo_qua(dong: str) -> bool:
    s = dong.strip()
    return (not s or s.startswith("#") or set(s) <= set("-—=*_ ")
            or s.lower().startswith(("trạng thái:", "ghi chú:")))


def tach_doan(van_ban: str) -> list[dict]:
    """Trả về danh sách {so, tieu_de, van_ban}. van_ban giữ xuống dòng giữa các câu."""
    doan: list[dict] = []
    mo_dau: list[str] = []
    hien_tai: dict | None = None
    for dong in van_ban.splitlines():
        m = _TIEU_DE_DOAN.match(dong)
        if m:
            hien_tai = {"so": int(m.group(1)), "tieu_de": lam_sach(m.group(2)) or f"Đoạn {m.group(1)}",
                        "_dong": []}
            doan.append(hien_tai)
            continue
        if _bo_qua(dong):
            continue
        sach = lam_sach(dong)
        if not sach:
            continue
        (hien_tai["_dong"] if hien_tai else mo_dau).append(sach)

    if not doan:  # kịch bản không chia đoạn -> tự cắt
        so, gom = 1, []
        for d in mo_dau:
            gom.append(d)
            if sum(len(x) for x in gom) >= _DO_DAI_PHAN:
                doan.append({"so": so, "tieu_de": f"Phần {so}", "_dong": gom})
                so, gom = so + 1, []
        if gom:
            doan.append({"so": so, "tieu_de": f"Phần {so}", "_dong": gom})

    kq = []
    for d in doan:
        noi_dung = "\n".join(d.pop("_dong"))
        if noi_dung:
            kq.append({"so": d["so"], "tieu_de": d["tieu_de"], "van_ban": noi_dung})
    return kq


def thong_ke(doan: list[dict]) -> dict:
    so_tu = sum(len(d["van_ban"].split()) for d in doan)
    return {"so_doan": len(doan), "so_tu": so_tu, "uoc_tinh_phut": round(so_tu / 150, 1)}
