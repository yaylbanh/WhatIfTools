"""M0 - Đọc cấu hình (config.toml) và khóa API (.env)."""
from __future__ import annotations

import copy
import os
import tomllib
from pathlib import Path

GOC = Path(__file__).resolve().parent.parent


class LoiCauHinh(Exception):
    """Lỗi do người dùng cần sửa cấu hình/khóa. Không thử lại."""


def doc_env(duong_dan: Path) -> None:
    """Nạp file .env (KEY=VALUE) vào biến môi trường. Biến đã có sẵn thì giữ nguyên."""
    if not duong_dan.exists():
        return
    for dong in duong_dan.read_text(encoding="utf-8-sig").splitlines():
        dong = dong.strip()
        if not dong or dong.startswith("#") or "=" not in dong:
            continue
        khoa, gia_tri = dong.split("=", 1)
        khoa, gia_tri = khoa.strip(), gia_tri.strip().strip('"').strip("'")
        if gia_tri and not os.environ.get(khoa):
            os.environ[khoa] = gia_tri


def doc_cau_hinh(duong_dan: str | Path | None = None, mock: bool = False) -> dict:
    doc_env(GOC / ".env")
    p = Path(duong_dan) if duong_dan else GOC / "config.toml"
    if not p.exists():
        raise LoiCauHinh(f"Không thấy file cấu hình: {p}")
    with p.open("rb") as f:
        ch = tomllib.load(f)
    if mock:
        ch = copy.deepcopy(ch)
        for buoc in ("phan_tich", "giong", "hinh_video"):
            ch.setdefault(buoc, {})["nha_cung_cap"] = "mock"
    return ch


def lay_khoa(ten: str, bat_buoc: bool = True) -> str:
    gia_tri = os.environ.get(ten, "").strip()
    if bat_buoc and not gia_tri:
        raise LoiCauHinh(f"Thiếu khóa {ten}. Nhập trong app (⚙ Cài đặt) hoặc điền {ten} trong file .env.")
    return gia_tri
