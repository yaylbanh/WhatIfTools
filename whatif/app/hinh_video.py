"""Làm ảnh tham chiếu, khung hình và clip của từng cảnh bằng thao tác riêng."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, QThread, QUrl
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (QComboBox, QDialog, QFileDialog, QFormLayout, QGroupBox,
                               QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QMessageBox,
                               QPlainTextEdit, QProgressBar, QPushButton, QScrollArea, QSpinBox, QSplitter,
                               QTabWidget, QVBoxLayout, QWidget)

from ..buoc import hinh_video as media
from ..config import LoiCauHinh
from ..project import DuAn
from ..providers.fal_media import lay_media

try:
    from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
    from PySide6.QtMultimediaWidgets import QVideoWidget
except ImportError:  # pragma: no cover
    QMediaPlayer = QVideoWidget = None


class _ViecMedia(QThread):
    """Giữ kết quả tới signal finished; không giải phóng QThread đang chạy."""

    def __init__(self, ham, cha):
        super().__init__(cha)
        self.ham, self.ket_qua, self.loi = ham, None, ""

    def run(self):
        try:
            self.ket_qua = self.ham()
        except Exception as e:  # noqa: BLE001 - báo lỗi ngay trong hộp thoại
            self.loi = str(e)


class HopHinhVideo(QDialog):
    def __init__(self, cha, da: DuAn, loai: str, ma: str):
        super().__init__(cha)
        self.da, self.loai, self.ma = da, loai, ma
        self.la_canh = loai == "canh"
        self.tu_prompt = self.la_canh and media.video_tu_prompt(da)
        self.giong_ai = self.la_canh and media.video_giong_ai(da)
        self.viec: _ViecMedia | None = None
        self._dang_nap = False
        self._anh_goc = QPixmap()
        muc = media.tim_muc(da, loai, ma)
        self.setWindowTitle(f"{'Làm cảnh' if self.la_canh else 'Ảnh tham chiếu'} — {ma}")
        self.resize(1180, 800)
        self.setMinimumSize(900, 650)
        tong = QVBoxLayout(self)
        self.che_do = QLabel()
        self.che_do.setWordWrap(True)
        tong.addWidget(self.che_do)
        tach = QSplitter()
        trai = QWidget(); lt = QVBoxLayout(trai)
        lt.setContentsMargins(0, 0, 8, 0)
        if self.la_canh:
            lt.addWidget(QLabel("Lời đọc của cảnh"))
            self.loi_doc = QPlainTextEdit(muc.get("loi_doc", ""))
            self.loi_doc.setReadOnly(True); self.loi_doc.setFixedHeight(60)
            lt.addWidget(self.loi_doc)
            self.giong_info = QLabel(); self.giong_info.setWordWrap(True)
            lt.addWidget(self.giong_info)
            hg = QHBoxLayout()
            self.n_giong = QPushButton("Tạo giọng cảnh này")
            self.n_giong.clicked.connect(self._tao_giong)
            self.n_nghe = QPushButton("▶ Nghe giọng")
            self.n_nghe.clicked.connect(self._nghe_giong)
            hg.addWidget(self.n_giong); hg.addWidget(self.n_nghe); lt.addLayout(hg)
            self.n_giong.setVisible(not self.giong_ai); self.n_nghe.setVisible(not self.giong_ai)
            khung_mau = QWidget(); lm = QVBoxLayout(khung_mau); lm.setContentsMargins(0, 0, 0, 0)
            huong_dan_mau = QLabel("Tick mục cần dùng ảnh mẫu đã duyệt. Bỏ tick để vẽ theo mô tả bằng chữ.")
            huong_dan_mau.setWordWrap(True); lm.addWidget(huong_dan_mau)
            self.tham_chieu = QListWidget(); self.tham_chieu.setFixedHeight(84)
            self.tham_chieu.itemChanged.connect(self._cap_nhat_nut)
            lm.addWidget(self.tham_chieu)
            self.tham_chieu_info = QLabel(); self.tham_chieu_info.setWordWrap(True)
            lm.addWidget(self.tham_chieu_info)
            self.n_tham_chieu = QPushButton("Mở nhân vật / đạo cụ đang chọn")
            self.n_tham_chieu.clicked.connect(self._mo_tham_chieu)
            lm.addWidget(self.n_tham_chieu); lt.addWidget(khung_mau)
            khung_mau.setVisible(not self.tu_prompt)
        else:
            ten = QLabel(muc.get("ten", ma)); ten.setWordWrap(True)
            ten.setStyleSheet("font-size:16px; font-weight:600;")
            lt.addWidget(ten)
            huong_dan = QLabel("Tạo hoặc nhập ảnh, sau đó chọn bản ưng ý và bấm Duyệt ảnh.")
            huong_dan.setWordWrap(True); lt.addWidget(huong_dan)

        lt.addWidget(QLabel("Prompt video đầy đủ (sửa được)" if self.tu_prompt else "Prompt ảnh (tiếng Việt hoặc tiếng Anh)"))
        self.prompt = QPlainTextEdit()
        if self.tu_prompt: self.prompt.setMinimumHeight(260)
        elif self.la_canh: self.prompt.setFixedHeight(120)
        else: self.prompt.setMinimumHeight(180)
        self.prompt.textChanged.connect(self._cap_nhat_nut)
        lt.addWidget(self.prompt, 1)
        if self.la_canh:
            motion_label = QLabel("Prompt video — chuyển động (tiếng Việt hoặc tiếng Anh)")
            lt.addWidget(motion_label); motion_label.setVisible(not self.tu_prompt)
            self.motion = QPlainTextEdit(); self.motion.setFixedHeight(70)
            self.motion.textChanged.connect(self._cap_nhat_nut)
            lt.addWidget(self.motion); self.motion.setVisible(not self.tu_prompt)
        if self.tu_prompt:
            self.n_ghep_prompt = QPushButton("Ghép lại prompt từ nội dung và nét vẽ")
            self.n_ghep_prompt.setToolTip("Lấy mô tả nhân vật, đạo cụ, nội dung cảnh và nét vẽ mới nhất vào ô prompt. Bấm Lưu để giữ.")
            self.n_ghep_prompt.clicked.connect(lambda: self.prompt.setPlainText(media.prompt_video_mac_dinh(self.da, self.ma)))
            lt.addWidget(self.n_ghep_prompt)
        # Các nút chính luôn hiện; chỉ phần lời đọc, tham chiếu và prompt cuộn.
        chan_trai = QWidget(); lc = QVBoxLayout(chan_trai)
        lc.setContentsMargins(0, 0, 8, 0)
        self.n_luu = QPushButton("Lưu prompt video" if self.tu_prompt else "Lưu prompt và ảnh mẫu" if self.la_canh else "Lưu prompt")
        self.n_luu.clicked.connect(lambda: self._luu())
        lc.addWidget(self.n_luu)
        self.gia = QLabel(); self.gia.setWordWrap(True)
        lc.addWidget(self.gia)
        ha = QHBoxLayout()
        self.n_anh = QPushButton("Tạo ảnh")
        self.n_anh.clicked.connect(self._tao_anh)
        self.n_nhap = QPushButton("Nhập ảnh có sẵn")
        self.n_nhap.clicked.connect(self._nhap_anh)
        ha.addWidget(self.n_anh); ha.addWidget(self.n_nhap); lc.addLayout(ha)
        self.n_anh.setVisible(not self.tu_prompt); self.n_nhap.setVisible(not self.tu_prompt)
        if self.la_canh:
            fm = QFormLayout()
            self.giay = QSpinBox(); self.giay.setRange(5 if self._apimart() else 1, 15); self.giay.setSuffix(" giây")
            self.giay.valueChanged.connect(self._cap_nhat_nut)
            fm.addRow("Độ dài clip:", self.giay); lc.addLayout(fm)
            self.n_video = QPushButton("Tạo video và giọng" if self.giong_ai else "Tạo video từ prompt" if self.tu_prompt else "Tạo video từ ảnh đã duyệt")
            self.n_video.clicked.connect(self._tao_video)
            lc.addWidget(self.n_video)
            self.n_ghep = QPushButton("Ghép giọng vào clip xem trước")
            self.n_ghep.clicked.connect(self._ghep)
            lc.addWidget(self.n_ghep)
            self.n_ghep.setVisible(not self.giong_ai)
        cuon = QScrollArea(); cuon.setWidgetResizable(True); cuon.setFrameShape(QScrollArea.NoFrame)
        cuon.setWidget(trai)
        khung_trai = QWidget(); lk = QVBoxLayout(khung_trai); lk.setContentsMargins(0, 0, 0, 0)
        khung_trai.setMinimumWidth(340); khung_trai.setMaximumWidth(520)
        lk.addWidget(cuon, 1); lk.addWidget(chan_trai)
        tach.addWidget(khung_trai)

        phai = QWidget(); lp = QVBoxLayout(phai); lp.setContentsMargins(8, 0, 0, 0)
        self.tabs = QTabWidget(); lp.addWidget(self.tabs, 1)
        trang_anh = QWidget(); la = QVBoxLayout(trang_anh)
        self.ban_anh = QComboBox(); self.ban_anh.currentIndexChanged.connect(self._chon_anh)
        la.addWidget(self.ban_anh)
        self.anh = QLabel("Chưa có ảnh. Tạo hoặc nhập một ảnh để xem tại đây.")
        self.anh.setWordWrap(True)
        self.anh.setAlignment(Qt.AlignCenter); self.anh.setMinimumSize(390, 260)
        self.anh.setStyleSheet("background:#20252b; color:#ddd; border-radius:6px;")
        la.addWidget(self.anh, 1)
        self.trang_thai_anh = QLabel(); self.trang_thai_anh.setWordWrap(True)
        la.addWidget(self.trang_thai_anh)
        self.n_duyet = QPushButton("✓ Duyệt ảnh đang chọn")
        self.n_duyet.clicked.connect(self._duyet)
        la.addWidget(self.n_duyet)
        self.n_bo_anh = QPushButton("Bắt đầu lượt mới (ảnh)")
        self.n_bo_anh.clicked.connect(lambda: self._bo_luot("anh"))
        la.addWidget(self.n_bo_anh)
        self.tabs.addTab(trang_anh, "Ảnh")
        self.nguoi_phat = None
        if QMediaPlayer is not None:
            self.nguoi_phat = QMediaPlayer(self)
            self.loa = QAudioOutput(self); self.nguoi_phat.setAudioOutput(self.loa)
            self.nguoi_phat.errorOccurred.connect(lambda *_: self.trang_thai.setText(
                "Không phát được media: " + self.nguoi_phat.errorString()))
        if self.la_canh:
            trang_video = QWidget(); lv = QVBoxLayout(trang_video)
            self.ban_video = QComboBox(); self.ban_video.currentIndexChanged.connect(self._chon_video)
            lv.addWidget(self.ban_video)
            if QVideoWidget is not None:
                self.man_video = QVideoWidget(); self.man_video.setMinimumSize(390, 260)
                lv.addWidget(self.man_video, 1)
                self.nguoi_phat.setVideoOutput(self.man_video)
            else:
                lv.addWidget(QLabel("Máy này thiếu Qt Multimedia để phát video trong app."), 1)
            self.trang_thai_video = QLabel(); self.trang_thai_video.setWordWrap(True)
            lv.addWidget(self.trang_thai_video)
            hp = QHBoxLayout()
            self.n_phat = QPushButton("▶ Phát video có tiếng" if self.giong_ai else "▶ Phát clip")
            self.n_phat.clicked.connect(self._phat_clip)
            self.n_xem_truoc = QPushButton("▶ Xem có giọng")
            self.n_xem_truoc.clicked.connect(self._phat_xem_truoc)
            self.n_dung = QPushButton("■ Dừng")
            self.n_dung.clicked.connect(self._dung)
            for nut in (self.n_phat, self.n_xem_truoc, self.n_dung): hp.addWidget(nut)
            self.n_xem_truoc.setVisible(not self.giong_ai)
            lv.addLayout(hp)
            self.n_bo_video = QPushButton("Bắt đầu lượt mới (video)")
            self.n_bo_video.clicked.connect(lambda: self._bo_luot("video"))
            lv.addWidget(self.n_bo_video)
            self.tabs.addTab(trang_video, "Video")
            if self.tu_prompt:
                self.tabs.setTabVisible(0, False); self.tabs.setCurrentIndex(1)
        tach.addWidget(phai); tach.setSizes([450, 700]); tong.addWidget(tach, 1)
        self.tien_do = QProgressBar(); self.tien_do.setRange(0, 0); self.tien_do.hide()
        tong.addWidget(self.tien_do)
        self.trang_thai = QLabel("Mỗi nút chỉ thực hiện một bước. Các bản đã tạo được giữ lại.")
        self.trang_thai.setWordWrap(True); tong.addWidget(self.trang_thai)
        self.n_dong = QPushButton("Đóng"); self.n_dong.clicked.connect(self.reject)
        hd = QHBoxLayout(); hd.addStretch(); hd.addWidget(self.n_dong); tong.addLayout(hd)
        self._nap(nap_prompt=True)

    def _muc(self):
        return media.tim_muc(self.da, self.loai, self.ma)

    def _mock(self):
        return self.da.ch.get("hinh_video", {}).get("nha_cung_cap") == "mock"

    def _apimart(self):
        return not self._mock() and self.da.ch.get("hinh_video", {}).get("video_nha_cung_cap", "fal") == "apimart"

    def _dirty(self, ca_motion=True):
        if self._dang_nap: return False
        if self.tu_prompt:
            return self.prompt.toPlainText().strip() != media.prompt_video_day_du(self.da, self.ma).strip()
        muc = self._muc()
        khoa = "keyframe_prompt" if self.la_canh else "mo_ta_hinh"
        if self.prompt.toPlainText().strip() != str(muc.get(khoa, "")).strip(): return True
        if self.la_canh and self._tham_chieu_chon() != media.tham_chieu_anh(self.da, self.ma): return True
        return bool(self.la_canh and ca_motion and self.motion.toPlainText().strip() != str(muc.get("motion_prompt", "")).strip())

    def _tham_chieu_chon(self):
        chon = {"nhan_vat": [], "dao_cu": []}
        for i in range(self.tham_chieu.count()):
            dong = self.tham_chieu.item(i)
            if dong.checkState() == Qt.Checked:
                loai, ma = dong.data(Qt.UserRole)
                chon[loai].append(ma)
        return chon

    def _path(self, rel):
        p = self.da.p(str(rel)).resolve()
        if not p.is_relative_to(self.da.thu_muc.resolve()):
            raise LoiCauHinh("File media phải nằm trong thư mục dự án.")
        return p

    def _gia(self, loai):
        so = (sum(len(ids) for ids in self._tham_chieu_chon().values()) if self.la_canh
              else len(media.anh_mau_dau_vao(self.da, self.loai, self.ma)))
        return lay_media(self.da.ch, self.da).uoc_tinh(loai, so_tham_chieu=so,
                                                    giay=self.giay.value() if self.la_canh else 5)

    def _nap(self, nap_prompt=False):
        # Tải lại ảnh/giọng không được làm mất các ô tick chưa lưu.
        chon_mau = None
        dong_chon = None
        if self.la_canh:
            chon_mau = (self._tham_chieu_chon() if not nap_prompt and self.tham_chieu.count()
                        else media.tham_chieu_anh(self.da, self.ma))
            dong = self.tham_chieu.currentItem()
            if dong: dong_chon = dong.data(Qt.UserRole)
        self._dang_nap = True
        muc = self._muc()
        if nap_prompt:
            self.prompt.setPlainText(media.prompt_video_day_du(self.da, self.ma) if self.tu_prompt else
                                     muc.get("keyframe_prompt" if self.la_canh else "mo_ta_hinh", ""))
            if self.la_canh:
                self.motion.setPlainText(muc.get("motion_prompt", ""))
                self.giay.setValue(media.giay_goi_y(self.da, self.ma))
        for kenh, combo in [("anh", self.ban_anh)] + ([("video", self.ban_video)] if self.la_canh else []):
            combo.blockSignals(True); combo.clear()
            chon = media.ban_dang_chon(self.da, self.loai, self.ma, kenh)
            for i, ban in enumerate(media.cac_ban(self.da, self.loai, self.ma, kenh), 1):
                combo.addItem(f"Bản {i}" + (" · thử" if ban.get("mock") else "") + f" · {Path(ban['file']).name}", ban["id"])
            combo.setCurrentIndex(combo.findData(chon["id"]) if chon else -1)
            combo.blockSignals(False)
        if self.la_canh:
            self.tham_chieu.clear()
            for loai in ("nhan_vat", "dao_cu"):
                for ma in dict.fromkeys(muc.get(loai, [])):
                    ref = media.tim_muc(self.da, loai, ma)
                    ok = media.anh_da_duyet(self.da, loai, ma)
                    dong = QListWidgetItem(f"{ref.get('ten', ma)} · {'ảnh đã duyệt' if ok else 'chưa duyệt ảnh'}")
                    dong.setData(Qt.UserRole, (loai, ma))
                    dong.setFlags(dong.flags() | Qt.ItemIsUserCheckable)
                    dong.setCheckState(Qt.Checked if ma in chon_mau[loai] else Qt.Unchecked)
                    dong.setToolTip(f"{ma}\n{ref.get('mo_ta_hinh', '')}")
                    self.tham_chieu.addItem(dong)
                    if (loai, ma) == dong_chon: self.tham_chieu.setCurrentItem(dong)
            if self.tham_chieu.count() and self.tham_chieu.currentRow() < 0: self.tham_chieu.setCurrentRow(0)
        self._dang_nap = False
        self._hien_anh(); self._cap_nhat_nut()

    def _hien_anh(self):
        if self.tu_prompt: return
        ban = media.ban_dang_chon(self.da, self.loai, self.ma)
        self._anh_goc = QPixmap(str(self._path(ban["file"]))) if ban else QPixmap()
        self._co_anh()

    def _co_anh(self):
        if self._anh_goc.isNull():
            self.anh.setPixmap(QPixmap()); self.anh.setText("Chưa có ảnh. Tạo hoặc nhập ảnh để xem tại đây.")
        else:
            self.anh.setPixmap(self._anh_goc.scaled(self.anh.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation))

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if hasattr(self, "anh"): self._co_anh()

    def _cap_nhat_nut(self):
        if self._dang_nap or not hasattr(self, "n_dong"): return
        ban = self.viec is not None
        dirty = self._dirty()
        co_anh = media.ban_dang_chon(self.da, self.loai, self.ma) is not None
        duyet = media.anh_da_duyet(self.da, self.loai, self.ma)
        self.che_do.setText("CHẾ ĐỘ THỬ — hình và clip giả, không gọi AI, không tốn tiền." if self._mock()
                           else "AI tạo cả video và giọng kể tiếng Việt từ lời đọc của cảnh. Xem lại prompt bên dưới rồi bấm Tạo video và giọng." if self.giong_ai
                           else "Tạo video trực tiếp từ một prompt. Nét vẽ, nhân vật, đạo cụ và hành động đã được ghép vào ô bên dưới." if self.tu_prompt
                           else "Tạo từng bước với model đã chọn trong Cài đặt. Ông duyệt ảnh trước khi tạo video.")
        self.che_do.setStyleSheet("color:#916000; font-weight:600;" if self._mock() else "color:#345;")
        for w in (self.prompt, self.ban_anh, self.n_luu, self.n_anh, self.n_nhap, self.n_dong): w.setEnabled(not ban)
        if self.tu_prompt: self.n_ghep_prompt.setEnabled(not ban)
        self.n_duyet.setEnabled(not ban and co_anh and not self._dirty(ca_motion=False))
        self.n_duyet.setText("✓ Ảnh này đã duyệt" if duyet else "✓ Duyệt ảnh đang chọn")
        cho = self._muc().get("media", {}).get("dang_cho", {})
        self.n_bo_anh.setEnabled(not ban and bool(cho.get("anh")))
        self.n_bo_anh.setVisible(bool(cho.get("anh")))
        self.trang_thai_anh.setText("Đã duyệt để sử dụng." if duyet else "Chưa duyệt ảnh hiện tại." if co_anh else "Chưa có ảnh.")
        if self._dirty(ca_motion=False): self.trang_thai_anh.setText("Prompt hoặc lựa chọn ảnh mẫu chưa lưu. Lưu rồi tạo/nhập ảnh phù hợp để duyệt.")
        try:
            if self.tu_prompt:
                chu_gia = ("APIMart: tự lấy giá trước khi tạo clip" if self._apimart()
                           else f"Ước tính clip: {self._gia('video'):.3f} USD")
            else:
                gia_anh = self._gia('anh')
                chu_gia = (f"Ước tính ảnh mới: {gia_anh:.4f} USD" if gia_anh > 0 or self._mock()
                           else "Ảnh: chưa đặt giá ước tính / theo gói nhà cung cấp")
            if self.la_canh and not self.tu_prompt:
                chu_gia += (" · APIMart: tự lấy giá trước khi tạo clip" if self._apimart()
                            else f" · clip: {self._gia('video'):.3f} USD")
            self.gia.setText(chu_gia)
        except Exception as e: self.gia.setText("Cần kiểm tra cài đặt ảnh/video: " + str(e))
        if self.la_canh:
            for w in (self.motion, self.giay, self.ban_video, self.tham_chieu, self.n_tham_chieu, self.n_giong): w.setEnabled(not ban)
            so_mau = sum(len(ids) for ids in self._tham_chieu_chon().values())
            self.tham_chieu_info.setText(f"Dùng {so_mau} ảnh mẫu · {self.tham_chieu.count() - so_mau} mục mô tả bằng chữ.")
            self.n_tham_chieu.setEnabled(not ban and self.tham_chieu.currentItem() is not None)
            giong_ok = media.giong_hien_tai(self.da, self.ma)
            thoigian = self._muc().get("thoi_luong")
            self.giong_info.setText("AI sẽ đọc lời phía trên trong video. Sửa câu đọc tại bảng Cảnh; phần lời trong prompt tự đồng bộ. Nghe lại clip để kiểm tra." if self.giong_ai else f"Giọng hiện tại: {float(thoigian):.1f} giây." if giong_ok and thoigian else "Chưa có giọng khớp lời đọc và cấu hình hiện tại.")
            if not self.giong_ai and giong_ok and float(thoigian or 0) > 15:
                self.giong_info.setText("Giọng dài hơn 15 giây. Cần chia cảnh ngắn hơn trước khi tạo clip.")
            self.n_nghe.setEnabled(not ban and giong_ok and self.nguoi_phat is not None)
            san_sang = bool(self.prompt.toPlainText().strip()) if self.tu_prompt else duyet and not dirty
            am_thanh_san_sang = bool(str(self._muc().get("loi_doc", "")).strip()) if self.giong_ai else giong_ok and float(thoigian or 0) <= self.giay.value()
            self.n_video.setEnabled(not ban and san_sang and am_thanh_san_sang)
            video_ok = media.video_hop_le(self.da, self.ma)
            self.n_ghep.setEnabled(not ban and video_ok and giong_ok and not dirty)
            co_video = media.ban_dang_chon(self.da, self.loai, self.ma, "video") is not None
            self.n_phat.setEnabled(not ban and co_video and self.nguoi_phat is not None)
            self.n_xem_truoc.setEnabled(not ban and not dirty and media.preview_hien_tai(self.da, self.ma) is not None and self.nguoi_phat is not None)
            self.n_dung.setEnabled(self.nguoi_phat is not None)
            self.n_bo_video.setEnabled(not ban and bool(cho.get("video")))
            self.n_bo_video.setVisible(bool(cho.get("video")))
            if self.giong_ai:
                thong_bao = ("Video đã tạo theo prompt và lời đọc hiện tại. Phát để kiểm tra giọng AI."
                             if video_ok and not dirty else "Clip cũ chưa khớp prompt hoặc lời đọc hiện tại; vẫn có thể phát để so sánh."
                             if co_video else "Chọn độ dài đủ đọc câu thoại, rồi bấm Tạo video và giọng."
                             if am_thanh_san_sang else "Cảnh chưa có lời đọc. Sửa lời đọc trong bảng Cảnh trước khi tạo.")
            else:
                thong_bao = ("Clip khớp prompt hiện tại." if self.tu_prompt else "Clip khớp ảnh và chuyển động hiện tại.") if video_ok and not dirty else "Clip cũ không khớp thiết lập hiện tại; vẫn có thể phát để so sánh." if co_video else "Sửa prompt nếu cần, chọn độ dài rồi bấm Tạo video." if self.tu_prompt and giong_ok else "Tạo giọng để lấy thời lượng, rồi bấm Tạo video." if self.tu_prompt else "Duyệt ảnh và tạo giọng trước khi tạo video."
            self.trang_thai_video.setText(thong_bao)
        self.tien_do.setVisible(ban)

    def _bao_loi(self, e):
        self.trang_thai.setText(str(e)); QMessageBox.warning(self, "Chưa thực hiện được", str(e))

    def _luu(self, im_lang=False):
        try:
            if self.tu_prompt:
                media.luu_prompt_video(self.da, self.ma, self.prompt.toPlainText().strip())
                # Nội dung lời đọc được đồng bộ từ cảnh; hiển thị đúng prompt sẽ gửi.
                if self.giong_ai:
                    self.prompt.setPlainText(media.prompt_video_day_du(self.da, self.ma))
            else:
                media.luu_prompt(self.da, self.loai, self.ma, self.prompt.toPlainText().strip(),
                                 self.motion.toPlainText().strip() if self.la_canh else None,
                                 tham_chieu=self._tham_chieu_chon() if self.la_canh else None)
            self._cap_nhat_nut()
            if not im_lang: self.trang_thai.setText("Đã lưu. Các bản ảnh/video cũ vẫn được giữ lại.")
            return True
        except Exception as e:
            self._bao_loi(e); return False

    def _xac_nhan(self, loai):
        if self._mock(): return True
        try: gia = self._gia(loai)
        except Exception as e:
            self._bao_loi(e); return False
        chu_gia = (f"Chi phí dự kiến: {gia:.4f} USD." if gia > 0
                   else "Chưa đặt giá ước tính; chi phí theo gói hoặc model đang dùng. "
                        "Trần ngân sách chưa tính được phần ảnh này.")
        return QMessageBox.question(self, "Xác nhận tạo " + ("ảnh" if loai == "anh" else "video"),
            f"Chỉ tạo cho {self.ma}. {chu_gia}\n"
            "Giá thực tế theo nhà cung cấp. Nếu có yêu cầu đang chờ, tool sẽ hỏi tiếp yêu cầu đó.\nTiếp tục?",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No) == QMessageBox.Yes

    def _chay(self, ten, ham, tab=None):
        if self.viec is not None: return
        self._dung(); self.trang_thai.setText(ten + "…")
        viec = _ViecMedia(ham, self); self.viec = viec
        def xong():
            loi = viec.loi
            self.viec = None
            self._nap()
            if loi: self._bao_loi(loi)
            else:
                self.trang_thai.setText("Video đã tạo. Bấm Phát video có tiếng để kiểm tra hình và lời đọc."
                                       if self.giong_ai and ten in ("Tạo video", "Lấy tiếp video") else
                                       ten + " xong. Ông xem kết quả rồi chọn bước tiếp theo.")
                if tab is not None: self.tabs.setCurrentIndex(tab)
                if self.la_canh and ten == "Tạo giọng": self.giay.setValue(media.giay_goi_y(self.da, self.ma))
            viec.deleteLater()
        viec.finished.connect(xong); self._cap_nhat_nut(); viec.start()

    def _tao_anh(self):
        if self.viec or not self._luu(True) or not self._xac_nhan("anh"): return
        self._chay("Tạo ảnh", lambda: media.tao_anh(self.da, self.loai, self.ma), 0)

    def _nhap_anh(self):
        if self.viec: return
        p, _ = QFileDialog.getOpenFileName(self, "Chọn ảnh", "", "Ảnh (*.png *.jpg *.jpeg *.webp)")
        if p and self._luu(True): self._chay("Nhập ảnh", lambda: media.nhap_anh(self.da, self.loai, self.ma, Path(p)), 0)

    def _duyet(self):
        if self.viec: return
        try:
            media.duyet_anh(self.da, self.loai, self.ma); self._cap_nhat_nut()
            self.trang_thai.setText("Đã duyệt ảnh đang chọn. Tool chờ thao tác tiếp theo của ông.")
        except Exception as e: self._bao_loi(e)

    def _bo_luot(self, kenh):
        if self.viec: return
        if QMessageBox.question(self, "Bỏ lượt đang chờ",
            "Yêu cầu cũ có thể vẫn chạy hoặc đã tính phí. Thao tác này chỉ bỏ lượt chờ trên máy, "
            "không hủy yêu cầu tại nhà cung cấp.\n"
            "Sau đó bấm Tạo sẽ gửi một yêu cầu mới và có thể tính phí lần nữa.\n"
            "Ông đã kiểm tra yêu cầu cũ và muốn bỏ lượt này?",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No) != QMessageBox.Yes: return
        try:
            media.bo_luot_cho(self.da, self.loai, self.ma, kenh)
            self._nap(); self.trang_thai.setText("Đã bỏ lượt chờ trên máy. Chưa gửi yêu cầu mới.")
        except Exception as e: self._bao_loi(e)

    def _chon_anh(self, _):
        self._chon_ban("anh", self.ban_anh)

    def _chon_video(self, _):
        self._chon_ban("video", self.ban_video)

    def _chon_ban(self, kenh, combo):
        if self._dang_nap or self.viec or not combo.currentData(): return
        try:
            self._dung(); media.chon_ban(self.da, self.loai, self.ma, kenh, combo.currentData())
            if kenh == "anh": self._hien_anh()
            self._cap_nhat_nut()
        except Exception as e: self._bao_loi(e)

    def _mo_tham_chieu(self):
        if self.viec: return
        dong = self.tham_chieu.currentItem()
        if dong:
            loai, ma = dong.data(Qt.UserRole)
            HopHinhVideo(self, self.da, loai, ma).exec(); self._nap()

    def _tao_giong(self):
        if self.viec: return
        from ..buoc.giong import giong
        if self.da.ch.get("giong", {}).get("nha_cung_cap") != "mock":
            n = len(self._muc().get("loi_doc", ""))
            gia = n / 1000 * float(self.da.ch.get("gia_uoc_tinh_usd", {}).get("giong_moi_1000_ky_tu", 0.01))
            if QMessageBox.question(self, "Tạo giọng cảnh này", f"Tạo giọng riêng {self.ma}, ước tính {gia:.4f} USD?\nGiọng đã khớp sẽ được giữ lại.", QMessageBox.Yes | QMessageBox.No, QMessageBox.No) != QMessageBox.Yes: return
        def ham():
            if giong(self.da, chi=[self.ma]): raise RuntimeError("Tạo giọng chưa hoàn thành. Xem nhật ký dự án.")
        self._chay("Tạo giọng", ham)

    def _tao_video(self):
        if self.viec or not self._luu(True): return
        if self.giong_ai and not self._mock() and not self._apimart():
            self._bao_loi("Tạo giọng cùng video hiện dùng APIMart. Chọn APIMart trong Cài đặt → Video.")
            return
        if self.tu_prompt and not self._mock() and not self._apimart():
            self._bao_loi("Tạo video trực tiếp từ prompt hiện dùng APIMart. Chọn APIMart trong Cài đặt → Video.")
            return
        giay = self.giay.value()
        if self._apimart():
            try:
                if media.video_co_task_cu(self.da, self.ma, giay):
                    self._chay("Lấy tiếp video", lambda: media.tao_video(self.da, self.ma, giay), 1)
                    return
            except Exception as e:
                self._bao_loi(e); return
            self._bao_gia_apimart(giay)
            return
        if not self._xac_nhan("video"): return
        self._chay("Tạo video", lambda: media.tao_video(self.da, self.ma, giay), 1)

    def _bao_gia_apimart(self, giay):
        """Lấy giá nền trước khi xác nhận; chưa upload ảnh hay tạo video."""
        from ..providers.apimart_media import ApiMartMedia
        self._dung()
        self.trang_thai.setText("Đang lấy giá video từ APIMart…")
        worker = _ViecMedia(lambda: ApiMartMedia(self.da.ch, self.da).lay_gia(giay), self)
        self.viec = worker
        def xong():
            self.viec = None
            self._cap_nhat_nut()
            if worker.loi:
                self._bao_loi(worker.loi)
                worker.deleteLater()
                return
            gia = float(worker.ket_qua)
            worker.deleteLater()
            if QMessageBox.question(self, "Tạo video APIMart",
                f"Tạo clip {self.ma}, {giay} giây. Giá video APIMart báo: {gia:.4f} USD.\n"
                + ("AI tạo giọng tiếng Việt cùng video theo lời đọc của cảnh.\n" if self.giong_ai else "")
                + ("Tạo trực tiếp từ prompt video đang hiển thị.\nTạo video?" if self.tu_prompt else
                   "Ảnh đầu vào được tải lên APIMart, lưu 3 ngày. Có thể thêm phí lưu ảnh nếu tài khoản đã bật upload trả phí.\nTạo video?"),
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No) != QMessageBox.Yes:
                self.trang_thai.setText("Chưa tạo video.")
                return
            # Chặn giá tăng giữa lúc xác nhận và gửi; không ghi giá tạm vào config.toml.
            self.da.ch.setdefault("hinh_video", {}).setdefault("apimart", {})["gia_da_xac_nhan_usd"] = gia
            self._chay("Tạo video", lambda: media.tao_video(self.da, self.ma, giay), 1)
        worker.finished.connect(xong)
        self._cap_nhat_nut(); worker.start()

    def _ghep(self):
        if not self.viec: self._chay("Ghép giọng xem trước", lambda: media.ghep_xem_truoc(self.da, self.ma), 1)

    def _phat(self, p, video=False):
        if not self.nguoi_phat: return
        self.nguoi_phat.setSource(QUrl.fromLocalFile(str(p)))
        if video: self.tabs.setCurrentIndex(1)
        self.nguoi_phat.play()

    def _nghe_giong(self):
        if media.giong_hien_tai(self.da, self.ma): self._phat(self._path(self._muc()["am_thanh"]))

    def _phat_clip(self):
        ban = media.ban_dang_chon(self.da, self.loai, self.ma, "video")
        if ban: self._phat(self._path(ban["file"]), True)

    def _phat_xem_truoc(self):
        p = media.preview_hien_tai(self.da, self.ma)
        if p: self._phat(p, True)

    def _dung(self):
        if self.nguoi_phat: self.nguoi_phat.stop()

    def reject(self):
        if self.viec:
            self.trang_thai.setText("Đang xử lý. Đợi bước hiện tại kết thúc trước khi đóng cửa sổ.")
            return
        if self._dirty() and QMessageBox.question(self, "Thay đổi chưa lưu", "Đóng và bỏ các thay đổi prompt, lựa chọn ảnh mẫu chưa lưu?", QMessageBox.Yes | QMessageBox.No, QMessageBox.No) != QMessageBox.Yes: return
        self._dung(); super().reject()

    def closeEvent(self, e):
        if self.viec:
            self.trang_thai.setText("Đang xử lý. Đợi bước hiện tại kết thúc trước khi đóng cửa sổ.")
            e.ignore(); return
        if self._dirty() and QMessageBox.question(self, "Thay đổi chưa lưu", "Đóng và bỏ các thay đổi prompt, lựa chọn ảnh mẫu chưa lưu?", QMessageBox.Yes | QMessageBox.No, QMessageBox.No) != QMessageBox.Yes:
            e.ignore(); return
        self._dung(); QDialog.reject(self); e.accept()
