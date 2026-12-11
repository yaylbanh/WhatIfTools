"""Dòng lệnh WhatIfTools. Chạy: python -m whatif <lệnh> ...  (hoặc whatif.bat <lệnh> ... trên Windows)"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .config import LoiCauHinh, doc_cau_hinh
from .kich_ban import tach_doan, thong_ke
from .project import DuAn, VuotNganSach, thu_muc_goc_du_an


def _ds(chuoi: str | None) -> list[str] | None:
    return [x.strip() for x in chuoi.split(",") if x.strip()] if chuoi else None


def lenh_tao(a, ch):
    da = DuAn.tao(a.ten, Path(a.kich_ban), ch)
    tk = thong_ke(tach_doan(da.kich_ban.read_text(encoding="utf-8")))
    print(f"Đã tạo dự án tại {da.thu_muc}\nKịch bản: {tk['so_doan']} đoạn, {tk['so_tu']} từ (~{tk['uoc_tinh_phut']} phút).")


def lenh_doc(a, ch):
    da = DuAn(a.ten, ch)
    doan = tach_doan(da.kich_ban.read_text(encoding="utf-8"))
    for d in doan:
        dau = d["van_ban"].split("\n", 1)[0]
        print(f"Đoạn {d['so']:>2} | {d['tieu_de']:<24} | {len(d['van_ban'].split()):>4} từ | {dau[:50]}")
    tk = thong_ke(doan)
    print(f"Tổng: {tk['so_doan']} đoạn, {tk['so_tu']} từ, ~{tk['uoc_tinh_phut']} phút đọc")


def lenh_phan_tich(a, ch):
    from .buoc.phan_tich import phan_tich
    phan_tich(DuAn(a.ten, ch), lam_lai=a.lam_lai)


def lenh_giong(a, ch):
    from .buoc.giong import giong
    return 1 if giong(DuAn(a.ten, ch), chi=_ds(a.chi)) else 0


def lenh_trang_thai(a, ch):
    da = DuAn(a.ten, ch)
    print(f"Dự án: {da.ten}  ({da.thu_muc})")
    if not da.co_ke_hoach():
        print("  Chưa phân tích. Lệnh tiếp: phan-tich")
    else:
        kh = da.kh
        canh = kh["canh"]
        co_giong = [c for c in canh if c.get("thoi_luong")]
        tong = sum(c["thoi_luong"] for c in co_giong)
        print(f"  Nhân vật: {len(kh['nhan_vat'])} | Đạo cụ: {len(kh['dao_cu'])} | Cảnh: {len(canh)} "
              f"({sum(1 for c in canh if c['hang'] == 'hero')} hero)")
        print(f"  Giọng đọc: {len(co_giong)}/{len(canh)} cảnh, ≈ {int(tong // 60)}:{int(tong % 60):02d}")
    print(f"  Chi phí: {da.tong_chi_phi():.2f} USD / trần {ch.get('chung', {}).get('ngan_sach_moi_video_usd')} USD"
          + (f"  {da.chi_phi_theo_loai()}" if da.tong_chi_phi() else ""))


def lenh_ds_du_an(a, ch):
    goc = thu_muc_goc_du_an()
    ds = sorted(p.name for p in goc.iterdir() if p.is_dir()) if goc.exists() else []
    print("\n".join(ds) if ds else "Chưa có dự án nào.")


def lenh_kiem_9router(a, ch):
    from .providers.llm import NineRouter
    r = NineRouter(ch)
    print(r.kiem_tra())
    print("Gửi thử 1 câu hỏi...")
    print("Trả lời:", r.hoi('Trả về đúng JSON {"ok": true}')[:200])


def lenh_ds_giong(a, ch):
    if a.nha_cung_cap != "ai33":
        raise LoiCauHinh("Hiện chỉ liệt kê được giọng của ai33. ElevenLabs/Vbee: lấy mã giọng trên trang của họ.")
    from .providers.tts import Ai33
    for v in Ai33(ch).danh_sach_giong(a.nha, a.ngon_ngu, a.tim):
        print(f"{v.get('voice_id', ''):<45} {v.get('name', '')}  {v.get('gender', '')}  {v.get('language', '')}")


def tao_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="whatif", description="WhatIfTools - dựng video từ kịch bản")
    p.add_argument("--config", help="đường dẫn file cấu hình (mặc định: config.toml)")
    p.add_argument("--mock", action="store_true", help="chạy thử miễn phí: không gọi AI thật")
    sub = p.add_subparsers(dest="lenh", required=True)

    s = sub.add_parser("tao", help="M0: tạo dự án video từ file kịch bản")
    s.add_argument("ten"); s.add_argument("--kich-ban", required=True)
    s.set_defaults(ham=lenh_tao)

    s = sub.add_parser("doc", help="M1: xem kịch bản được tách đoạn thế nào (không gọi AI)")
    s.add_argument("ten"); s.set_defaults(ham=lenh_doc)

    s = sub.add_parser("phan-tich", help="M2: chia cảnh, nhân vật, đạo cụ qua 9Router")
    s.add_argument("ten"); s.add_argument("--lam-lai", action="store_true", help="bỏ kết quả cũ, phân tích lại từ đầu")
    s.set_defaults(ham=lenh_phan_tich)

    s = sub.add_parser("giong", help="M3: tạo giọng đọc từng cảnh")
    s.add_argument("ten"); s.add_argument("--chi", help="chỉ làm các cảnh này, vd S001,S002")
    s.set_defaults(ham=lenh_giong)

    s = sub.add_parser("trang-thai", help="xem tiến độ và chi phí của dự án")
    s.add_argument("ten"); s.set_defaults(ham=lenh_trang_thai)

    s = sub.add_parser("ds-du-an", help="liệt kê các dự án")
    s.set_defaults(ham=lenh_ds_du_an)

    s = sub.add_parser("kiem-9router", help="kiểm tra 9Router đang chạy và trả lời được")
    s.set_defaults(ham=lenh_kiem_9router)

    s = sub.add_parser("ds-giong", help="liệt kê giọng của nhà cung cấp TTS")
    s.add_argument("nha_cung_cap", choices=["ai33"])
    s.add_argument("--nha", default="vbee", help="vbee | elevenlabs | minimax | edge | fishaudio | kokoro")
    s.add_argument("--ngon-ngu", default="Vietnamese"); s.add_argument("--tim", default="")
    s.set_defaults(ham=lenh_ds_giong)
    return p


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    a = tao_parser().parse_args(argv)
    try:
        ch = doc_cau_hinh(a.config, mock=a.mock)
        return a.ham(a, ch) or 0
    except (LoiCauHinh, VuotNganSach) as e:
        print(f"\n[!] {e}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("\nĐã dừng. Chạy lại lệnh để làm tiếp phần còn lại.", file=sys.stderr)
        return 130
    except Exception as e:  # noqa: BLE001
        print(f"\n[LỖI] {type(e).__name__}: {e}", file=sys.stderr)
        return 1
