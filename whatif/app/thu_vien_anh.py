"""Thư viện tham chiếu và thao tác tạo/nhập/duyệt ảnh ngay trong khung lớn."""
from pathlib import Path
import threading
from PySide6.QtCore import Qt, QSize, Signal
from PySide6.QtGui import QIcon, QImageReader, QPixmap
from PySide6.QtWidgets import (QWidget, QLabel, QListWidget, QListWidgetItem, QListView,
                               QVBoxLayout, QHBoxLayout, QLineEdit, QComboBox, QSplitter,
                               QPlainTextEdit, QPushButton, QSizePolicy, QFileDialog, QMessageBox, QProgressBar)

from ..buoc.hinh_video import ban_dang_chon, anh_da_duyet, duong_dan_media
from ..buoc import hinh_video as media
from ..providers.fal_media import lay_media
from ..project import VuotNganSach
from .hinh_video import _ViecMedia


def doc_anh(path, canh=1400):
    if not path:
        return QPixmap()
    reader = QImageReader(str(path)); reader.setAutoTransform(True)
    size = reader.size()
    if size.isValid():
        reader.setScaledSize(size.scaled(canh, canh, Qt.KeepAspectRatio))
    return QPixmap.fromImage(reader.read())


class KhungAnh(QLabel):
    def __init__(self):
        super().__init__()
        self.goc = QPixmap()
        self.setAlignment(Qt.AlignCenter)
        self.setMinimumSize(240, 220)
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Expanding)
        self.setStyleSheet("background:#edf1f5; color:#637084; border:1px solid #d8e0e9; border-radius:8px;")

    def dat(self, pix):
        self.goc = pix
        self._ve()

    def _ve(self):
        if self.goc.isNull():
            self.clear(); self.setText("Chưa có ảnh để xem\nBấm Tạo ảnh hoặc Nhập ảnh bên dưới.")
        else:
            self.setPixmap(self.goc.scaled(self.size() - QSize(16, 16), Qt.KeepAspectRatio, Qt.SmoothTransformation))

    def resizeEvent(self, event):
        super().resizeEvent(event); self._ve()


