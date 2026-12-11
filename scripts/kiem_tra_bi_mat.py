"""Quét khóa API / bí mật trước khi commit.

Cách dùng:
    python scripts/kiem_tra_bi_mat.py          # quét các file sẽ được commit (hoặc toàn dự án nếu chưa có git)
    python scripts/kiem_tra_bi_mat.py --hook   # dùng làm hook của Claude Code: chặn "git commit" khi phát hiện bí mật

Thoát mã 0 = sạch, 1 = có vấn đề (chế độ thường), 2 = chặn lệnh (chế độ hook).
Chỉ dùng thư viện chuẩn của Python.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

GOC = Path(__file__).resolve().parent.parent

MAU = [
    ("Khóa Anthropic", re.compile(r"sk-ant-[A-Za-z0-9_\-]{20,}")),
    ("Khóa OpenAI", re.compile(r"\bsk-(?:proj-)?[A-Za-z0-9_\-]{32,}")),
    ("Khóa Google", re.compile(r"\bAIza[0-9A-Za-z_\-]{35}\b")),
    ("Token GitHub", re.compile(r"\b(?:ghp|gho|ghs|ghu)_[A-Za-z0-9]{36}\b|\bgithub_pat_[A-Za-z0-9_]{50,}")),
    ("Khóa fal.ai", re.compile(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}:[0-9a-f]{32}\b")),
    ("Khóa riêng (private key)", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("Gán bí mật trực tiếp", re.compile(
        r"(?i)\b[A-Z0-9_]*(?:api[_-]?key|secret|token|password|passwd)[A-Z0-9_]*\s*[:=]\s*[\"']?"
        r"(?!your|xxx|REPLACE|changeme|<)[A-Za-z0-9_\-\.\/+]{20,}")),
]
BO_QUA_THU_MUC = {".git", "node_modules", ".venv", "venv", "__pycache__"}
BO_QUA_DUOI = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".mp4", ".mov", ".webm", ".mp3", ".wav",
               ".m4a", ".ogg", ".ttf", ".otf", ".zip", ".pdf", ".ico"}


def _git(*args: str) -> list[str] | None:
    try:
        kq = subprocess.run(["git", *args], cwd=GOC, capture_output=True, text=True, check=True)
    except (FileNotFoundError, subprocess.CalledProcessError):
        return None
    return [x for x in kq.stdout.splitlines() if x.strip()]


def danh_sach_file() -> list[Path]:
    trong_git = _git("ls-files", "--cached", "--others", "--exclude-standard")
    if trong_git is not None:
        return [GOC / f for f in trong_git if (GOC / f).is_file()]
    return [p for p in GOC.rglob("*")
            if p.is_file() and not (set(p.relative_to(GOC).parts) & BO_QUA_THU_MUC)
            and not p.name.startswith(".env") or p.name == ".env.example"]


def quet() -> list[str]:
    loi = []
    tracked = _git("ls-files", "--cached") or []
    if any(Path(f).name == ".env" for f in tracked):
        loi.append(".env đang nằm trong git! Gỡ ra: git rm --cached .env (và thu hồi các khóa trong đó).")
    vi_du = GOC / ".env.example"
    if vi_du.exists():
        for i, dong in enumerate(vi_du.read_text(encoding="utf-8", errors="ignore").splitlines(), 1):
            if "=" in dong and not dong.lstrip().startswith("#") and dong.split("=", 1)[1].strip():
                loi.append(f".env.example dòng {i}: phải để trống giá trị (chỉ ghi tên biến).")
    for f in danh_sach_file():
        rel = f.relative_to(GOC).as_posix()
        if f.name == ".env" or f.suffix.lower() in BO_QUA_DUOI or rel == "scripts/kiem_tra_bi_mat.py":
            continue
        try:
            noi_dung = f.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for i, dong in enumerate(noi_dung.splitlines(), 1):
            for ten, mau in MAU:
                if mau.search(dong):
                    loi.append(f"{rel} dòng {i}: nghi là {ten}.")
    return loi


def main() -> int:
    if "--hook" in sys.argv:
        try:
            du_lieu = json.load(sys.stdin)
        except json.JSONDecodeError:
            return 0
        lenh = str(du_lieu.get("tool_input", {}).get("command", ""))
        if not re.search(r"\bgit\b.*\bcommit\b", lenh):
            return 0
        loi = quet()
        if loi:
            print("Chặn commit vì nghi có bí mật:\n- " + "\n- ".join(loi), file=sys.stderr)
            return 2
        return 0
    loi = quet()
    if loi:
        print("PHÁT HIỆN VẤN ĐỀ BẢO MẬT:\n- " + "\n- ".join(loi))
        return 1
    print("Sạch: không phát hiện khóa API hay bí mật.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
