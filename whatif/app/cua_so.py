"""App WhatIfTools: dự án, phân tích, giọng và ảnh/video xem trước từng cảnh."""
from __future__ import annotations

import os
import json
import re
import subprocess
import sys
import tempfile
import traceback
from pathlib import Path

from PySide6.QtCore import QObject, Qt, QThread, QUrl, Signal
from PySide6.QtGui import QAction, QColor, QFont
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QCheckBox, QComboBox, QDialog, QDialogButtonBox,
                               QDoubleSpinBox, QFileDialog, QFormLayout, QGroupBox, QHBoxLayout, QHeaderView, QLabel,
                               QLineEdit, QListWidget, QListWidgetItem, QMainWindow, QMessageBox, QPlainTextEdit,
                               QProgressBar, QPushButton, QSplitter, QStackedWidget, QTableWidget, QTableWidgetItem, QTabWidget,
                               QToolBar, QVBoxLayout, QWidget)

from .. import __version__
from ..config import GOC, LoiCauHinh, doc_cau_hinh
from ..kich_ban import tach_doan, thong_ke
from ..project import DuAn, VuotNganSach, thu_muc_goc_du_an
from ..phong_cach import NET_VE
from . import cai_dat

try:  # phát giọng đọc; thiếu thì app vẫn chạy, chỉ không nghe được
    from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
except ImportError:  # pragma: no cover
    QMediaPlayer = None


# ======================================================================
#  CHẠY VIỆC NẶNG Ở LUỒNG RIÊNG (app không bị đơ)
# ======================================================================
class CauNoiNhatKy(QObject):
    dong_moi = Signal(str)


class Viec(QThread):
    xong = Signal(bool, str)

    def __init__(self, ham, ten: str, doi_loi=None):
        super().__init__()
        self.ham, self.ten, self.doi_loi = ham, ten, doi_loi

    def run(self):
        try:
            kq = self.ham()
            self.xong.emit(True, kq if isinstance(kq, str) else "")
        except (LoiCauHinh, VuotNganSach) as e:
            self.xong.emit(False, str(e))
        except Exception as e:  # noqa: BLE001
            try:  # app chạy bằng pythonw thì không có cửa sổ lệnh để in
                traceback.print_exc()
            except Exception:  # noqa: BLE001
                pass
            self.xong.emit(False, self.doi_loi(e) if self.doi_loi else f"{type(e).__name__}: {e}")


# ======================================================================
#  HỘP THOẠI TẠO DỰ ÁN
# ======================================================================
class HopTaoDuAn(QDialog):
    def __init__(self, cha):
        super().__init__(cha)
        self.setWindowTitle("Tạo dự án video mới")
        self.resize(720, 560)
        lo = QVBoxLayout(self)
        form = QFormLayout()
        self.ten = QLineEdit()
        self.ten.setPlaceholderText("vd: xe-buyt-19  (chữ không dấu, số, - và _)")
        form.addRow("Tên dự án:", self.ten)
        hang = QHBoxLayout()
        self.file = QLineEdit()
        self.file.setPlaceholderText("Chọn file kịch bản .md / .txt  — hoặc dán kịch bản vào ô bên dưới")
        nut = QPushButton("Chọn file...")
        nut.clicked.connect(self._chon)
        hang.addWidget(self.file); hang.addWidget(nut)
        form.addRow("File kịch bản:", hang)
        lo.addLayout(form)
        lo.addWidget(QLabel("Hoặc dán kịch bản (giữ các dòng tiêu đề kiểu 'Đoạn 1: ...'):"))
        self.dan = QPlainTextEdit()
        lo.addWidget(self.dan, 1)
        nuts = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        nuts.button(QDialogButtonBox.Ok).setText("Tạo dự án")
        nuts.button(QDialogButtonBox.Cancel).setText("Hủy")
        nuts.accepted.connect(self._ok); nuts.rejected.connect(self.reject)
        lo.addWidget(nuts)

    def _chon(self):
        f, _ = QFileDialog.getOpenFileName(self, "Chọn kịch bản", str(GOC / "sources"),
                                           "Kịch bản (*.md *.txt);;Tất cả (*.*)")
        if f:
            self.file.setText(f)
            if not self.ten.text().strip():
                self.ten.setText(re.sub(r"[^A-Za-z0-9_\-]+", "-", Path(f).stem.replace("kich-ban-", ""))[:60].strip("-"))

    def _ok(self):
        if not re.fullmatch(r"[A-Za-z0-9_\-]{1,60}", self.ten.text().strip()):
            QMessageBox.warning(self, "Tên chưa hợp lệ", "Tên dự án chỉ dùng chữ không dấu, số, '-' và '_'.")
            return
        if not self.file.text().strip() and not self.dan.toPlainText().strip():
            QMessageBox.warning(self, "Thiếu kịch bản", "Chọn file kịch bản hoặc dán kịch bản vào ô.")
            return
        self.accept()

    def nguon_kich_ban(self) -> Path:
        if self.dan.toPlainText().strip():
            tam = Path(tempfile.mkdtemp()) / "kich_ban.md"
            tam.write_text(self.dan.toPlainText(), encoding="utf-8")
            return tam
        return Path(self.file.text().strip())


# ======================================================================
#  HỘP THOẠI CÀI ĐẶT
# ======================================================================
CAU_NGHE_THU = "Năm giờ bốn mươi sáng. Hai tiếng còi. Bạn đứng đó ba giây, rồi bạn chạy."
NHA_GIONG = [("vbee", "Vbee (chính hãng)"), ("ai33", "ai33"), ("elevenlabs", "ElevenLabs")]
KHO_AI33 = [("vbee", "Vbee"), ("elevenlabs", "ElevenLabs"), ("minimax", "MiniMax"),
            ("fishaudio", "Fish Audio"), ("edge", "Edge (Microsoft)")]
_VIEN_DO = "border: 1px solid #d33; background: #fff4f4;"


def _ma_trong_o(o: QComboBox) -> str:
    """Lấy mã giọng: chọn từ danh sách thì lấy mã ẩn, gõ tay thì lấy chữ đã gõ."""
    chu = o.currentText().strip()
    i = o.findText(chu)
    if i >= 0 and o.itemData(i):
        return str(o.itemData(i))
    return chu.split("—")[-1].strip()


def _chon_ma(o: QComboBox, ma: str) -> None:
    i = o.findData(ma) if ma else 0
    if i >= 0:
        o.setCurrentIndex(i)
    elif ma:
        o.addItem(ma, ma)
        o.setCurrentIndex(o.count() - 1)


def _o_giong() -> QComboBox:
    o = QComboBox()
    o.setEditable(True)
    o.setMinimumContentsLength(34)
    o.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
    return o


