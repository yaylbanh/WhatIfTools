"""M0 - Dự án video: thư mục, kế hoạch (ke_hoach.json), nhật ký, chi phí và trần ngân sách."""
from __future__ import annotations

import json
import os
import re
import shutil
import threading
import time
from pathlib import Path

from .config import GOC, LoiCauHinh


class VuotNganSach(Exception):
    """Gọi API tiếp sẽ vượt trần ngân sách. Dừng ngay, không thử lại."""


THU_MUC_CON = ("am_thanh",)  # module sau thêm thư mục của mình khi cần


def thu_muc_goc_du_an() -> Path:
    """Nơi chứa các dự án video. Đổi được bằng biến môi trường WHATIF_DU_AN (dùng khi test)."""
    return Path(os.environ.get("WHATIF_DU_AN") or GOC / "du_an")


def ten_hop_le(ten: str) -> str:
    ten = ten.strip()
    if not re.fullmatch(r"[A-Za-z0-9_\-]{1,60}", ten):
        raise LoiCauHinh("Tên dự án chỉ dùng chữ không dấu, số, '-' và '_' (vd: xe-buyt-19).")
    return ten


class DuAn:
    """Một video = một thư mục du_an/<ten>/ chứa kịch bản, kế hoạch, âm thanh, nhật ký, chi phí."""

    # App giao diện đăng ký hàm vào đây để nhận từng dòng nhật ký (hiện lên màn hình).
    nguoi_nghe: list = []

    def __init__(self, ten: str, cau_hinh: dict, tao_moi: bool = False):
        self.ten = ten_hop_le(ten)
        self.ch = cau_hinh
        self.thu_muc = thu_muc_goc_du_an() / self.ten
        if not self.thu_muc.exists() and not tao_moi:
            raise LoiCauHinh(f"Chưa có dự án '{ten}'. Tạo bằng: whatif tao {ten} --kich-ban <file>")
        for con in THU_MUC_CON:
            (self.thu_muc / con).mkdir(parents=True, exist_ok=True)
        self.kich_ban = self.thu_muc / "kich_ban.md"
        self.ke_hoach_file = self.thu_muc / "ke_hoach.json"
        self.chi_phi_file = self.thu_muc / "chi_phi.jsonl"
        self.nhat_ky_file = self.thu_muc / "nhat_ky.txt"
        self._khoa = threading.RLock()
        self._kh: dict | None = None

    # ---------------------------------------------------------- tạo dự án
    @classmethod
    def tao(cls, ten: str, kich_ban: Path, cau_hinh: dict) -> "DuAn":
        kich_ban = Path(kich_ban)
        if not kich_ban.is_file():
            raise LoiCauHinh(f"Không thấy file kịch bản: {kich_ban}")
        da = cls(ten, cau_hinh, tao_moi=True)
        if da.kich_ban.exists():
            raise LoiCauHinh(f"Dự án '{ten}' đã có kịch bản. Không ghi đè. Muốn làm lại thì tạo tên dự án khác.")
        shutil.copyfile(kich_ban, da.kich_ban)
        da.ghi(f"Tạo dự án '{ten}' từ {kich_ban.name}")
        return da

    def p(self, *phan: str) -> Path:
        return self.thu_muc.joinpath(*phan)

    def tuong_doi(self, duong_dan: Path) -> str:
        return Path(duong_dan).resolve().relative_to(self.thu_muc.resolve()).as_posix()

    # ---------------------------------------------------------- kế hoạch
    def co_ke_hoach(self) -> bool:
        return self.ke_hoach_file.exists()

    @property
    def kh(self) -> dict:
        if self._kh is None:
            if not self.co_ke_hoach():
                raise LoiCauHinh("Chưa có ke_hoach.json. Chạy bước phân tích trước: whatif phan-tich <ten>")
            self._kh = json.loads(self.ke_hoach_file.read_text(encoding="utf-8"))
        return self._kh

    def luu(self, kh: dict | None = None) -> None:
        """Ghi kế hoạch kiểu an toàn: ghi file tạm rồi thay thế, không bao giờ để file hỏng dở."""
        with self._khoa:
            if kh is not None:
                self._kh = kh
            if self._kh is None:
                return
            tam = self.ke_hoach_file.with_suffix(".tmp")
            tam.write_text(json.dumps(self._kh, ensure_ascii=False, indent=2), encoding="utf-8")
            os.replace(tam, self.ke_hoach_file)

    # ---------------------------------------------------------- nhật ký
    def ghi(self, *thong_diep: object) -> None:
        dong = time.strftime("%H:%M:%S ") + " ".join(str(t) for t in thong_diep)
        try:
            print(dong, flush=True)
        except (OSError, ValueError, AttributeError):  # app chạy bằng pythonw không có cửa sổ lệnh
            pass
        with self._khoa, self.nhat_ky_file.open("a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d ") + dong + "\n")
        for ham in list(DuAn.nguoi_nghe):
            try:
                ham(dong)
            except Exception:  # noqa: BLE001
                pass

    # ---------------------------------------------------------- chi phí
    def tong_chi_phi(self) -> float:
        if not self.chi_phi_file.exists():
            return 0.0
        tong = 0.0
        for dong in self.chi_phi_file.read_text(encoding="utf-8").splitlines():
            if dong.strip():
                tong += float(json.loads(dong).get("usd", 0))
        return round(tong, 4)

    def kiem_ngan_sach(self, du_kien_usd: float) -> None:
        """Gọi TRƯỚC mỗi lần gọi API trả phí."""
        tran = float(self.ch.get("chung", {}).get("ngan_sach_moi_video_usd", 0) or 0)
        if tran <= 0:
            return
        with self._khoa:
            da_tieu = self.tong_chi_phi()
            if da_tieu + du_kien_usd > tran:
                raise VuotNganSach(
                    f"Dừng: đã tiêu ~{da_tieu:.2f} USD, gọi thêm (~{du_kien_usd:.2f}) sẽ vượt trần {tran:g} USD. "
                    "Muốn chạy tiếp thì tăng ngan_sach_moi_video_usd trong config.toml.")

    def ghi_chi_phi(self, loai: str, usd: float, chi_tiet: str = "") -> None:
        if usd <= 0:
            return
        with self._khoa, self.chi_phi_file.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"luc": time.strftime("%Y-%m-%d %H:%M:%S"), "loai": loai,
                                "usd": round(usd, 5), "chi_tiet": chi_tiet}, ensure_ascii=False) + "\n")

    def chi_phi_theo_loai(self) -> dict[str, float]:
        kq: dict[str, float] = {}
        if self.chi_phi_file.exists():
            for dong in self.chi_phi_file.read_text(encoding="utf-8").splitlines():
                if dong.strip():
                    d = json.loads(dong)
                    kq[d["loai"]] = round(kq.get(d["loai"], 0) + float(d["usd"]), 4)
        return kq
