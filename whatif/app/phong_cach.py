"""Thư viện phong cách bằng ảnh có sẵn; mở/chọn không gọi AI."""
from __future__ import annotations

import unicodedata

from PySide6.QtCore import QEvent, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QImageReader, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import (QComboBox, QDialog, QGridLayout, QHBoxLayout, QLabel,
                               QLineEdit, QPushButton, QScrollArea, QToolButton,
                               QVBoxLayout, QWidget)

from ..phong_cach import PHONG_CACH


def _tim_chu(chu):
    return "".join(c for c in unicodedata.normalize("NFD", chu.casefold().replace("đ", "d"))
                   if not unicodedata.combining(c))


class ThePhongCach(QPushButton):
    xem_lon = Signal(str)

    def __init__(self, ma, muc, cha=None):
        super().__init__(cha)
        self.ma, self.muc = ma, muc
        self.setCheckable(True)
        self.setFixedSize(178, 156)
        self.setCursor(Qt.PointingHandCursor)
        self.setAccessibleName(muc["ten"])
        self.setToolTip(muc["ten"] + "\n" + muc["prompt"])
        # Chỉ giữ thumbnail trong bộ nhớ, không nạp 60 ảnh lớn khi mở Cài đặt.
        reader = QImageReader(str(muc["anh"]))
        size = reader.size()
        if size.isValid(): reader.setScaledSize(size.scaled(QSize(336, 190), Qt.KeepAspectRatio))
        self.anh = QPixmap.fromImage(reader.read())
        self.n_xem = QToolButton(self)
        self.n_xem.setText("↗"); self.n_xem.setGeometry(142, 10, 26, 26)
        self.n_xem.setAccessibleName("Xem ảnh lớn: " + muc["ten"])
        self.n_xem.setToolTip("Xem ảnh mẫu lớn")
        self.n_xem.setCursor(Qt.PointingHandCursor)
        self.n_xem.setStyleSheet("QToolButton {background:#343941; color:white; border:0; border-radius:5px; font-size:18px;} QToolButton:hover {background:#646c78;}")
        self.n_xem.clicked.connect(lambda: self.xem_lon.emit(ma))

    def paintEvent(self, event):
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing)
        p.setBrush(QColor("#272c35" if self.underMouse() else "#1e222b"))
        p.setPen(QPen(QColor("#efa74b" if self.isChecked() else "#637187" if self.hasFocus() else "#343b48"), 2 if self.isChecked() else 1))
        p.drawRoundedRect(QRectF(1, 1, self.width() - 2, self.height() - 2), 10, 10)
        frame = QRectF(7, 7, 164, 92)
        p.save()
        clip = QPainterPath(); clip.addRoundedRect(frame, 6, 6); p.setClipPath(clip)
        if self.anh.isNull():
            p.fillRect(frame, QColor("#353d48")); p.setPen(QColor("#d4dae4"))
            p.drawText(frame, Qt.AlignCenter, "Chưa có ảnh mẫu")
        else:
            scaled = self.anh.scaled(frame.size().toSize(), Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
            p.drawPixmap(int(frame.x() + (frame.width() - scaled.width()) / 2),
                         int(frame.y() + (frame.height() - scaled.height()) / 2), scaled)
        p.restore()
        font = QFont(self.font()); font.setPointSize(9); font.setBold(True); p.setFont(font)
        p.setPen(QColor("#f3f4f7"))
        p.drawText(QRectF(8, 105, 162, 44), Qt.AlignLeft | Qt.AlignTop | Qt.TextWordWrap, self.muc["ten"])
        p.end()


class HopXemPhongCach(QDialog):
    def __init__(self, ma, cha=None):
        super().__init__(cha)
        muc = PHONG_CACH[ma]
        self.setWindowTitle(muc["ten"])
        self.resize(900, 660)
        self.anh_goc = QPixmap(str(muc["anh"]))
        layout = QVBoxLayout(self)
        self.anh = QLabel(); self.anh.setMinimumSize(360, 200); self.anh.setAlignment(Qt.AlignCenter)
        self.anh.setStyleSheet("background:#171a20; border-radius:8px;")
        layout.addWidget(self.anh, 1)
        mo_ta = QLabel(muc["prompt"]); mo_ta.setWordWrap(True); mo_ta.setTextFormat(Qt.PlainText)
        layout.addWidget(mo_ta)
        chu_thich = QLabel("Ảnh minh họa nét vẽ; nhân vật và bối cảnh được tạo theo truyện của ông.")
        chu_thich.setWordWrap(True); layout.addWidget(chu_thich)
        nuts = QHBoxLayout(); nuts.addStretch()
        dong = QPushButton("Đóng"); dong.clicked.connect(self.reject)
        self.n_chon = QPushButton("Dùng phong cách này"); self.n_chon.clicked.connect(self.accept)
        nuts.addWidget(dong); nuts.addWidget(self.n_chon); layout.addLayout(nuts)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.anh_goc.isNull(): self.anh.setText("Không tìm thấy ảnh mẫu.")
        else: self.anh.setPixmap(self.anh_goc.scaled(self.anh.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation))


class ThuVienPhongCach(QWidget):
    da_chon = Signal(str)  # prompt, chỉ là lựa chọn nháp trong Cài đặt

    def __init__(self, prompt="", cha=None):
        super().__init__(cha)
        self.ma_chon = None
        self._so_cot = 0
        self.the = {}
        self.nhom = {}
        tong = QVBoxLayout(self); tong.setContentsMargins(0, 0, 0, 0)
        loc = QHBoxLayout()
        self.tim = QLineEdit(); self.tim.setPlaceholderText("Tìm phong cách, ví dụ: người que, màu nước…")
        self.loc_nhom = QComboBox(); self.loc_nhom.addItem("Tất cả nhóm", "")
        for nhom in dict.fromkeys(m["nhom"] for m in PHONG_CACH.values()): self.loc_nhom.addItem(nhom, nhom)
        loc.addWidget(self.tim, 1); loc.addWidget(self.loc_nhom); tong.addLayout(loc)
        self.cuon = QScrollArea(); self.cuon.setWidgetResizable(True)
        self.cuon.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.cuon.setMinimumHeight(210)
        self.cuon.setStyleSheet("QScrollArea {border:0; background:#15181e;} QScrollBar:vertical {width:12px;}")
        self.khung = QWidget(); self.khung.setObjectName("khungPhongCach")
        self.khung.setStyleSheet("QWidget#khungPhongCach {background:#15181e;} QLabel {color:#aeb8c8;}")
        self.noi_dung = QVBoxLayout(self.khung); self.noi_dung.setContentsMargins(12, 12, 12, 12)
        self.noi_dung.setSpacing(14)
        for ma, muc in PHONG_CACH.items():
            nhom = muc["nhom"]
            if nhom not in self.nhom:
                section = QWidget(); l = QVBoxLayout(section); l.setContentsMargins(0, 0, 0, 0)
                ten = QLabel(nhom.upper()); ten.setStyleSheet("font-weight:600;"); l.addWidget(ten)
                grid = QGridLayout(); grid.setSpacing(8); grid.setAlignment(Qt.AlignLeft | Qt.AlignTop); l.addLayout(grid)
                self.nhom[nhom] = (section, grid)
                self.noi_dung.addWidget(section)
            card = ThePhongCach(ma, muc)
            card.clicked.connect(lambda checked=False, key=ma: self._chon(key))
            card.xem_lon.connect(self._xem_lon)
            self.the[ma] = card
            # Parent ngay để thẻ chưa hiển thị không thành cửa sổ rời.
            card.setParent(self.nhom[nhom][0])
        self.trong = QLabel("Không tìm thấy phong cách. Thử từ khóa hoặc nhóm khác.")
        self.trong.setWordWrap(True); self.noi_dung.addWidget(self.trong)
        self.noi_dung.addStretch()
        self.cuon.setWidget(self.khung); tong.addWidget(self.cuon, 1)
        self.cuon.viewport().installEventFilter(self)
        self.tim.textChanged.connect(self._loc)
        self.loc_nhom.currentIndexChanged.connect(self._loc)
        self.chon_prompt(prompt)
        self._loc()

    def chon_prompt(self, prompt):
        """Đồng bộ khi sửa mô tả; không phát signal hay tự thay nội dung."""
        self.ma_chon = next((ma for ma, muc in PHONG_CACH.items() if muc["prompt"].strip() == prompt.strip()), None)
        for ma, card in self.the.items(): card.setChecked(ma == self.ma_chon)

    def _chon(self, ma):
        self.chon_prompt(PHONG_CACH[ma]["prompt"])
        self.da_chon.emit(PHONG_CACH[ma]["prompt"])

    def _xem_lon(self, ma):
        hop = HopXemPhongCach(ma, self)
        if hop.exec() == QDialog.Accepted: self._chon(ma)
        hop.deleteLater()

    def _loc(self):
        tu = _tim_chu(self.tim.text().strip())
        nhom_loc = self.loc_nhom.currentData()
        so_cot = max(1, (self.cuon.viewport().width() - 24 + 8) // 186)
        self._so_cot = so_cot
        tong = 0
        for nhom, (section, grid) in self.nhom.items():
            while grid.count(): grid.takeAt(0)
            hien = [ma for ma, muc in PHONG_CACH.items()
                    if muc["nhom"] == nhom and (not nhom_loc or nhom == nhom_loc)
                    and tu in _tim_chu(muc["ten"] + " " + nhom)]
            for ma, card in self.the.items():
                if card.muc["nhom"] == nhom: card.setVisible(ma in hien)
            for i, ma in enumerate(hien): grid.addWidget(self.the[ma], i // so_cot, i % so_cot)
            section.setVisible(bool(hien)); tong += len(hien)
        self.trong.setVisible(tong == 0)

    def eventFilter(self, watched, event):
        if watched is self.cuon.viewport() and event.type() == QEvent.Resize:
            so_cot = max(1, (event.size().width() - 24 + 8) // 186)
            if so_cot != self._so_cot: self._loc()
        return super().eventFilter(watched, event)