class HopCaiDat(QDialog):
    def __init__(self, cha, cau_nghe_thu: str | None = None):
        super().__init__(cha)
        self.setWindowTitle("Cài đặt")
        screen = QApplication.primaryScreen()
        area = screen.availableGeometry() if screen else None
        self.resize(min(1060, area.width() - 60) if area else 1060,
                    min(780, area.height() - 60) if area else 780)
        self.cau_nghe_thu = (cau_nghe_thu or CAU_NGHE_THU)[:300]
        self.viec: Viec | None = None
        self._fal_viec = None
        ch = doc_cau_hinh()
        khoa = cai_dat.doc_khoa()
        lo = QVBoxLayout(self)
        self.tabs = QTabWidget()
        lo.addWidget(self.tabs)

        # ---------------- tab phân tích ----------------
        w = QWidget(); f = QFormLayout(w)
        r = ch.get("phan_tich", {}).get("9router", {})
        self.r_url = QLineEdit(str(r.get("base_url", "http://localhost:20128/v1")))
        self.r_model = QComboBox(); self.r_model.setEditable(True)
        self.r_model.setCurrentText(str(r.get("model", "")))
        nut_model = QPushButton("Lấy danh sách model từ 9Router")
        nut_model.clicked.connect(self._lay_model)
        self.r_json = QCheckBox("Bắt AI trả JSON (tắt nếu model báo lỗi)")
        self.r_json.setChecked(bool(r.get("ep_tra_json", True)))
        f.addRow("Địa chỉ 9Router:", self.r_url)
        f.addRow("Model:", self.r_model)
        f.addRow("", nut_model)
        f.addRow("", self.r_json)
        f.addRow("API key 9Router (nếu có):", self._o_khoa("NINE_ROUTER_API_KEY", khoa))
        self.tabs.addTab(w, "Phân tích (9Router)")

        # ---------------- tab giọng ----------------
        g = ch.get("giong", {})
        w = QWidget(); lg = QVBoxLayout(w)
        tren = QFormLayout()
        self.g_nha = QComboBox()
        for ma, ten in NHA_GIONG:
            self.g_nha.addItem(ten, ma)
        tren.addRow("Dùng giọng của:", self.g_nha)
        lg.addLayout(tren)

        self.trang = QStackedWidget()
        self.trang.addWidget(self._trang_vbee(g.get("vbee", {}), khoa))
        self.trang.addWidget(self._trang_ai33(g.get("ai33", {}), khoa))
        self.trang.addWidget(self._trang_11(g.get("elevenlabs", {}), khoa))
        lg.addWidget(self.trang)

        duoi = QFormLayout()
        self.g_toc = QDoubleSpinBox(); self.g_toc.setRange(0.5, 1.5); self.g_toc.setSingleStep(0.05)
        self.g_toc.setValue(float(g.get("toc_do", 1.0)))
        duoi.addRow("Tốc độ đọc:", self.g_toc)
        lg.addLayout(duoi)
        self.trang_thai_nghe = QLabel("")
        self.trang_thai_nghe.setWordWrap(True)
        lg.addWidget(self.trang_thai_nghe)
        lg.addStretch(1)
        self.g_nha.currentIndexChanged.connect(self.trang.setCurrentIndex)
        self.g_nha.currentIndexChanged.connect(lambda _: self.trang_thai_nghe.setText(""))
        _chon_ma(self.g_nha, str(g.get("nha_cung_cap", "vbee")) if g.get("nha_cung_cap") != "mock" else "vbee")
        self.trang.setCurrentIndex(self.g_nha.currentIndex())
        self.tabs.addTab(w, "Giọng đọc")

        # ---------------- provider ảnh; giữ riêng cấu hình từng bên ----------------
        hv = ch.get("hinh_video", {})
        ra = hv.get("9router", {})
        from ..providers.media import NHA_CUNG_CAP_ANH
        from ..providers.fal_media import ANH_MODEL, ANH_SUA_MODEL
        w = QWidget(); la = QVBoxLayout(w)
        tren_anh = QFormLayout()
        self.a_nha = QComboBox()
        for ma, info in NHA_CUNG_CAP_ANH.items():
            self.a_nha.addItem(info["ten"], ma)
        tren_anh.addRow("Nhà cung cấp ảnh:", self.a_nha); la.addLayout(tren_anh)
        self.a_trang = QStackedWidget(); la.addWidget(self.a_trang)
        trang_router = QWidget(); f = QFormLayout(trang_router)
        self.a_url = QLineEdit(str(ra.get("base_url", r.get("base_url", "http://localhost:20128/v1"))))
        self.a_model = QComboBox(); self.a_model.setEditable(True)
        self.a_model.setMinimumContentsLength(28)
        self.a_model.setCurrentText(str(ra.get("model", "")))
        self.n_model_anh = QPushButton("Lấy danh sách model ảnh từ 9Router")
        self.n_model_anh.clicked.connect(self._lay_model_anh)
        self._model_anh_viec = None
        self.a_trang_thai = QLabel("Chọn model ảnh riêng; model phân tích ở tab đầu không bị thay đổi.")
        self.a_trang_thai.setWordWrap(True)
        self.a_size = QComboBox(); self.a_size.setEditable(True)
        self.a_size.addItems(["auto", "1536x864", "1280x720", "1792x1024", "1536x1024"])
        self.a_size.setCurrentText(str(ra.get("size", "auto")))
        self.a_gia = QDoubleSpinBox(); self.a_gia.setRange(0, 100); self.a_gia.setDecimals(4)
        self.a_gia.setSuffix(" USD / ảnh"); self.a_gia.setValue(float(ra.get("gia_moi_anh_usd", 0)))
        self.a_style = QPlainTextEdit(str(hv.get("phong_cach", "Original 2D cel-shaded animation, Vietnamese backgrounds.")))
        self.a_style.setFixedHeight(90)
        self.a_style.textChanged.connect(self._net_ve_da_sua)
        f.addRow("Địa chỉ 9Router:", self.a_url)
        f.addRow("Model vẽ ảnh:", self.a_model)
        f.addRow("", self.n_model_anh)
        f.addRow("", self.a_trang_thai)
        f.addRow("Kích thước yêu cầu:", self.a_size)
        f.addRow("Giá ước tính:", self.a_gia)
        note = QLabel("Giá 0: chưa đặt giá / theo gói. Auto để model chọn kích thước theo prompt; ảnh cảnh cần 16:9. "
                      "Ảnh tham chiếu dùng adapter tương thích (vd Codex cx/...). Dùng chung API key ở tab Phân tích.")
        note.setWordWrap(True); f.addRow(note)
        self.a_trang.addWidget(trang_router)
        trang_fal = QWidget(); ff = QFormLayout(trang_fal)
        fa = hv.get("fal", {})
        self.fa_model = QLineEdit(str(fa.get("model", hv.get("fal_anh_model", ANH_MODEL))))
        self.fa_ref_model = QLineEdit(str(fa.get("model_tham_chieu", hv.get("anh_sua_model", ANH_SUA_MODEL))))
        self.fa_model.setReadOnly(True); self.fa_ref_model.setReadOnly(True)
        self.fa_gia = QDoubleSpinBox(); self.fa_gia.setRange(0, 100); self.fa_gia.setDecimals(4)
        self.fa_gia.setSuffix(" USD / megapixel")
        self.fa_gia.setValue(float(fa.get("gia_moi_mp_usd", hv.get("gia_anh_moi_mp_usd", .005))))
        ff.addRow("Model tạo ảnh:", self.fa_model)
        ff.addRow("Model có tham chiếu:", self.fa_ref_model)
        ff.addRow("Giá ước tính:", self.fa_gia)
        note_fal = QLabel("Hiện hỗ trợ bộ FLUX.2 Flash, tối đa 4 ảnh tham chiếu, ảnh 1280×720. "
                          "Nhập API key fal.ai ở tab Video; ảnh và video dùng chung khóa này.")
        note_fal.setWordWrap(True); ff.addRow(note_fal)
        self.a_trang.addWidget(trang_fal)
        self.a_nha.currentIndexChanged.connect(self.a_trang.setCurrentIndex)
        _chon_ma(self.a_nha, hv.get("nha_cung_cap", "9router") if hv.get("nha_cung_cap") != "mock" else "9router")
        self.a_trang.setCurrentIndex(self.a_nha.currentIndex())
        self.n_phong_cach = QPushButton("Chọn phong cách bằng ảnh mẫu…")
        self.n_phong_cach.clicked.connect(lambda: self.tabs.setCurrentWidget(self.trang_phong_cach))
        la.addWidget(self.n_phong_cach); la.addStretch()
        self.tabs.addTab(w, "Vẽ ảnh")

        from .phong_cach import ThuVienPhongCach
        self.trang_phong_cach = QWidget(); ls = QVBoxLayout(self.trang_phong_cach)
        style_note = QLabel("Chọn nét vẽ chung cho video. Bấm thẻ để chọn, ↗ để xem ảnh mẫu lớn.")
        style_note.setWordWrap(True); ls.addWidget(style_note)
        self.thu_vien_phong_cach = ThuVienPhongCach(self.a_style.toPlainText())
        self.thu_vien_phong_cach.da_chon.connect(self.a_style.setPlainText)
        ls.addWidget(self.thu_vien_phong_cach, 1)
        self.a_ten_phong_cach = QLabel()
        self.a_ten_phong_cach.setWordWrap(True); ls.addWidget(self.a_ten_phong_cach)
        ls.addWidget(self.a_style)
        note = QLabel("Có thể sửa mô tả bằng tiếng Việt. Bấm Lưu để áp dụng cho lượt tạo mới. Ảnh, video và giọng đã làm vẫn giữ lại.")
        note.setWordWrap(True); ls.addWidget(note)
        self.tabs.addTab(self.trang_phong_cach, "Phong cách")
        self._net_ve_da_sua()

        w = QWidget(); lv = QVBoxLayout(w)
        chon_video = QFormLayout()
        self.v_kieu = QComboBox()
        self.v_kieu.addItem("Tạo trực tiếp từ prompt (APIMart)", "prompt")
        self.v_kieu.addItem("Tạo từ ảnh đã duyệt", "anh")
        _chon_ma(self.v_kieu, hv.get("video_dau_vao", "anh"))
        chon_video.addRow("Cách tạo video:", self.v_kieu)
        self.v_am_thanh = QComboBox()
        self.v_am_thanh.addItem("AI tạo giọng cùng video (APIMart)", "ai")
        self.v_am_thanh.addItem("Ghép giọng riêng", "tts")
        _chon_ma(self.v_am_thanh, hv.get("video_am_thanh", "tts"))
        chon_video.addRow("Âm thanh:", self.v_am_thanh)
        self.v_nha = QComboBox()
        self.v_nha.addItem("fal.ai", "fal"); self.v_nha.addItem("APIMart", "apimart")
        chon_video.addRow("Nhà cung cấp video:", self.v_nha); lv.addLayout(chon_video)
        self.v_trang = QStackedWidget(); lv.addWidget(self.v_trang)
        trang_video_fal = QWidget(); f = QFormLayout(trang_video_fal)
        from ..providers.fal_media import VIDEO_MODEL
        self.v_model = QLineEdit(str(hv.get("video_model", VIDEO_MODEL))); self.v_model.setReadOnly(True)
        self.v_res = QComboBox(); self.v_res.addItems(["480P", "768P", "1080P"])
        self.v_res.setCurrentText(str(hv.get("video_do_phan_giai", "768P")))
        self.v_gia = QDoubleSpinBox(); self.v_gia.setRange(.001, 10); self.v_gia.setDecimals(4)
        self.v_gia.setSuffix(" USD / giây"); self.v_gia.setValue(float(hv.get("gia_video_moi_giay_usd", .04)))
        self.v_res.currentTextChanged.connect(lambda s: self.v_gia.setValue({"480P": .025, "768P": .04, "1080P": .08}[s]))
        f.addRow("API key fal.ai:", self._o_khoa("FAL_KEY", khoa))
        self.n_kiem_fal = QPushButton("Kiểm tra khóa fal — không tạo video")
        self.n_kiem_fal.clicked.connect(self._kiem_fal)
        self.fal_trang_thai = QLabel("Kiểm tra dùng khóa trong ô, chưa cần Lưu.")
        self.fal_trang_thai.setWordWrap(True); self.fal_trang_thai.setTextFormat(Qt.PlainText)
        f.addRow(self.n_kiem_fal); f.addRow(self.fal_trang_thai)
        f.addRow("Model video thử:", self.v_model)
        f.addRow("Độ phân giải:", self.v_res)
        f.addRow("Giá ước tính:", self.v_gia)
        note = QLabel("Tạo video từ ảnh đã duyệt, tối đa 15 giây/lượt. "
                      "Mỗi lần tạo sẽ hiện chi phí dự kiến để ông quyết định. Giọng được ghép ở bước Xem trước.")
        note.setWordWrap(True); f.addRow(note)
        self.v_trang.addWidget(trang_video_fal)

        ap = hv.get("apimart", {})
        trang_apimart = QWidget(); f = QFormLayout(trang_apimart)
        f.addRow("API key APIMart:", self._o_khoa("APIMART_API_KEY", khoa))
        self.n_chuyen_khoa_ap = QPushButton("Chuyển khóa đã nhập nhầm ở fal")
        self.n_chuyen_khoa_ap.clicked.connect(self._chuyen_khoa_apimart)
        f.addRow(self.n_chuyen_khoa_ap)
        self.ap_model = QLineEdit(str(ap.get("model", "MiniMax-H3-Max"))); self.ap_model.setReadOnly(True)
        self.ap_res = QComboBox(); self.ap_res.addItems(["480P", "768P", "1080P"])
        self.ap_res.setCurrentText(str(ap.get("resolution", "480P")))
        self.ap_gia = QDoubleSpinBox(); self.ap_gia.setRange(0, 100); self.ap_gia.setDecimals(4)
        self.ap_gia.setSuffix(" USD / giây"); self.ap_gia.setValue(float(ap.get("gia_moi_giay_usd", 0)))
        self.ap_res.currentTextChanged.connect(lambda _: self.ap_gia.setValue(0))
        f.addRow("Model video:", self.ap_model)
        f.addRow("Độ phân giải:", self.ap_res)
        self.ap_trang_thai = QLabel("Dùng khóa lấy từ apimart.ai/keys. Clip dài 5–15 giây; "
                                   "chọn AI tạo giọng để gửi lời đọc cùng prompt, hoặc ghép giọng riêng. "
                                   "App tự lấy giá và hiện để ông xác nhận trước khi tạo.")
        self.ap_trang_thai.setWordWrap(True); self.ap_trang_thai.setTextFormat(Qt.PlainText)
        f.addRow(self.ap_trang_thai)
        self.v_trang.addWidget(trang_apimart)
        self.v_nha.currentIndexChanged.connect(self.v_trang.setCurrentIndex)
        _chon_ma(self.v_nha, hv.get("video_nha_cung_cap", "fal"))
        self.v_trang.setCurrentIndex(self.v_nha.currentIndex())
        self.v_kieu.currentIndexChanged.connect(lambda: self.v_nha.setCurrentIndex(
            self.v_nha.findData("apimart")) if self.v_kieu.currentData() == "prompt" else None)
        self.v_am_thanh.currentIndexChanged.connect(lambda: self.v_nha.setCurrentIndex(
            self.v_nha.findData("apimart")) if self.v_am_thanh.currentData() == "ai" else None)
        self.tabs.addTab(w, "Video")
        for name in ("FAL_KEY", "APIMART_API_KEY"):
            self.findChild(QLineEdit, name).textChanged.connect(self._cap_nhat_chuyen_khoa)
        self._cap_nhat_chuyen_khoa()

        # ---------------- tab chung ----------------
        w = QWidget(); f = QFormLayout(w)
        self.ngan_sach = QDoubleSpinBox(); self.ngan_sach.setRange(0, 10000); self.ngan_sach.setSuffix(" USD")
        self.ngan_sach.setValue(float(ch.get("chung", {}).get("ngan_sach_moi_video_usd", 150)))
        f.addRow("Trần chi phí mỗi video:", self.ngan_sach)
        f.addRow(QLabel("Khóa API được lưu trong file .env trên máy này, không đưa lên GitHub."))
        self.tabs.addTab(w, "Chung")

        nuts = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        nuts.button(QDialogButtonBox.Save).setText("Lưu")
        nuts.button(QDialogButtonBox.Cancel).setText("Hủy")
        nuts.accepted.connect(self._luu); nuts.rejected.connect(self.reject)
        lo.addWidget(nuts)

        self.nguoi_phat = None
        if QMediaPlayer is not None:
            self.nguoi_phat = QMediaPlayer(self)
            self._loa = QAudioOutput(self)
            self.nguoi_phat.setAudioOutput(self._loa)

    # ---------------------------------------------------------- 3 trang nhà cung cấp
    def _nut_nghe(self, nha: str) -> QPushButton:
        n = QPushButton("▶ Nghe thử (kiểm tra luôn khóa)")
        n.setObjectName(f"nghe_{nha}")
        n.clicked.connect(lambda: self._nghe_thu(nha))
        return n

    def _trang_vbee(self, c: dict, khoa: dict) -> QWidget:
        from ..providers.tts import VBEE_GIONG_MAC_DINH
        w = QGroupBox("Vbee (chính hãng)"); f = QFormLayout(w)
        self.vb_giong = _o_giong()
        for ma, ten in VBEE_GIONG_MAC_DINH:
            self.vb_giong.addItem(ten, ma)
            self.vb_giong.setItemData(self.vb_giong.count() - 1, ma, Qt.ToolTipRole)
        _chon_ma(self.vb_giong, str(c.get("voice_id", "")))
        f.addRow("Giọng:", self.vb_giong)
        f.addRow("App ID:", self._o_khoa("VBEE_APP_ID", khoa))
        f.addRow("Token:", self._o_khoa("VBEE_TOKEN", khoa))
        f.addRow("", self._nut_nghe("vbee"))
        f.addRow(QLabel("<small>Giọng khác: gõ mã voiceCode của Vbee vào ô Giọng.</small>"))
        return w

    def _trang_ai33(self, c: dict, khoa: dict) -> QWidget:
        w = QGroupBox("ai33"); f = QFormLayout(w)
        self.a_kho = QComboBox()
        for ma, ten in KHO_AI33:
            self.a_kho.addItem(ten, ma)
        self.a_giong = _o_giong()
        ma = str(c.get("voice_id", ""))
        if ma:
            self.a_giong.addItem(ma, ma)
            _chon_ma(self.a_kho, ma.split("_", 1)[0])
        n_tai = QPushButton("Tải danh sách giọng tiếng Việt")
        n_tai.clicked.connect(self._lay_giong_ai33)
        f.addRow("API key:", self._o_khoa("AI33_API_KEY", khoa))
        f.addRow("Kho giọng trong ai33:", self.a_kho)
        f.addRow("Giọng:", self.a_giong)
        f.addRow("", n_tai)
        f.addRow("", self._nut_nghe("ai33"))
        self.a_hien_nang_cao = QCheckBox("Hiện cài đặt nâng cao (chỉ sửa khi được hướng dẫn)")
        nang_cao = QWidget(); fn = QFormLayout(nang_cao); fn.setContentsMargins(0, 0, 0, 0)
        self.a_task = QLineEdit(str(c.get("task_url", "")))
        fn.addRow("Địa chỉ hỏi trạng thái:", self.a_task)
        nang_cao.setVisible(False)
        self.a_hien_nang_cao.toggled.connect(nang_cao.setVisible)
        f.addRow(self.a_hien_nang_cao)
        f.addRow(nang_cao)
        return w

    def _trang_11(self, c: dict, khoa: dict) -> QWidget:
        w = QGroupBox("ElevenLabs"); f = QFormLayout(w)
        self.e_giong = QLineEdit(str(c.get("voice_id", "")))
        self.e_giong.setPlaceholderText("Voice ID, lấy ở trang ElevenLabs → Voices")
        f.addRow("API key:", self._o_khoa("ELEVENLABS_API_KEY", khoa))
        f.addRow("Voice ID:", self.e_giong)
        f.addRow("", self._nut_nghe("elevenlabs"))
        f.addRow(QLabel("<small>Bản miễn phí của ElevenLabs không được dùng cho video kiếm tiền.</small>"))
        return w

    # ---------------------------------------------------------- ô khóa & kiểm tra ô trống
    def _o_khoa(self, ten: str, khoa: dict) -> QLineEdit:
        o = QLineEdit(khoa.get(ten, ""))
        o.setEchoMode(QLineEdit.Password)
        o.setPlaceholderText("chưa có")
        o.setObjectName(ten)
        o.textChanged.connect(lambda _=None, o=o: o.setStyleSheet(""))
        return o

    def _khoa(self, ten: str) -> str:
        return self.findChild(QLineEdit, ten).text().strip()

    def _thieu(self, can: list[tuple[QWidget, str]]) -> bool:
        """Tô đỏ các ô bắt buộc còn trống. Trả True nếu thiếu."""
        thieu = []
        for o, ten in can:
            rong = not (o.currentText() if isinstance(o, QComboBox) else o.text()).strip()
            o.setStyleSheet(_VIEN_DO if rong else "")
            if rong:
                thieu.append(ten)
                if isinstance(o, QComboBox) and o.lineEdit():
                    o.lineEdit().textChanged.connect(lambda _=None, o=o: o.setStyleSheet(""))
        if thieu:
            self.trang_thai_nghe.setText(f"<span style='color:#c33'>Chưa nhập: {', '.join(thieu)} (ô tô đỏ).</span>")
        return bool(thieu)

    def _o_bat_buoc(self, nha: str) -> list[tuple[QWidget, str]]:
        k = lambda ten: self.findChild(QLineEdit, ten)  # noqa: E731
        if nha == "vbee":
            return [(self.vb_giong, "Giọng Vbee"), (k("VBEE_APP_ID"), "App ID Vbee"), (k("VBEE_TOKEN"), "Token Vbee")]
        if nha == "ai33":
            return [(k("AI33_API_KEY"), "API key ai33"), (self.a_giong, "Giọng ai33")]
        return [(k("ELEVENLABS_API_KEY"), "API key ElevenLabs"), (self.e_giong, "Voice ID ElevenLabs")]

    # ---------------------------------------------------------- hành động
    def _lay_model(self):
        from ..util import http_json
        try:
            h = {"Authorization": f"Bearer {self._khoa('NINE_ROUTER_API_KEY')}"} if self._khoa("NINE_ROUTER_API_KEY") else {}
            kq = http_json(self.r_url.text().rstrip("/") + "/models", headers=h, timeout=8, ten="9Router")
            ds = sorted({m.get("id") for m in (kq.get("data") or []) if isinstance(m, dict) and m.get("id")})
            if not ds:
                raise RuntimeError("9Router không trả danh sách model")
            cu = self.r_model.currentText()
            self.r_model.clear(); self.r_model.addItems(ds); self.r_model.setCurrentText(cu or ds[0])
            QMessageBox.information(self, "9Router", f"Tìm thấy {len(ds)} model. Chọn trong ô Model.")
        except Exception as e:  # noqa: BLE001
            QMessageBox.warning(self, "Không lấy được model",
                                f"{e}\n\nKiểm tra 9Router đang chạy. Có thể gõ tên model trực tiếp vào ô.")

    def _lay_giong_ai33(self):
        if self._thieu([(self.findChild(QLineEdit, "AI33_API_KEY"), "API key ai33")]):
            return
        try:
            os.environ["AI33_API_KEY"] = self._khoa("AI33_API_KEY")
            from ..providers.tts import Ai33
            ds = Ai33(doc_cau_hinh()).danh_sach_giong(self.a_kho.currentData())
            if not ds:
                raise RuntimeError("kho này không có giọng tiếng Việt nào")
            cu = _ma_trong_o(self.a_giong)
            self.a_giong.clear()
            for v in ds:
                ten = " · ".join(x for x in (v.get("name"), v.get("gender"), v.get("locale")) if x)
                self.a_giong.addItem(ten or v.get("voice_id"), v.get("voice_id"))
                self.a_giong.setItemData(self.a_giong.count() - 1, v.get("voice_id"), Qt.ToolTipRole)
            _chon_ma(self.a_giong, cu if self.a_giong.findData(cu) >= 0 else "")
            self.trang_thai_nghe.setText(f"Tải được {len(ds)} giọng. Chọn một giọng rồi bấm Nghe thử.")
        except Exception as e:  # noqa: BLE001
            self.trang_thai_nghe.setText(f"<span style='color:#c33'>{self._loi_de_hieu(e)}</span>")

    def _ch_tam(self, nha: str) -> dict:
        """Cấu hình theo những gì đang nhập trên màn hình (chưa cần bấm Lưu)."""
        import copy
        ch = copy.deepcopy(doc_cau_hinh())
        g = ch.setdefault("giong", {})
        g["nha_cung_cap"] = nha
        g["toc_do"] = round(self.g_toc.value(), 2)
        g.setdefault("vbee", {})["voice_id"] = _ma_trong_o(self.vb_giong)
        g.setdefault("ai33", {}).update(voice_id=_ma_trong_o(self.a_giong), task_url=self.a_task.text().strip())
        g.setdefault("elevenlabs", {})["voice_id"] = self.e_giong.text().strip()
        for k in cai_dat.KHOA_APP:
            if self._khoa(k):
                os.environ[k] = self._khoa(k)
        return ch

    @staticmethod
    def _loi_de_hieu(e: Exception) -> str:
        from ..util import LoiHttp
        if isinstance(e, LoiHttp) and e.ma in (401, 403):
            return "Khóa không đúng hoặc đã hết hạn (nhà cung cấp từ chối). Kiểm tra lại khóa."
        if isinstance(e, LoiHttp) and e.ma == 402:
            return "Tài khoản hết tiền/hết lượt. Nạp thêm rồi thử lại."
        if isinstance(e, ConnectionError):
            return "Không kết nối được máy chủ. Kiểm tra mạng."
        return str(e)[:300]

    def _nghe_thu(self, nha: str):
        if self.viec and self.viec.isRunning():
            return
        if self._thieu(self._o_bat_buoc(nha)):
            return
        ch = self._ch_tam(nha)
        nut = self.findChild(QPushButton, f"nghe_{nha}")
        nut.setEnabled(False)
        self.trang_thai_nghe.setText("Đang tạo câu nghe thử… (vài giây)")
        cau = self.cau_nghe_thu

        def ham():
            from ..providers import TTS
            thu_muc = Path(tempfile.mkdtemp(prefix="whatif_nghe_"))
            return str(TTS[nha](ch, None).tao(cau, thu_muc / "nghe_thu"))

        def xong(ok: bool, kq: str):
            nut.setEnabled(True)
            self.viec = None
            if not ok:
                self.trang_thai_nghe.setText(f"<span style='color:#c33'>Không được: {kq}</span>")
                return
            self.trang_thai_nghe.setText("<span style='color:#287a3e'>Khóa và giọng dùng được. Đang phát câu nghe thử.</span>")
            if self.nguoi_phat:
                self.nguoi_phat.setSource(QUrl.fromLocalFile(kq))
                self.nguoi_phat.play()

        self.viec = Viec(ham, "Nghe thử", doi_loi=self._loi_de_hieu)
        self.viec.xong.connect(xong)
        self.viec.start()

    def _lay_model_anh(self):
        if self._model_anh_viec is not None:
            return
        from ..providers.nine_router_media import NineRouterMedia
        ch = {"hinh_video": {"9router": {"base_url": self.a_url.text().strip()}}}
        try:
            provider = NineRouterMedia(ch)
        except LoiCauHinh as e:
            self.a_trang_thai.setText(str(e))
            return
        key = self._khoa("NINE_ROUTER_API_KEY")
        provider._headers = lambda: {"Authorization": "Bearer " + key} if key else {}
        self.n_model_anh.setEnabled(False)
        self.a_trang_thai.setText("Đang lấy danh sách model ảnh…")
        worker = Viec(lambda: json.dumps(provider.danh_sach_model()), "Model ảnh")
        self._model_anh_viec = worker
        def xong(ok, message):
            if ok:
                old = self.a_model.currentText()
                models = json.loads(message)
                self.a_model.clear(); self.a_model.addItems(models)
                self.a_model.setCurrentText(old)
                self.a_trang_thai.setText(f"Có {len(models)} model ảnh. Ông chọn model muốn dùng ở trên.")
            else:
                self.a_trang_thai.setText("Không lấy được model ảnh. Kiểm tra địa chỉ và API key 9Router.")
        def finished():
            self._model_anh_viec = None
            self.n_model_anh.setEnabled(True)
            worker.deleteLater()
        worker.xong.connect(xong); worker.finished.connect(finished); worker.start()

    def _net_ve_da_sua(self):
        ten = next((ten for ten, prompt in NET_VE.items() if prompt.strip() == self.a_style.toPlainText().strip()), "Tự mô tả")
        self.a_ten_phong_cach.setText("Đang chọn: " + ten + " · Mô tả nét vẽ (sửa được)")
        self.thu_vien_phong_cach.chon_prompt(self.a_style.toPlainText())

    def _cap_nhat_chuyen_khoa(self):
        self.n_chuyen_khoa_ap.setEnabled(bool(self._khoa("FAL_KEY")) and not self._khoa("APIMART_API_KEY")
                                         and self._fal_viec is None)

    def _chuyen_khoa_apimart(self):
        if self._fal_viec is not None or self._khoa("APIMART_API_KEY"):
            return
        key = self._khoa("FAL_KEY")
        if not key:
            return
        self.findChild(QLineEdit, "APIMART_API_KEY").setText(key)
        self.findChild(QLineEdit, "FAL_KEY").clear()
        self.ap_trang_thai.setText("Đã chuyển khóa sang APIMart trong cửa sổ này. Bấm Lưu để dùng.")

    def _kiem_fal(self):
        if self._fal_viec is not None:
            return
        from ..providers.fal_media import chuan_hoa_khoa_fal, kiem_tra_khoa_fal
        from .hinh_video import _ViecMedia
        o = self.findChild(QLineEdit, "FAL_KEY")
        try:
            key = chuan_hoa_khoa_fal(o.text())
        except LoiCauHinh as e:
            self.fal_trang_thai.setText(str(e)); return
        o.setText(key); o.setEnabled(False); self.n_kiem_fal.setEnabled(False)
        model = self.v_model.text()
        self.fal_trang_thai.setText("Đang kiểm tra khóa fal bằng yêu cầu chỉ đọc…")
        worker = _ViecMedia(lambda: kiem_tra_khoa_fal(key, model), self)
        self._fal_viec = worker
        self._cap_nhat_chuyen_khoa()
        def finished():
            self._fal_viec = None
            self._cap_nhat_chuyen_khoa()
            o.setEnabled(True); self.n_kiem_fal.setEnabled(True)
            self.fal_trang_thai.setText(worker.loi or str(worker.ket_qua))
            worker.deleteLater()
        worker.finished.connect(finished); worker.start()

    def _luu(self):
        if self._fal_viec is not None:
            self.fal_trang_thai.setText("Đợi kiểm tra khóa fal xong rồi Lưu.")
            return
        if self._model_anh_viec is not None or self.viec is not None:
            QMessageBox.information(self, "Đang xử lý", "Đợi lấy danh sách model hoặc nghe thử xong rồi lưu Cài đặt.")
            return
        nha = self.g_nha.currentData()
        if self.v_kieu.currentData() == "prompt" and self.v_nha.currentData() != "apimart":
            QMessageBox.warning(self, "Chọn nhà cung cấp", "Tạo trực tiếp từ prompt hiện dùng APIMart. Chọn APIMart hoặc cách tạo từ ảnh.")
            return
        if self.v_am_thanh.currentData() == "ai" and self.v_nha.currentData() != "apimart":
            QMessageBox.warning(self, "Chọn nhà cung cấp", "AI tạo giọng cùng video hiện dùng APIMart. Chọn APIMart hoặc Ghép giọng riêng.")
            return
        try:
            cai_dat.sua_toml("phan_tich.9router", "base_url", self.r_url.text().strip())
            cai_dat.sua_toml("phan_tich.9router", "model", self.r_model.currentText().strip())
            cai_dat.sua_toml("phan_tich.9router", "ep_tra_json", self.r_json.isChecked())
            cai_dat.sua_toml("phan_tich", "nha_cung_cap", "9router")
            cai_dat.sua_toml("giong", "nha_cung_cap", nha)
            cai_dat.sua_toml("giong", "toc_do", round(self.g_toc.value(), 2))
            cai_dat.sua_toml("giong.vbee", "voice_id", _ma_trong_o(self.vb_giong))
            cai_dat.sua_toml("giong.ai33", "voice_id", _ma_trong_o(self.a_giong))
            cai_dat.sua_toml("giong.ai33", "task_url", self.a_task.text().strip())
            cai_dat.sua_toml("giong.elevenlabs", "voice_id", self.e_giong.text().strip())
            cai_dat.sua_toml("hinh_video", "nha_cung_cap", self.a_nha.currentData())
            cai_dat.sua_toml("hinh_video", "phong_cach", self.a_style.toPlainText().strip())
            cai_dat.sua_toml("hinh_video.9router", "base_url", self.a_url.text().strip())
            cai_dat.sua_toml("hinh_video.9router", "model", self.a_model.currentText().strip())
            cai_dat.sua_toml("hinh_video.9router", "size", self.a_size.currentText().strip())
            cai_dat.sua_toml("hinh_video.9router", "gia_moi_anh_usd", self.a_gia.value())
            cai_dat.sua_toml("hinh_video.fal", "model", self.fa_model.text())
            cai_dat.sua_toml("hinh_video.fal", "model_tham_chieu", self.fa_ref_model.text())
            cai_dat.sua_toml("hinh_video.fal", "gia_moi_mp_usd", self.fa_gia.value())
            cai_dat.sua_toml("hinh_video", "video_model", self.v_model.text())
            cai_dat.sua_toml("hinh_video", "video_do_phan_giai", self.v_res.currentText())
            cai_dat.sua_toml("hinh_video", "gia_video_moi_giay_usd", self.v_gia.value())
            cai_dat.sua_toml("hinh_video", "video_nha_cung_cap", self.v_nha.currentData())
            cai_dat.sua_toml("hinh_video", "video_dau_vao", self.v_kieu.currentData())
            cai_dat.sua_toml("hinh_video", "video_am_thanh", self.v_am_thanh.currentData())
            cai_dat.sua_toml("hinh_video.apimart", "model", self.ap_model.text())
            cai_dat.sua_toml("hinh_video.apimart", "resolution", self.ap_res.currentText())
            cai_dat.sua_toml("hinh_video.apimart", "gia_moi_giay_usd", self.ap_gia.value())
            cai_dat.sua_toml("chung", "ngan_sach_moi_video_usd", round(self.ngan_sach.value(), 2))
            cai_dat.ghi_khoa({k: self._khoa(k) for k in cai_dat.KHOA_APP})
            doc_cau_hinh()  # kiểm tra file vẫn đọc được
        except Exception as e:  # noqa: BLE001
            QMessageBox.critical(self, "Lưu lỗi", str(e))
            return
        self.accept()

    def reject(self):
        if self._fal_viec is not None:
            self.fal_trang_thai.setText("Đợi kiểm tra khóa fal xong rồi đóng Cài đặt.")
            return
        if self._model_anh_viec is not None:
            self.a_trang_thai.setText("Đợi lấy danh sách model xong rồi đóng Cài đặt.")
            return
        if self.viec and self.viec.isRunning():
            self.trang_thai_nghe.setText("Đợi tạo câu nghe thử xong rồi đóng Cài đặt.")
            return
        super().reject()