class ThuVienAnh(QWidget):
    dang_chay = Signal(bool)
    da_doi = Signal()
    tien_do_lo = Signal(int, int, str)

    def __init__(self):
        super().__init__()
        self.da = None
        self._du_an = None
        self._path = None
        self.viec = None
        self._nap_prompt = False
        self._draft = {}
        self._key_prompt = None
        self._xem_mau = False
        self._dung_lo = None
        self.tien_do_lo.connect(self._hien_tien_do_lo)
        font = self.font(); font.setPointSize(11); self.setFont(font)
        lo = QVBoxLayout(self)
        hang = QHBoxLayout()
        self.tim = QLineEdit(); self.tim.setPlaceholderText("Tìm tên nhân vật, đạo cụ hoặc mã…")
        self.loai = QComboBox()
        for ten, ma in [("Tất cả loại", ""), ("Nhân vật", "nhan_vat"), ("Đạo cụ", "dao_cu")]:
            self.loai.addItem(ten, ma)
        self.loc_anh = QComboBox()
        for ten, ma in [("Tất cả trạng thái", ""), ("Đã có ảnh", "co"), ("Chưa có ảnh", "thieu"), ("Đã duyệt", "duyet")]:
            self.loc_anh.addItem(ten, ma)
        for w in (self.tim, self.loai, self.loc_anh): hang.addWidget(w)
        lo.addLayout(hang)
        self.dem = QLabel(); lo.addWidget(self.dem)
        chon = QHBoxLayout()
        self.n_chon_hien = QPushButton("Tick tất cả đang hiện")
        self.n_chon_hien.clicked.connect(lambda: self._tick(True))
        self.n_bo_chon = QPushButton("Bỏ tick tất cả"); self.n_bo_chon.clicked.connect(lambda: self._tick(False))
        self.n_tao_chon = QPushButton("Tạo ảnh đã chọn (0)"); self.n_tao_chon.clicked.connect(self._tao_da_chon)
        self.n_dung_lo = QPushButton("Dừng sau ảnh đang vẽ"); self.n_dung_lo.clicked.connect(self._dung_tao_lo)
        self.n_dung_lo.hide()
        for n in (self.n_chon_hien, self.n_bo_chon, self.n_tao_chon, self.n_dung_lo): chon.addWidget(n)
        self.dem_chon = QLabel("Tick ô trên thẻ để vẽ nhiều mục."); chon.addWidget(self.dem_chon); chon.addStretch()
        lo.addLayout(chon)
        self.ds = QListWidget()
        self.ds.setViewMode(QListView.IconMode); self.ds.setResizeMode(QListView.Adjust)
        self.ds.setMovement(QListView.Static); self.ds.setSpacing(8)
        self.ds.setIconSize(QSize(154, 132)); self.ds.setGridSize(QSize(194, 210))
        self.ds.setWordWrap(True); self.ds.setTextElideMode(Qt.ElideRight)
        self.ds.setStyleSheet("QListWidget{background:#f5f7fa;border:1px solid #d8e0e9;}"
                              "QListWidget::item{background:white;border:1px solid #d8e0e9;border-radius:7px;padding:5px;}"
                              "QListWidget::item:selected{background:#e5efff;border:2px solid #3978d5;color:#163d77;}")
        detail = QWidget(); ld = QVBoxLayout(detail)
        self.ten = QLabel("Chọn một nhân vật hoặc đạo cụ"); self.ten.setWordWrap(True)
        self.ten.setTextFormat(Qt.PlainText); self.ten.setStyleSheet("font-size:18px;font-weight:600;")
        self.trang_thai = QLabel(); self.trang_thai.setWordWrap(True)
        self.anh = KhungAnh()
        self.ban_anh = QComboBox(); self.ban_anh.currentIndexChanged.connect(self._chon_ban)
        self.n_tao = QPushButton("Tạo ảnh"); self.n_tao.clicked.connect(self._tao)
        self.n_nhap = QPushButton("Nhập ảnh"); self.n_nhap.clicked.connect(self._nhap)
        self.n_duyet = QPushButton("Duyệt ảnh"); self.n_duyet.clicked.connect(self._duyet)
        self.n_lon = QPushButton("Phóng to"); self.n_lon.clicked.connect(self._xem_lon)
        nut = QHBoxLayout()
        for n in (self.n_tao, self.n_nhap, self.n_duyet, self.n_lon): nut.addWidget(n)
        self.mo_ta = QPlainTextEdit(); self.mo_ta.setMaximumHeight(125)
        self.mo_ta.textChanged.connect(self._sua_nhap)
        self.n_luu = QPushButton("Lưu prompt"); self.n_luu.clicked.connect(lambda: self._luu())
        self.n_bo = QPushButton("Bắt đầu lượt mới"); self.n_bo.clicked.connect(self._bo_luot)
        self.gia = QLabel(); self.gia.setWordWrap(True)
        self.mau = QListWidget(); self.mau.setViewMode(QListView.IconMode)
        self.mau.setMovement(QListView.Static); self.mau.setIconSize(QSize(64, 50))
        self.mau.setGridSize(QSize(90, 70)); self.mau.setFixedHeight(82)
        self.mau.currentItemChanged.connect(lambda *_: self._cap_nhat_mau())
        self.n_them_mau = QPushButton("Thêm ảnh mẫu"); self.n_them_mau.clicked.connect(self._them_mau)
        self.n_go_mau = QPushButton("Gỡ mẫu"); self.n_go_mau.clicked.connect(self._go_mau)
        self.n_xem_mau = QPushButton("Xem mẫu"); self.n_xem_mau.clicked.connect(self._xem_anh_mau)
        hang_mau = QHBoxLayout(); hang_mau.addWidget(QLabel("Ảnh mẫu đầu vào (tối đa 4)"))
        for n in (self.n_them_mau, self.n_go_mau, self.n_xem_mau): hang_mau.addWidget(n)
        self.thong_bao = QLabel(); self.thong_bao.setTextFormat(Qt.PlainText); self.thong_bao.setWordWrap(True)
        self.tien_do = QProgressBar(); self.tien_do.setRange(0, 0); self.tien_do.hide()
        ld.addWidget(self.ten); ld.addWidget(self.trang_thai); ld.addWidget(self.ban_anh); ld.addWidget(self.anh, 1)
        ld.addLayout(nut); ld.addWidget(self.gia)
        ld.addLayout(hang_mau); ld.addWidget(self.mau)
        ld.addWidget(QLabel("Mô tả ảnh (tiếng Việt hoặc tiếng Anh)")); ld.addWidget(self.mo_ta)
        luu = QHBoxLayout(); luu.addWidget(self.n_luu); luu.addWidget(self.n_bo); ld.addLayout(luu)
        ld.addWidget(self.tien_do); ld.addWidget(self.thong_bao)
        tach = QSplitter(); tach.addWidget(self.ds); tach.addWidget(detail)
        tach.setSizes([650, 480]); tach.setChildrenCollapsible(False)
        lo.addWidget(tach, 1)
        self.tim.textChanged.connect(self._loc)
        self.loai.currentIndexChanged.connect(self._loc); self.loc_anh.currentIndexChanged.connect(self._loc)
        self.ds.currentItemChanged.connect(lambda *_: self._chi_tiet())
        self.ds.itemDoubleClicked.connect(lambda *_: self.mo_ta.setFocus())
        self.ds.itemChanged.connect(lambda *_: self._nut_chon())
        self._chi_tiet()

    def dang_chon(self):
        item = self.ds.currentItem()
        return item.data(Qt.UserRole)["key"] if item and not item.isHidden() else None

    def nap(self, da):
        if self.viec: return
        du_an = str(da.thu_muc) if da else None
        cu = self.dang_chon() if self._du_an == du_an else None
        tick = set(self.da_tick()) if self._du_an == du_an else set()
        if self._du_an != du_an:
            for w in (self.tim, self.loai, self.loc_anh): w.blockSignals(True)
            self.tim.clear(); self.loai.setCurrentIndex(0); self.loc_anh.setCurrentIndex(0)
            for w in (self.tim, self.loai, self.loc_anh): w.blockSignals(False)
        self._du_an, self.da = du_an, da
        self.ds.blockSignals(True); self.ds.clear()
        if da and da.co_ke_hoach():
            for loai in ("nhan_vat", "dao_cu"):
                for muc in da.kh.get(loai, []):
                    key = (loai, muc["id"])
                    ban = ban_dang_chon(da, *key)
                    path = None
                    if ban:
                        try: path = duong_dan_media(da, ban["file"])
                        except (ValueError, RuntimeError): pass
                    pix = doc_anh(path, 200)
                    co = not pix.isNull()
                    duyet = co and anh_da_duyet(da, *key)
                    status = "Đã duyệt" if duyet else "Chờ duyệt" if co else "Không đọc được ảnh" if ban else "Chưa có ảnh"
                    if ban and ban.get("mock"): status += " · Ảnh thử"
                    ten = muc.get("ten", muc["id"])
                    item = QListWidgetItem(ten + "\n" + status)
                    item.setSizeHint(QSize(184, 198))
                    item.setTextAlignment(Qt.AlignHCenter)
                    if not co:
                        pix = QPixmap(154, 132); pix.fill(Qt.lightGray)
                    item.setIcon(QIcon(pix))
                    item.setToolTip(ten + "\n" + muc["id"] + "\n" + status)
                    item.setData(Qt.UserRole, {"key": key, "ten": ten, "mo_ta": muc.get("mo_ta_hinh", ""),
                                              "path": path, "co": co, "duyet": duyet, "status": status})
                    item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
                    item.setCheckState(Qt.Checked if key in tick else Qt.Unchecked)
                    self.ds.addItem(item)
                    if key == cu: self.ds.setCurrentItem(item)
        self.ds.blockSignals(False)
        self._loc()

    def _loc(self, *_):
        chu = self.tim.text().strip().casefold()
        loai, loc = self.loai.currentData(), self.loc_anh.currentData()
        visible = []; co = duyet = 0
        for i in range(self.ds.count()):
            item = self.ds.item(i); d = item.data(Qt.UserRole)
            co += d["co"]; duyet += d["duyet"]
            ok = (not chu or chu in (d["ten"] + " " + d["key"][1]).casefold()) and (not loai or loai == d["key"][0])
            ok = ok and (not loc or (loc == "co" and d["co"]) or (loc == "thieu" and not d["co"]) or (loc == "duyet" and d["duyet"]))
            item.setHidden(not ok)
            if ok: visible.append(item)
        if not self.dang_chon():
            self.ds.setCurrentItem(next((x for x in visible if x.data(Qt.UserRole)["co"]), visible[0] if visible else None))
        self.dem.setText(f"{co}/{self.ds.count()} đã có ảnh · {duyet} đã duyệt · Đang hiện {len(visible)}")
        self._chi_tiet()

    def _chi_tiet(self):
        item = self.ds.currentItem() if self.dang_chon() else None
        d = item.data(Qt.UserRole) if item else None
        self._path = d["path"] if d and d["co"] else None
        self._xem_mau = False
        self.n_xem_mau.setText("Xem mẫu")
        self.ten.setText(d["ten"] if d else "Chọn một nhân vật hoặc đạo cụ")
        self.trang_thai.setText(("Nhân vật" if d["key"][0] == "nhan_vat" else "Đạo cụ") + " · " + d["status"] if d else "Không có mục phù hợp bộ lọc.")
        self._key_prompt = (self._du_an, d["key"]) if d else None
        self._nap_prompt = True
        self.mo_ta.setPlainText(self._draft.get(self._key_prompt, d["mo_ta"]) if d else "")
        self._nap_prompt = False
        self.anh.dat(doc_anh(self._path))
        self.ban_anh.blockSignals(True); self.ban_anh.clear()
        if d:
            ban = ban_dang_chon(self.da, *d["key"])
            for i, b in enumerate(media.cac_ban(self.da, *d["key"]), 1):
                self.ban_anh.addItem(f"Bản {i}" + (" · ảnh thử" if b.get("mock") else ""), b["id"])
            self.ban_anh.setCurrentIndex(self.ban_anh.findData(ban["id"]) if ban else -1)
        self.ban_anh.blockSignals(False)
        self.mau.blockSignals(True); self.mau.clear()
        if d:
            for i, b in enumerate(media.anh_mau_dau_vao(self.da, *d["key"]), 1):
                item = QListWidgetItem(f"Mẫu {i}")
                item.setToolTip(b.get("ten", "Ảnh mẫu")); item.setData(Qt.UserRole, b)
                try: item.setIcon(QIcon(doc_anh(duong_dan_media(self.da, b["file"]), 100)))
                except (ValueError, RuntimeError): pass
                self.mau.addItem(item)
        if self.mau.count(): self.mau.setCurrentRow(0)
        self.mau.blockSignals(False)
        self.thong_bao.clear()
        self._nut()

    def _xem_lon(self):
        self.ds.setVisible(self.ds.isHidden())
        self.n_lon.setText("Thu gọn" if self.ds.isHidden() else "Phóng to")

    def _sua_nhap(self):
        if not self._nap_prompt and self._key_prompt:
            self._draft[self._key_prompt] = self.mo_ta.toPlainText()
            self._nut()

    def _dirty(self):
        key = self.dang_chon()
        return key and self.mo_ta.toPlainText().strip() != media.tim_muc(self.da, *key).get("mo_ta_hinh", "").strip()

    def _nut(self):
        key = self.dang_chon(); busy = self.viec is not None
        self._nut_chon()
        for w in (self.ds, self.tim, self.loai, self.loc_anh): w.setEnabled(not busy)
        for w in (self.n_tao, self.n_nhap, self.mo_ta, self.n_luu, self.ban_anh, self.mau): w.setEnabled(bool(key) and not busy)
        self.n_them_mau.setEnabled(bool(key) and not busy and self.mau.count() < 4)
        self.n_go_mau.setEnabled(bool(self.mau.currentItem()) and not busy)
        self.n_xem_mau.setEnabled(bool(self.mau.currentItem()) and not busy)
        ban = ban_dang_chon(self.da, *key) if key else None
        duyet = anh_da_duyet(self.da, *key) if key else False
        self.n_duyet.setEnabled(bool(ban) and not busy and not self._dirty() and not self._xem_mau)
        self.n_duyet.setText("Đã duyệt" if duyet and not self._dirty() else "Duyệt ảnh")
        self.n_lon.setEnabled(bool(self._path) and not busy)
        pending = media.tim_muc(self.da, *key).get("media", {}).get("dang_cho", {}).get("anh") if key else None
        self.n_bo.setVisible(bool(pending)); self.n_bo.setEnabled(not busy)
        self.tien_do.setVisible(busy)
        try:
            mock = self.da and self.da.ch.get("hinh_video", {}).get("nha_cung_cap") == "mock"
            gia = lay_media(self.da.ch, self.da).uoc_tinh("anh", so_tham_chieu=self.mau.count()) if key else 0
            self.gia.setText("CHẾ ĐỘ THỬ — không gọi AI" if mock else f"Ước tính: {gia:.4f} USD / ảnh" if gia else "Chưa đặt giá ước tính / theo gói nhà cung cấp" if key else "")
        except Exception as e: self.gia.setText(str(e))

    def _luu(self, thong_bao=True):
        key = self.dang_chon()
        if not key or self.viec: return False
        try:
            media.luu_prompt(self.da, *key, self.mo_ta.toPlainText())
            self._draft.pop(self._key_prompt, None)
            if thong_bao:
                self.nap(self.da); self.da_doi.emit()
                self.thong_bao.setText("Đã lưu prompt.")
            else:
                self._nut()
            return True
        except Exception as e:
            self.thong_bao.setText(str(e)); return False

    def _chay(self, ten, ham):
        if self.viec: return
        worker = _ViecMedia(ham, self); self.viec = worker
        def xong():
            self.viec = None
            ket_qua = worker.ket_qua
            is_batch = isinstance(ket_qua, dict) and ket_qua.get("batch")
            if is_batch:
                self.ds.blockSignals(True)
                for i in range(self.ds.count()):
                    item = self.ds.item(i)
                    if item.data(Qt.UserRole)["key"] in ket_qua["done"]:
                        item.setCheckState(Qt.Unchecked)
                self.ds.blockSignals(False)
                for key in ket_qua["saved"]: self._draft.pop((self._du_an, key), None)
            self._dung_lo = None
            self.nap(self.da); self.dang_chay.emit(False); self.da_doi.emit()
            if is_batch:
                self.thong_bao.setText(f"Đã tạo {len(ket_qua['done'])}/{ket_qua['total']} ảnh. "
                                      "Các mục chưa xong vẫn được tick; ảnh mới chờ ông duyệt.\n" + "\n".join(ket_qua["errors"]))
            else:
                self.thong_bao.setText(worker.loi or ("Đã lưu ảnh mẫu. Sửa prompt nếu cần rồi bấm Tạo ảnh."
                                  if ten == "Thêm ảnh mẫu" else ten + " xong. Ông xem ảnh rồi duyệt."))
            worker.deleteLater()
        worker.finished.connect(xong)
        self.tien_do.setRange(0, 0)
        self._nut(); self.thong_bao.setText(ten + "…"); self.dang_chay.emit(True); worker.start()

    def da_tick(self):
        return [self.ds.item(i).data(Qt.UserRole)["key"] for i in range(self.ds.count())
                if self.ds.item(i).checkState() == Qt.Checked]

    def _nut_chon(self):
        busy = self.viec is not None
        keys = self.da_tick()
        hidden = sum(self.ds.item(i).isHidden() and self.ds.item(i).checkState() == Qt.Checked
                     for i in range(self.ds.count()))
        self.n_tao_chon.setText(f"Tạo ảnh đã chọn ({len(keys)})")
        self.n_tao_chon.setEnabled(bool(keys) and not busy)
        self.n_chon_hien.setEnabled(bool(self.ds.count()) and not busy)
        self.n_bo_chon.setEnabled(bool(keys) and not busy)
        self.n_dung_lo.setVisible(busy and self._dung_lo is not None)
        self.n_dung_lo.setEnabled(bool(self._dung_lo) and not self._dung_lo.is_set())
        self.dem_chon.setText(f"{len(keys)} đã tick" + (f" · {hidden} đang ẩn bởi bộ lọc" if hidden else "")
                             if keys else "Tick ô trên thẻ để vẽ nhiều mục.")

    def _tick(self, checked):
        if self.viec: return
        self.ds.blockSignals(True)
        for i in range(self.ds.count()):
            item = self.ds.item(i)
            if not checked or not item.isHidden():
                item.setCheckState(Qt.Checked if checked else Qt.Unchecked)
        self.ds.blockSignals(False); self._nut_chon()

    def _tao_da_chon(self):
        if self.viec or not self.da: return
        keys = self.da_tick()
        if not keys: return
        da = self.da
        try:
            jobs = [(key, self._draft.get((self._du_an, key), media.tim_muc(da, *key).get("mo_ta_hinh", "")).strip(),
                     media.tim_muc(da, *key).get("ten", key[1])) for key in keys]
            if any(not prompt for _, prompt, _ in jobs):
                raise ValueError("Có mục đang tick chưa có prompt. Điền mô tả trước khi tạo.")
            provider = lay_media(da.ch, da)
            prices = [provider.uoc_tinh("anh", so_tham_chieu=len(media.anh_mau_dau_vao(da, *key))) for key in keys]
        except Exception as e:
            self.thong_bao.setText(str(e)); return
        if da.ch.get("hinh_video", {}).get("nha_cung_cap") != "mock":
            cost = f"Tổng ước tính: {sum(prices):.4f} USD."
            if any(p == 0 for p in prices): cost += " Có mục chưa đặt giá/theo gói; trần ngân sách chưa tính đủ phần này."
            names = "\n".join(f"• {name} ({key[1]})" for key, _, name in jobs)
            if QMessageBox.question(self, "Tạo ảnh đã chọn", f"Vẽ lần lượt {len(jobs)} mục:\n{names}\n\n{cost}\n"
                "Dùng prompt đang sửa và mẫu riêng từng mục. Mục đã có ảnh sẽ tạo thêm phiên bản; "
                "lượt đang chờ sẽ được hỏi tiếp. Không tự duyệt ảnh.\nTiếp tục?",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No) != QMessageBox.Yes: return
        stop = self._dung_lo = threading.Event()
        def run():
            result = {"batch": True, "done": [], "saved": [], "errors": [], "total": len(jobs)}
            for i, (key, prompt, name) in enumerate(jobs):
                if stop.is_set(): break
                self.tien_do_lo.emit(i, len(jobs), f"Đang vẽ {i + 1}/{len(jobs)}: {name}")
                try:
                    media.luu_prompt(da, *key, prompt)
                    result["saved"].append(key)
                    media.tao_anh(da, *key)
                    result["done"].append(key)
                except Exception as e:
                    result["errors"].append(f"{name}: {e}")
                    if isinstance(e, VuotNganSach): break
                self.tien_do_lo.emit(i + 1, len(jobs), f"Đã xử lý {i + 1}/{len(jobs)} mục")
            return result
        self._chay("Tạo ảnh đã chọn", run)

    def _hien_tien_do_lo(self, done, total, message):
        if self.viec is None: return
        self.tien_do.setRange(0, total); self.tien_do.setValue(done)
        self.thong_bao.setText(message)

    def _dung_tao_lo(self):
        if self._dung_lo:
            self._dung_lo.set(); self._nut_chon()
            self.thong_bao.setText("Sẽ dừng sau ảnh đang xử lý; không gửi thêm mục tiếp theo.")

    def _tao(self):
        if not self._luu(False): return
        da, key = self.da, self.dang_chon()
        if da.ch.get("hinh_video", {}).get("nha_cung_cap") != "mock":
            if QMessageBox.question(self, "Tạo ảnh", self.gia.text() + "\nChỉ tạo ảnh cho " + self.ten.text() +
                ". Giá thực tế theo nhà cung cấp; khi chưa đặt giá, trần ngân sách chưa tính được phần ảnh.\nTiếp tục?",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No) != QMessageBox.Yes:
                self.nap(self.da); self.da_doi.emit(); return
        self._chay("Tạo ảnh", lambda: media.tao_anh(da, *key))

    def _nhap(self):
        if self.viec or not self.dang_chon(): return
        p, _ = QFileDialog.getOpenFileName(self, "Nhập ảnh tham chiếu", "", "Ảnh (*.png *.jpg *.jpeg *.webp)")
        if p and self._luu(False):
            da, key = self.da, self.dang_chon()
            self._chay("Nhập ảnh", lambda: media.nhap_anh(da, *key, Path(p)))

    def _duyet(self):
        if self.viec or not self.dang_chon() or self._dirty() or self._xem_mau: return
        try:
            media.duyet_anh(self.da, *self.dang_chon()); self.nap(self.da); self.da_doi.emit()
            self.thong_bao.setText("Đã duyệt ảnh.")
        except Exception as e: self.thong_bao.setText(str(e))

    def _them_mau(self):
        if self.viec or not self.dang_chon(): return
        paths, _ = QFileDialog.getOpenFileNames(self, "Chọn ảnh mẫu hướng dẫn AI vẽ", str(self.da.p("media")),
                                               "Ảnh (*.png *.jpg *.jpeg *.webp)")
        if paths:
            da, key = self.da, self.dang_chon()
            self._chay("Thêm ảnh mẫu", lambda: media.them_anh_mau(da, *key, [Path(p) for p in paths]))

    def _go_mau(self):
        item = self.mau.currentItem()
        if self.viec or not item or not self.dang_chon(): return
        try:
            media.go_anh_mau(self.da, *self.dang_chon(), item.data(Qt.UserRole)["id"])
            self.nap(self.da); self.da_doi.emit()
            self.thong_bao.setText("Đã gỡ mẫu khỏi lần tạo tiếp theo. Các ảnh thành phẩm vẫn được giữ lại.")
        except Exception as e: self.thong_bao.setText(str(e))

    def _cap_nhat_mau(self):
        if self._xem_mau:
            self._hien_mau()
        self._nut()

    def _hien_mau(self):
        item = self.mau.currentItem()
        if not item: return
        try:
            b = item.data(Qt.UserRole)
            self.anh.dat(doc_anh(duong_dan_media(self.da, b["file"])))
            self.thong_bao.setText("Đang xem ảnh mẫu đầu vào: " + b.get("ten", "") + ". Bấm Xem kết quả để quay lại.")
        except Exception as e: self.thong_bao.setText(str(e))

    def _xem_anh_mau(self):
        if self.viec or not self.mau.currentItem(): return
        self._xem_mau = not self._xem_mau
        self.n_xem_mau.setText("Xem kết quả" if self._xem_mau else "Xem mẫu")
        if self._xem_mau: self._hien_mau()
        else:
            self.anh.dat(doc_anh(self._path)); self.thong_bao.clear()
        self._nut()

    def _chon_ban(self, *_):
        if self.viec or not self.dang_chon() or not self.ban_anh.currentData(): return
        try:
            media.chon_ban(self.da, *self.dang_chon(), "anh", self.ban_anh.currentData())
            self.nap(self.da); self.da_doi.emit()
        except Exception as e: self.thong_bao.setText(str(e))

    def _bo_luot(self):
        if self.viec or not self.dang_chon(): return
        if QMessageBox.question(self, "Bắt đầu lượt mới", "Lượt cũ có thể vẫn chạy hoặc đã tính phí. "
            "Ông đã kiểm tra lịch sử và muốn bỏ lượt chờ trên máy? Lần bấm Tạo ảnh tiếp theo có thể tính phí lần nữa.",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No) != QMessageBox.Yes: return
        try:
            media.bo_luot_cho(self.da, *self.dang_chon()); self.nap(self.da)
            self.thong_bao.setText("Đã bỏ lượt chờ. Bấm Tạo ảnh khi muốn gửi lượt mới.")
        except Exception as e: self.thong_bao.setText(str(e))
