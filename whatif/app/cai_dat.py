"""Đọc/ghi cài đặt cho app: sửa từng giá trị trong config.toml (giữ nguyên chú thích) và khóa trong .env."""
from __future__ import annotations

import json
import os
import re
from pathlib import Path

from ..config import GOC

CONFIG = GOC / "config.toml"
ENV = GOC / ".env"
ENV_MAU = GOC / ".env.example"
KHOA_APP = ("AI33_API_KEY", "ELEVENLABS_API_KEY", "VBEE_APP_ID", "VBEE_TOKEN", "NINE_ROUTER_API_KEY", "FAL_KEY", "APIMART_API_KEY")


def _gia_tri_toml(v) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return repr(v)
    return json.dumps(str(v), ensure_ascii=False)


def sua_toml(muc: str, khoa: str, gia_tri, duong_dan: Path | None = None) -> None:
    """Đổi dòng `khoa = ...` trong mục [muc]. Giữ chú thích cuối dòng. Không có thì thêm vào cuối mục."""
    duong_dan = Path(duong_dan or CONFIG)
    dong = duong_dan.read_text(encoding="utf-8").splitlines(keepends=True)
    tieu_de = re.compile(r"^\s*\[([^\]]+)\]\s*(#.*)?$")
    trong_muc, vi_tri_cuoi_muc, da_sua = False, None, False
    mau = re.compile(rf"^(\s*{re.escape(khoa)}\s*=\s*)(.*?)(\s*#.*)?(\r?\n)?$")
    for i, d in enumerate(dong):
        m = tieu_de.match(d)
        if m:
            if trong_muc:
                break
            trong_muc = m.group(1).strip() == muc
            vi_tri_cuoi_muc = i + 1 if trong_muc else vi_tri_cuoi_muc
            continue
        if trong_muc:
            if d.strip():
                vi_tri_cuoi_muc = i + 1
            mk = mau.match(d)
            if mk:
                chu_thich = mk.group(3) or ""
                if chu_thich:
                    chu_thich = " " * max(1, 31 - len(mk.group(1)) - len(_gia_tri_toml(gia_tri))) + chu_thich.strip()
                dong[i] = f"{mk.group(1)}{_gia_tri_toml(gia_tri)}{chu_thich}{mk.group(4) or chr(10)}"
                da_sua = True
                break
    if not da_sua:
        if vi_tri_cuoi_muc is None:
            dong.append(f"\n[{muc}]\n")
            vi_tri_cuoi_muc = len(dong)
        dong.insert(vi_tri_cuoi_muc, f"{khoa} = {_gia_tri_toml(gia_tri)}\n")
    tam = duong_dan.with_suffix(".tmp")
    tam.write_text("".join(dong), encoding="utf-8")
    os.replace(tam, duong_dan)


def doc_khoa() -> dict[str, str]:
    kq = {k: "" for k in KHOA_APP}
    if ENV.exists():
        for d in ENV.read_text(encoding="utf-8-sig").splitlines():
            if "=" in d and not d.lstrip().startswith("#"):
                k, v = d.split("=", 1)
                if k.strip() in kq:
                    kq[k.strip()] = v.strip().strip('"').strip("'")
    return kq


def ghi_khoa(moi: dict[str, str]) -> None:
    """Ghi khóa vào .env (tạo từ .env.example nếu chưa có). Cập nhật luôn biến môi trường đang chạy."""
    if ENV.exists():
        dong = ENV.read_text(encoding="utf-8-sig").splitlines()
    elif ENV_MAU.exists():
        dong = ENV_MAU.read_text(encoding="utf-8").splitlines()
    else:
        dong = []
    con_lai = dict(moi)
    for i, d in enumerate(dong):
        if "=" in d and not d.lstrip().startswith("#"):
            k = d.split("=", 1)[0].strip()
            if k in con_lai:
                dong[i] = f"{k}={con_lai.pop(k).strip()}"
    dong += [f"{k}={v.strip()}" for k, v in con_lai.items()]
    tam = ENV.with_suffix(".tmp")
    tam.write_text("\n".join(dong) + "\n", encoding="utf-8")
    os.replace(tam, ENV)
    for k, v in moi.items():
        if v.strip():
            os.environ[k] = v.strip()
        else:
            os.environ.pop(k, None)