# ======================================================================
#  CỬA SỔ CHÍNH
# ======================================================================
COT = ["Cảnh", "Đoạn", "Hạng", "Lời đọc (bấm đúp để sửa)", "Nhân vật / đạo cụ", "Giây", "Giọng", "Ảnh", "Video",
       "Prompt ảnh", "Prompt video"]


class CuaSoChinh(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"WhatIfTools {__version__} — dựng video từ kịch bản")
        self.resize(1360, 820)
        self.da: DuAn | None = None
        self.viec: Viec | None = None
        self._dang_nap = False
        self._hang_phat = []
        self._vi_tri_phat = -1
        self._canh_dang_phat = ""
        self._dang_tao_giong = False
        self._tong_giong = self._giong_xong = self._giong_loi = 0

        self.cau_noi = CauNoiNhatKy()
        self.cau_noi.dong_moi.connect(self._them_nhat_ky)
        DuAn.nguoi_nghe.append(self.cau_noi.dong_moi.emit)

        # thanh công cụ
        tb = QToolBar(); tb.setMovable(False); self.addToolBar(tb)
        self.thanh_cong_cu = tb
        for chu, ham in (("＋ Dự án mới", self._tao_du_an), ("⚙ Cài đặt", self._cai_dat),
                         ("▶ Start 9Router", self._start_9router),
                         ("Kiểm tra 9Router", self._kiem_9router)):
            a = QAction(chu, self); a.triggered.connect(ham); tb.addAction(a)
            if ham == self._start_9router:
                self.a_start_9router = a
                a.setToolTip("Khởi động 9Router trên máy này. Nếu đã chạy thì giữ nguyên; không gọi AI.")
        tb.addSeparator()
        self.che_do_thu = QCheckBox("Chế độ thử (không gọi AI, không tốn tiền)")
        tb.addWidget(self.che_do_thu)

        # cột trái: danh sách dự án
        trai = QWidget(); lt = QVBoxLayout(trai); lt.setContentsMargins(6, 6, 6, 6)
        lt.addWidget(QLabel("<b>Dự án</b>"))
        self.ds_du_an = QListWidget()
        self.ds_du_an.currentItemChanged.connect(lambda cur, _: self._mo_du_an(cur.text() if cur else None))
        lt.addWidget(self.ds_du_an, 1)
        nut = QPushButton("Mở thư mục dự án"); nut.clicked.connect(self._mo_thu_muc); lt.addWidget(nut)

        # bên phải
        phai = QWidget(); lp = QVBoxLayout(phai); lp.setContentsMargins(6, 6, 6, 6)
        self.tieu_de = QLabel("Chọn hoặc tạo một dự án")
        f = QFont(); f.setPointSize(13); f.setBold(True); self.tieu_de.setFont(f)
        lp.addWidget(self.tieu_de)
        self.tom_tat = QLabel(""); self.tom_tat.setStyleSheet("color:#555")
        lp.addWidget(self.tom_tat)

        hang = QHBoxLayout()
        self.n_phan_tich = QPushButton("① Phân tích toàn truyện"); self.n_phan_tich.clicked.connect(lambda: self._phan_tich(False))
        self.n_phan_tich_lai = QPushButton("Phân tích lại từ đầu"); self.n_phan_tich_lai.clicked.connect(lambda: self._phan_tich(True))
        self.n_giong = QPushButton("② Tạo giọng (cảnh còn thiếu)"); self.n_giong.clicked.connect(lambda: self._giong(False))
        self.n_giong_chon = QPushButton("Tạo giọng cảnh đang chọn"); self.n_giong_chon.clicked.connect(lambda: self._giong(True))
        self.n_nghe = QPushButton("▶ Nghe cảnh đang chọn"); self.n_nghe.clicked.connect(self._nghe)
        self.n_dung = QPushButton("■ Dừng"); self.n_dung.clicked.connect(self._dung_nghe)
        for n in (self.n_phan_tich, self.n_phan_tich_lai, self.n_giong, self.n_giong_chon, self.n_nghe, self.n_dung):
            hang.addWidget(n)
        hang.addStretch(1)
        lp.addLayout(hang)
        hang_nghe = QHBoxLayout()
        self.n_nghe_full = QPushButton("▶ Phát toàn bộ giọng")
        self.n_nghe_full.clicked.connect(self._nghe_toan_bo)
        self.tinh_trang_nghe = QLabel("Nghe các cảnh nối tiếp theo thứ tự kịch bản.")
        self.tinh_trang_nghe.setWordWrap(True)
        hang_nghe.addWidget(self.n_nghe_full); hang_nghe.addWidget(self.tinh_trang_nghe, 1)
        lp.addLayout(hang_nghe)
        media_hang = QHBoxLayout()
        self.n_lam_canh = QPushButton("③ Ảnh / video cảnh đang chọn")
        self.n_lam_canh.clicked.connect(self._lam_canh)
        self.n_tham_chieu = QPushButton("Ảnh nhân vật / đạo cụ đang chọn")
        self.n_tham_chieu.clicked.connect(self._anh_tham_chieu)
        media_hang.addWidget(self.n_lam_canh); media_hang.addWidget(self.n_tham_chieu)
        self.huong_dan_media = QLabel("Làm từng bước · Duyệt ảnh trước khi tạo video")
        media_hang.addWidget(self.huong_dan_media); media_hang.addStretch(1)
        lp.addLayout(media_hang)
        self.tien_do = QProgressBar(); self.tien_do.setRange(0, 0); self.tien_do.setVisible(False)
        lp.addWidget(self.tien_do)

        self.tabs = QTabWidget()
        self.o_kich_ban = QPlainTextEdit(); self.o_kich_ban.setReadOnly(True)
        self.bang = QTableWidget(0, len(COT))
        self.bang.setHorizontalHeaderLabels(COT)
        self.bang.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.bang.verticalHeader().setVisible(False)
        self.bang.horizontalHeader().setSectionResizeMode(3, QHeaderView.Stretch)
        self.bang.setWordWrap(True)
        self.bang.itemChanged.connect(self._sua_loi_doc)
        self._kieu_sua_bang = self.bang.editTriggers()  # khóa sửa khi đang chạy việc nền, mở lại khi xong
        self.bang.cellDoubleClicked.connect(lambda r, c: c != 3 and self._lam_canh())
        self.trang_canh = QWidget()
        lc = QVBoxLayout(self.trang_canh); lc.setContentsMargins(0, 0, 0, 0)
        hien_prompt = QHBoxLayout()
        self.show_prompt_anh = QCheckBox("Show prompt ảnh")
        self.show_prompt_video = QCheckBox("Show prompt video")
        for checkbox in (self.show_prompt_anh, self.show_prompt_video):
            hien_prompt.addWidget(checkbox)
            checkbox.toggled.connect(self._hien_cot_prompt)
        goi_y = QLabel("Bấm đúp vào prompt để mở và chỉnh sửa.")
        goi_y.setStyleSheet("color:#555")
        hien_prompt.addWidget(goi_y); hien_prompt.addStretch(1)
        lc.addLayout(hien_prompt); lc.addWidget(self.bang, 1)
        self._hien_cot_prompt()
        from .thu_vien_anh import ThuVienAnh
        self.thu_vien_nv = ThuVienAnh()
        self.thu_vien_nv.dang_chay.connect(lambda _: self._cap_nhat_nut())
        self.thu_vien_nv.da_doi.connect(self._ve_lai)
        self.nhat_ky = QPlainTextEdit(); self.nhat_ky.setReadOnly(True)
        self.nhat_ky.setStyleSheet("font-family: Consolas, monospace;")
        self.tabs.addTab(self.o_kich_ban, "Kịch bản")
        self.tabs.addTab(self.trang_canh, "Cảnh")
        self.tabs.addTab(self.thu_vien_nv, "Nhân vật && đạo cụ")
        self.tabs.addTab(self.nhat_ky, "Nhật ký")
        lp.addWidget(self.tabs, 1)

        tach = QSplitter(); tach.addWidget(trai); tach.addWidget(phai); tach.setSizes([230, 1130])
        self.setCentralWidget(tach)

        self.nguoi_phat = None
        if QMediaPlayer is not None:
            self.nguoi_phat = QMediaPlayer(self)
            self._loa = QAudioOutput(self)
            self.nguoi_phat.setAudioOutput(self._loa)
            self.nguoi_phat.mediaStatusChanged.connect(self._trang_thai_phat)
            self.nguoi_phat.errorOccurred.connect(self._loi_phat)

        self._nap_ds_du_an()
        self._cap_nhat_nut()

    # ---------------------------------------------------------- tiện ích
    def _hien_cot_prompt(self):
        tu_prompt = self.da is not None and self.da.ch.get("hinh_video", {}).get("video_dau_vao") == "prompt"
        self.show_prompt_anh.setVisible(not tu_prompt)
        self.bang.setColumnHidden(7, tu_prompt)
        for col, checkbox in ((9, self.show_prompt_anh), (10, self.show_prompt_video)):
            self.bang.setColumnHidden(col, (col == 9 and tu_prompt) or not checkbox.isChecked())
            self.bang.setColumnWidth(col, 340)
        # Giữ lời đọc đủ rộng khi hai cột prompt cùng hiện; bảng có thể cuộn ngang.
        co_prompt = (self.show_prompt_anh.isChecked() and not tu_prompt) or self.show_prompt_video.isChecked()
        self.bang.horizontalHeader().setSectionResizeMode(3, QHeaderView.Interactive if co_prompt else QHeaderView.Stretch)
        if co_prompt: self.bang.setColumnWidth(3, 300)
        self.bang.resizeRowsToContents()

    def ch(self) -> dict:
        return doc_cau_hinh(mock=self.che_do_thu.isChecked())

    def _them_nhat_ky(self, dong: str):
        self.nhat_ky.appendPlainText(dong)
        self.statusBar().showMessage(dong.strip()[:160])
        if self._dang_tao_giong:
            bat_dau = re.search(r"Giọng đọc \([^)]*\): (\d+)/(\d+) cảnh cần tạo", dong)
            xong = re.search(r"✓ giọng \S+ \((\d+)/(\d+)\)", dong)
            if bat_dau:
                self._tong_giong = int(bat_dau[1])
            elif xong:
                self._giong_xong = int(xong[1])
            elif "✗ giọng " in dong:
                self._giong_loi += 1
            else:
                return
            self.tien_do.setRange(0, max(1, self._tong_giong))
            self.tien_do.setValue(self._giong_xong + self._giong_loi)
            self.tien_do.setFormat(f"Đã tạo {self._giong_xong}/{self._tong_giong} cảnh · lỗi {self._giong_loi} · %p% đã xử lý")

    def _bao_loi(self, tieu_de: str, noi_dung: str):
        QMessageBox.warning(self, tieu_de, noi_dung)

    def _cap_nhat_nut(self):
        media_ban = self.thu_vien_nv.viec is not None
        ban = (self.viec is not None and self.viec.isRunning()) or media_ban
        co_da = self.da is not None
        co_kh = co_da and self.da.co_ke_hoach()
        self.n_phan_tich.setEnabled(co_da and not ban)
        self.n_phan_tich_lai.setEnabled(bool(co_kh) and not ban)
        self.n_giong.setEnabled(bool(co_kh) and not ban)
        self.n_giong_chon.setEnabled(bool(co_kh) and not ban)
        self.n_lam_canh.setEnabled(bool(co_kh) and not ban)
        self.n_tham_chieu.setEnabled(bool(co_kh) and not ban)
        self.thu_vien_nv.setEnabled(not ban or media_ban)
        self.ds_du_an.setEnabled(not ban)
        self.a_start_9router.setEnabled(not ban)
        self.thanh_cong_cu.setEnabled(not media_ban)
        for i in range(self.tabs.count()):
            self.tabs.setTabEnabled(i, not media_ban or self.tabs.widget(i) is self.thu_vien_nv)
        self.n_nghe.setEnabled(bool(co_kh) and not ban and self.nguoi_phat is not None)
        self.n_nghe_full.setEnabled(bool(co_kh) and not ban and self.nguoi_phat is not None)
        self.n_dung.setEnabled(self.nguoi_phat is not None)
        self.tien_do.setVisible(ban)
        # Việc nền (phân tích, tạo giọng) giữ bản kế hoạch riêng và sẽ lưu đè lên ổ đĩa,
        # nên không cho sửa lời đọc lúc đó, tránh mất chỗ vừa sửa.
        self.bang.setEditTriggers(QAbstractItemView.NoEditTriggers if ban else self._kieu_sua_bang)

    def _chay(self, ten: str, ham, sau=None):
        if self.viec and self.viec.isRunning():
            return
        self._dung_nghe()
        self._dang_tao_giong = ten == "Tạo giọng"
        self._tong_giong = self._giong_xong = self._giong_loi = 0
        self.tien_do.setRange(0, 0)
        self.tien_do.setFormat("%p%")
        self.tabs.setCurrentWidget(self.nhat_ky)
        self.nhat_ky.appendPlainText(f"\n===== {ten} =====")
        self.viec = Viec(ham, ten)

        def xong(ok: bool, thong_diep: str):
            self.viec = None
            self._dang_tao_giong = False
            self._cap_nhat_nut()
            if ok:
                if thong_diep:
                    QMessageBox.information(self, ten, thong_diep)
            else:
                self.nhat_ky.appendPlainText(f"[!] {thong_diep}")
                self._bao_loi(ten, thong_diep)
            if sau:
                sau(ok)

        self.viec.xong.connect(xong)
        self.viec.start()
        self._cap_nhat_nut()

    # ---------------------------------------------------------- dự án
    def _nap_ds_du_an(self, chon: str | None = None):
        goc = thu_muc_goc_du_an()
        ds = sorted(p.name for p in goc.iterdir() if p.is_dir()) if goc.exists() else []
        self.ds_du_an.blockSignals(True)
        self.ds_du_an.clear()
        for t in ds:
            QListWidgetItem(t, self.ds_du_an)
        self.ds_du_an.blockSignals(False)
        if chon and chon in ds:
            self.ds_du_an.setCurrentRow(ds.index(chon))
        elif ds and self.ds_du_an.currentRow() < 0:
            self.ds_du_an.setCurrentRow(0)

    def _mo_du_an(self, ten: str | None):
        self._dung_nghe()
        if not ten:
            return
        try:
            self.da = DuAn(ten, self.ch())
        except Exception as e:  # noqa: BLE001
            self._bao_loi("Không mở được dự án", str(e)); return
        self.nhat_ky.setPlainText(self.da.nhat_ky_file.read_text(encoding="utf-8")
                                  if self.da.nhat_ky_file.exists() else "")
        self._ve_lai()

    def _ve_lai(self):
        da = self.da
        if da is None:
            return
        da = self.da = DuAn(da.ten, self.ch())  # nạp lại từ ổ đĩa
        from ..buoc.hinh_video import video_tu_prompt, video_giong_ai, prompt_video_day_du
        tu_prompt = video_tu_prompt(da)
        self.n_lam_canh.setText("③ Tạo video cảnh đang chọn" if tu_prompt else "③ Ảnh / video cảnh đang chọn")
        self.n_tham_chieu.setVisible(not tu_prompt)
        self.huong_dan_media.setText("Prompt và lời đọc → Tạo video có giọng" if video_giong_ai(da) and tu_prompt
                                    else "Duyệt ảnh → Tạo video có giọng" if video_giong_ai(da)
                                    else "Một prompt đầy đủ → Tạo video → Ghép giọng" if tu_prompt
                                    else "Làm từng bước · Duyệt ảnh trước khi tạo video")
        self.tieu_de.setText(f"Dự án: {da.ten}")
        # kịch bản
        doan = tach_doan(da.kich_ban.read_text(encoding="utf-8")) if da.kich_ban.exists() else []
        tk = thong_ke(doan)
        self.o_kich_ban.setPlainText("\n\n".join(f"── Đoạn {d['so']}: {d['tieu_de']}  ({len(d['van_ban'].split())} từ)\n"
                                                 f"{d['van_ban']}" for d in doan))
        tom = [f"Kịch bản: {tk['so_doan']} đoạn, {tk['so_tu']} từ (~{tk['uoc_tinh_phut']} phút)"]
        # cảnh
        self._dang_nap = True
        self.bang.setRowCount(0)
        self.thu_vien_nv.nap(da)
        if da.co_ke_hoach():
            kh = da.kh
            canh = kh["canh"]
            self.bang.setRowCount(len(canh))
            for i, c in enumerate(canh):
                from ..buoc.hinh_video import anh_da_duyet, ban_dang_chon, video_hop_le
                co_giong = bool(c.get("am_thanh")) and da.p(c["am_thanh"]).exists()
                anh = "Đã duyệt" if anh_da_duyet(da, "canh", c["id"]) else ("Chờ duyệt" if ban_dang_chon(da, "canh", c["id"]) else "—")
                video = "✓" if video_hop_le(da, c["id"]) else "—"
                gia_tri = [c["id"], str(c["doan"]), "hero" if c["hang"] == "hero" else "nền", c["loi_doc"],
                           ", ".join(c.get("nhan_vat", []) + c.get("dao_cu", [])),
                           f"{c['thoi_luong']:.1f}" if c.get("thoi_luong") else "", "✓" if co_giong else "—", anh, video,
                           c.get("keyframe_prompt") or "", prompt_video_day_du(da, c["id"]) if tu_prompt else c.get("motion_prompt") or ""]
                for j, v in enumerate(gia_tri):
                    o = QTableWidgetItem(v)
                    if j != 3:
                        o.setFlags(o.flags() & ~Qt.ItemIsEditable)
                    if j == 2 and v == "hero":
                        o.setForeground(QColor("#b5432f"))
                    if j == 6:
                        o.setTextAlignment(Qt.AlignCenter)
                    if j in (9, 10):
                        o.setToolTip(v or "Chưa có prompt. Bấm đúp để mở và nhập prompt.")
                        o.setTextAlignment(Qt.AlignLeft | Qt.AlignTop)
                    self.bang.setItem(i, j, o)
            self.bang.resizeColumnsToContents()
            self._hien_cot_prompt()
            co = [c for c in canh if c.get("thoi_luong")]
            tong = sum(c["thoi_luong"] for c in co)
            hero = sum(1 for c in canh if c["hang"] == "hero")
            tom.append(f"{len(canh)} cảnh ({hero} hero) · {len(kh['nhan_vat'])} nhân vật · {len(kh['dao_cu'])} đạo cụ")
            tom.append(f"Giọng: {len(co)}/{len(canh)} cảnh · {int(tong // 60)}:{int(tong % 60):02d}")
        else:
            tom.append("Chưa phân tích — bấm ① Phân tích toàn truyện")
        tran = da.ch.get("chung", {}).get("ngan_sach_moi_video_usd")
        tom.append(f"Chi phí: {da.tong_chi_phi():.2f} / {tran} USD")
        self.tom_tat.setText("   |   ".join(tom))
        self._dang_nap = False
        self._cap_nhat_nut()

    def _tao_du_an(self):
        hop = HopTaoDuAn(self)
        if hop.exec() != QDialog.Accepted:
            return
        try:
            da = DuAn.tao(hop.ten.text().strip(), hop.nguon_kich_ban(), self.ch())
        except Exception as e:  # noqa: BLE001
            self._bao_loi("Không tạo được dự án", str(e)); return
        self._nap_ds_du_an(chon=da.ten)
        self.tabs.setCurrentWidget(self.o_kich_ban)

    def _mo_thu_muc(self):
        p = self.da.thu_muc if self.da else thu_muc_goc_du_an()
        p.mkdir(parents=True, exist_ok=True)
        if sys.platform.startswith("win"):
            os.startfile(str(p))  # noqa: S606
        else:
            subprocess.Popen(["xdg-open", str(p)])

    # ---------------------------------------------------------- hành động
    def _cai_dat(self):
        cau = None
        if self.da and self.da.co_ke_hoach() and self.da.kh["canh"]:
            ids = self._id_dang_chon()
            c = next((x for x in self.da.kh["canh"] if ids and x["id"] == ids[0]), self.da.kh["canh"][0])
            cau = c["loi_doc"]
        if HopCaiDat(self, cau_nghe_thu=cau).exec() == QDialog.Accepted:
            self.statusBar().showMessage("Đã lưu cài đặt.", 5000)
            self._ve_lai()

    def _start_9router(self):
        def ham():
            from ..router_runtime import start_local_router
            r = doc_cau_hinh().get("phan_tich", {}).get("9router", {})
            return start_local_router(str(r.get("base_url") or "http://localhost:20128/v1").strip())
        self._chay("Start 9Router", ham)

    def _kiem_9router(self):
        def ham():
            from ..providers.llm import NineRouter
            r = NineRouter(doc_cau_hinh())
            kq = r.kiem_tra()
            tra_loi = r.hoi('Trả về đúng JSON {"ok": true}')
            return f"{kq}\n\nGửi thử 1 câu, 9Router trả lời:\n{tra_loi[:300]}"
        self._chay("Kiểm tra 9Router", ham)

    def _phan_tich(self, lam_lai: bool):
        if not self.da:
            return
        if lam_lai and QMessageBox.question(
                self, "Phân tích lại từ đầu",
                "Phân tích toàn truyện và thay kế hoạch hiện tại?\n"
                "Chỉ thay khi kết quả đầy đủ, có bản sao kế hoạch cũ.\n"
                "Ảnh và giọng cũ vẫn còn trên ổ đĩa nhưng có thể không còn khớp mã cảnh mới."
        ) != QMessageBox.Yes:
            return
        da = DuAn(self.da.ten, self.ch())
        from ..buoc.phan_tich import phan_tich

        def ham():
            kh = phan_tich(da, lam_lai=lam_lai)
            return f"Xong: {len(kh['canh'])} cảnh, {len(kh['nhan_vat'])} nhân vật, {len(kh['dao_cu'])} đạo cụ."
        self._chay("Phân tích toàn truyện", ham, sau=lambda ok: (self._ve_lai(), self.tabs.setCurrentWidget(self.trang_canh)))

    def _id_dang_chon(self) -> list[str]:
        hang = sorted({i.row() for i in self.bang.selectedIndexes()})
        return [self.bang.item(r, 0).text() for r in hang if self.bang.item(r, 0)]

    def _lam_canh(self):
        if not self.da or (self.viec and self.viec.isRunning()):
            return
        ids = self._id_dang_chon()
        if len(ids) != 1:
            self._bao_loi("Chọn một cảnh", "Chọn đúng một dòng trong tab Cảnh để làm ảnh/video.")
            return
        from .hinh_video import HopHinhVideo
        self._dung_nghe()
        HopHinhVideo(self, DuAn(self.da.ten, self.ch()), "canh", ids[0]).exec()
        self._ve_lai()

    def _anh_tham_chieu(self):
        if not self.da or (self.viec and self.viec.isRunning()):
            return
        chon = self.thu_vien_nv.dang_chon()
        if not chon:
            self.tabs.setCurrentWidget(self.thu_vien_nv)
            self.statusBar().showMessage("Chọn một nhân vật hoặc đạo cụ, rồi bấm Ảnh nhân vật / đạo cụ.", 7000)
            return
        self._dung_nghe()
        self.tabs.setCurrentWidget(self.thu_vien_nv)
        self.thu_vien_nv.mo_ta.setFocus()

    def _giong(self, chi_chon: bool):
        if not self.da:
            return
        chi = self._id_dang_chon() if chi_chon else None
        if chi_chon and not chi:
            self._bao_loi("Chưa chọn cảnh", "Chọn một hoặc nhiều dòng trong tab Cảnh trước."); return
        if chi_chon:  # tạo lại kể cả cảnh đã có giọng
            for c in self.da.kh["canh"]:
                if c["id"] in chi:
                    c["am_thanh_ky"] = None
            self.da.luu()
        da = DuAn(self.da.ten, self.ch())
        from ..buoc.giong import giong

        def ham():
            loi = giong(da, chi=chi)
            return "" if not loi else f"{loi} cảnh bị lỗi, xem tab Nhật ký. Bấm lại để làm tiếp."
        self._chay("Tạo giọng", ham, sau=lambda ok: (self._ve_lai(), self.tabs.setCurrentWidget(self.trang_canh)))

    def _sua_loi_doc(self, o: QTableWidgetItem):
        if self._dang_nap or o.column() != 3 or not self.da or not self.da.co_ke_hoach():
            return
        cid = self.bang.item(o.row(), 0).text()
        if self.viec and self.viec.isRunning():  # chốt chặn thứ hai: đang chạy thì trả lại lời cũ
            cu = next((c["loi_doc"] for c in self.da.kh["canh"] if c["id"] == cid), None)
            if cu is not None and o.text() != cu:
                self._dang_nap = True
                o.setText(cu)
                self._dang_nap = False
            self.statusBar().showMessage("Đang chạy việc khác. Đợi xong rồi mới sửa lời đọc.", 6000)
            return
        moi = o.text().strip()
        for c in self.da.kh["canh"]:
            if c["id"] == cid and c["loi_doc"] != moi and moi:
                c["loi_doc"] = moi
                self.da.luu()
                self.bang.item(o.row(), 6).setText("—")
                from ..buoc.hinh_video import video_giong_ai, video_tu_prompt, prompt_video_day_du
                if video_giong_ai(self.da):
                    if video_tu_prompt(self.da):
                        prompt = prompt_video_day_du(self.da, cid)
                        self.bang.item(o.row(), 10).setText(prompt)
                        self.bang.item(o.row(), 10).setToolTip(prompt)
                    self.bang.item(o.row(), 8).setText("—")
                    self.statusBar().showMessage(f"Đã sửa lời {cid}. Lượt tạo video tiếp theo sẽ gửi lời đọc mới cho AI.", 8000)
                else:
                    self.statusBar().showMessage(f"Đã sửa lời {cid}. Bấm ② Tạo giọng để đọc lại cảnh này.", 8000)

    def _nghe(self):
        if not self.nguoi_phat or not self.da or not self.da.co_ke_hoach():
            return
        if (self.viec and self.viec.isRunning()) or self.thu_vien_nv.viec is not None:
            return
        ids = self._id_dang_chon()
        if not ids:
            return
        c = next((x for x in self.da.kh["canh"] if x["id"] == ids[0]), None)
        if not c or not c.get("am_thanh") or not self.da.p(c["am_thanh"]).exists():
            self.statusBar().showMessage(f"{ids[0]} chưa có giọng.", 5000); return
        self._dung_nghe()
        self._canh_dang_phat = c["id"]
        self.tinh_trang_nghe.setText(f"Đang phát {c['id']}: {c['loi_doc'][:100]}")
        self.nguoi_phat.setSource(QUrl.fromLocalFile(str(self.da.p(c["am_thanh"]))))
        self.nguoi_phat.play()
        self.statusBar().showMessage(f"Đang phát {ids[0]}: {c['loi_doc'][:100]}")

    def _nghe_toan_bo(self):
        if not self.nguoi_phat or not self.da or not self.da.co_ke_hoach():
            return
        self._dung_nghe()
        # Nạp lại danh sách file đã tạo; nghe không tạo giọng mới hay gọi API.
        da = DuAn(self.da.ten, self.ch())
        canh = da.kh.get("canh", [])
        if not canh:
            self.tinh_trang_nghe.setText("Dự án chưa có cảnh để phát."); return
        thieu, hang = [], []
        for c in canh:
            p = da.p(c["am_thanh"]).resolve() if c.get("am_thanh") else None
            if p is None or not p.is_relative_to(da.thu_muc.resolve()) or not p.is_file():
                thieu.append(c["id"])
            else:
                hang.append((c["id"], p, c.get("loi_doc", "")))
        if thieu:
            self.tinh_trang_nghe.setText(f"Chưa phát đầy đủ được: {len(thieu)} cảnh thiếu file giọng.")
            self._bao_loi("Thiếu giọng để phát đầy đủ", "Các cảnh thiếu giọng: " + ", ".join(thieu) +
                          "\nTạo giọng cho các cảnh này rồi bấm Phát toàn bộ giọng.")
            return
        self._hang_phat = hang
        self._phat_canh_tiep()

    def _phat_canh_tiep(self):
        self._vi_tri_phat += 1
        if self._vi_tri_phat >= len(self._hang_phat):
            tong = len(self._hang_phat)
            self._dung_nghe()
            self.tinh_trang_nghe.setText(f"Đã nghe hết {tong} cảnh.")
            return
        ma, p, loi = self._hang_phat[self._vi_tri_phat]
        self._canh_dang_phat = ma
        if not p.is_file():
            self._loi_phat(None, "File giọng không còn tồn tại."); return
        self.tinh_trang_nghe.setText(f"Đang phát {self._vi_tri_phat + 1}/{len(self._hang_phat)} · {ma}: {loi[:100]}")
        self.nguoi_phat.setSource(QUrl.fromLocalFile(str(p)))
        if self._canh_dang_phat == ma:
            self.nguoi_phat.play()

    def _trang_thai_phat(self, trang_thai):
        if trang_thai != QMediaPlayer.EndOfMedia or not self._canh_dang_phat:
            return
        if self._hang_phat:
            self._phat_canh_tiep()
        else:
            ma = self._canh_dang_phat
            self._canh_dang_phat = ""
            self.tinh_trang_nghe.setText(f"Đã phát xong {ma}.")

    def _loi_phat(self, loi, mo_ta=""):
        if not self._canh_dang_phat:
            return
        ma = self._canh_dang_phat
        self._dung_nghe()
        self.tinh_trang_nghe.setText(f"Dừng tại {ma}: không phát được giọng. {mo_ta}")

    def _dung_nghe(self):
        self._hang_phat = []
        self._vi_tri_phat = -1
        self._canh_dang_phat = ""
        if self.nguoi_phat:
            self.nguoi_phat.stop()
            # stop() vẫn giữ nguồn mở trên Windows, khiến tạo lại WAV bị WinError 5.
            self.nguoi_phat.setSource(QUrl())
        self.tinh_trang_nghe.setText("Đã dừng phát.")

    def closeEvent(self, e):
        if self.thu_vien_nv.viec is not None:
            self.statusBar().showMessage("Đang xử lý ảnh. Đợi hoàn thành rồi đóng app.")
            e.ignore(); return
        if self.viec and self.viec.isRunning():
            if QMessageBox.question(self, "Đang chạy", "Đang có việc chạy. Vẫn thoát? (Lần sau bấm lại để làm tiếp.)") \
                    != QMessageBox.Yes:
                e.ignore(); return
            self.viec.terminate()
        if self.cau_noi.dong_moi.emit in DuAn.nguoi_nghe:
            DuAn.nguoi_nghe.remove(self.cau_noi.dong_moi.emit)
        self._dung_nghe()
        e.accept()


def chay() -> int:
    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName("WhatIfTools")
    w = CuaSoChinh()
    w.show()
    return app.exec()
