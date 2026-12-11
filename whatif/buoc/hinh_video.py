"""Làm ảnh tham chiếu, khung hình và clip từng cảnh; mỗi hàm là một thao tác người dùng.

Giữ các phiên bản, duyệt ảnh có dấu nội dung, và lưu đầu việc trước khi gọi provider.
Không tự chạy bước tiếp theo hoặc tự tạo lại yêu cầu trả phí.
"""
from __future__ import annotations

import functools
import hashlib
import json
import math
import re
import shutil
import subprocess
import threading
import time
import uuid
from pathlib import Path

from ..config import LoiCauHinh
from ..project import DuAn
from .giong import _chu_ky

PHONG_CACH = "Original 2D cel-shaded animation, clean outlines, expressive characters, detailed Vietnamese backgrounds, coherent colors."
_KHOA: dict[str, threading.RLock] = {}
_KHOA_GOC = threading.Lock()


def _ghi(ham):
    @functools.wraps(ham)
    def goi(da, *a, **kw):
        with _KHOA_GOC:
            khoa = _KHOA.setdefault(str(da.thu_muc.resolve()), threading.RLock())
        with khoa:
            # Dialog/worker có thể giữ DuAn khác nhau. Nạp bản mới trước khi sửa.
            da._kh = None
            return ham(da, *a, **kw)
    return goi


def _hash(obj) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


def _hash_file(p: Path) -> str:
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def duong_dan_media(da: DuAn, ten: str) -> Path:
    """Chỉ cho metadata trỏ đến file bên trong dự án."""
    p = da.p(str(ten)).resolve()
    try:
        p.relative_to(da.thu_muc.resolve())
    except ValueError as e:
        raise LoiCauHinh("Đường dẫn media nằm ngoài dự án.") from e
    return p


def tim_muc(da: DuAn, loai: str, ma: str) -> dict:
    if loai not in ("nhan_vat", "dao_cu", "canh") or not re.fullmatch(r"[A-Za-z0-9_-]+", ma):
        raise LoiCauHinh("Loại hoặc mã cảnh/nhân vật/đạo cụ không hợp lệ.")
    for x in da.kh.get(loai, []):
        if x.get("id") == ma:
            return x
    raise LoiCauHinh(f"Không tìm thấy {loai}: {ma}.")


def cac_ban(da: DuAn, loai: str, ma: str, kenh: str = "anh") -> list[dict]:
    if kenh not in ("anh", "video"):
        raise LoiCauHinh("Loại phiên bản không hợp lệ.")
    return tim_muc(da, loai, ma).get("media", {}).get(kenh, [])


def ban_dang_chon(da: DuAn, loai: str, ma: str, kenh: str = "anh") -> dict | None:
    media = tim_muc(da, loai, ma).get("media", {})
    return next((b for b in cac_ban(da, loai, ma, kenh) if b["id"] == media.get(kenh + "_chon")), None)


def _mock(da: DuAn) -> bool:
    return da.ch.get("hinh_video", {}).get("nha_cung_cap", "fal") == "mock"


def _style(da: DuAn) -> str:
    return str(da.ch.get("hinh_video", {}).get("phong_cach", PHONG_CACH)).strip()


def video_tu_prompt(da: DuAn) -> bool:
    """Dự án/cấu hình cũ tiếp tục dùng ảnh; chỉ đổi khi người dùng chọn."""
    return da.ch.get("hinh_video", {}).get("video_dau_vao", "anh") == "prompt"


def video_giong_ai(da: DuAn) -> bool:
    """Âm thanh sinh cùng video là lựa chọn riêng; cấu hình cũ vẫn ghép TTS."""
    return da.ch.get("hinh_video", {}).get("video_am_thanh", "tts") == "ai"


_KHONG_LOI = "Không thêm lời thoại hay lời thuyết minh; giọng đọc sẽ được ghép riêng."
_DAU_LOI = "ÂM THANH VÀ LỜI ĐỌC (tự cập nhật từ lời đọc của cảnh):"
_CUOI_LOI = "KẾT THÚC LỜI ĐỌC CỦA CẢNH."

_TEN_CAM_XUC = {"nhe_nhang": "nhẹ nhàng", "cang_thang": "căng thẳng", "buon": "buồn",
                "hung_trang": "hùng tráng", "bat_ngo": "bất ngờ", "binh_thuong": "bình thường"}


def _chi_dao_dien_xuat(c: dict) -> str:
    """Chỉ thêm chỉ đạo đã phân tích; không đổi prompt/hash của kế hoạch cũ."""
    dien = c.get("dien_xuat")
    if not isinstance(dien, str) or not dien.strip():
        return ""
    cam = _TEN_CAM_XUC.get(c.get("cam_xuc"))
    return "DIỄN XUẤT TRONG CẢNH:\n" + (f"Sắc thái cảnh: {cam}.\n" if cam else "") + dien.strip()


def _motion_co_dien_xuat(c: dict) -> str:
    motion = str(c.get("motion_prompt", "")).strip()
    dien = _chi_dao_dien_xuat(c)
    return motion + "\n\n" + dien if dien else motion


def _bo_khoi_loi_doc(prompt: str) -> str:
    # Chỉ bỏ phần do tool quản lý, giữ phần người dùng sửa trước/sau khối này.
    return re.sub(re.escape(_DAU_LOI) + r".*?" + re.escape(_CUOI_LOI), "", prompt,
                  flags=re.DOTALL).strip()


def _them_loi_doc(da: DuAn, sceneid: str, prompt: str) -> str:
    c = tim_muc(da, "canh", sceneid)
    # Loại đúng chỉ dẫn cũ của tool khi đổi chế độ; không sửa mô tả hình của người dùng.
    hinh = _bo_khoi_loi_doc(prompt).replace(_KHONG_LOI, "").strip()
    loi = str(c.get("loi_doc", "")).strip()
    cach_doc = c.get("giong_doc")
    huong_dan_doc = ("\nCách thể hiện giọng kể (chỉ dẫn, không đọc thành lời):\n" + cach_doc.strip()
                     if isinstance(cach_doc, str) and cach_doc.strip() else "")
    return hinh + "\n\n" + _DAU_LOI + (
        "\nTạo cả hình ảnh và giọng kể tiếng Việt trong cùng video. Một người dẫn chuyện ngoài khung hình "
        "đọc rõ ràng, tự nhiên, đúng nguyên văn lời bên dưới và đọc hết trong thời lượng clip. "
        "Không để nhân vật tự nói, không thêm câu khác, không dịch, không đọc các chỉ dẫn hay tiêu đề. "
        "Không chèn phụ đề; không dùng nhạc hoặc hiệu ứng lấn át lời đọc." + huong_dan_doc +
        "\nLời đọc nguyên văn:\n" + loi + "\n" + _CUOI_LOI)


def prompt_video_mac_dinh(da: DuAn, sceneid: str) -> str:
    """Ghép một prompt video đủ cảnh, hành động và thiết kế, không cần ảnh mẫu."""
    c = tim_muc(da, "canh", sceneid)
    noi_dung = ["PHONG CÁCH HÌNH ẢNH:\n" + _style(da)]
    for loai, ten in (("nhan_vat", "NHÂN VẬT TRONG CẢNH"), ("dao_cu", "ĐẠO CỤ TRONG CẢNH")):
        muc = [tim_muc(da, loai, ma) for ma in dict.fromkeys(c.get(loai, []))]
        if muc:
            noi_dung.append(ten + ":\n" + "\n".join(
                f"- {x.get('ten', x['id'])} ({x['id']}): {str(x.get('mo_ta_hinh', '')).strip()}"
                for x in muc))
    noi_dung.append("BỐI CẢNH VÀ BỐ CỤC:\n" + str(c.get("keyframe_prompt", "")).strip())
    noi_dung.append("HÀNH ĐỘNG VÀ MÁY QUAY:\n" + str(c.get("motion_prompt", "")).strip())
    dien = _chi_dao_dien_xuat(c)
    if dien:
        noi_dung.append(dien)
    noi_dung.append("Tạo một cảnh video liền mạch, khung ngang 16:9. Giữ thiết kế nhân vật và đạo cụ "
                    "nhất quán trong clip; thể hiện các mô tả theo phong cách đã chọn ở đầu prompt. "
                    "Không chia ô truyện, không chèn chữ, phụ đề, logo hoặc watermark. "
                    + _KHONG_LOI)
    prompt = "\n\n".join(noi_dung)
    return _them_loi_doc(da, sceneid, prompt) if video_giong_ai(da) else prompt


def prompt_video_day_du(da: DuAn, sceneid: str) -> str:
    c = tim_muc(da, "canh", sceneid)
    prompt = c.get("video_prompt")
    if prompt is None:
        return prompt_video_mac_dinh(da, sceneid)
    if not isinstance(prompt, str) or not prompt.strip():
        raise LoiCauHinh("Prompt video không được để trống.")
    return _them_loi_doc(da, sceneid, prompt) if video_giong_ai(da) else prompt.strip()


@_ghi
def luu_prompt_video(da: DuAn, sceneid: str, prompt: str) -> None:
    """Lưu sửa tay; giữ chế độ ghép tự động nếu nội dung vẫn là bản mặc định."""
    if not isinstance(prompt, str) or not prompt.strip():
        raise LoiCauHinh("Prompt video không được để trống.")
    c = tim_muc(da, "canh", sceneid)
    mac_dinh = prompt_video_mac_dinh(da, sceneid)
    if video_giong_ai(da):
        prompt = _bo_khoi_loi_doc(prompt).replace(_KHONG_LOI, "").strip()
        mac_dinh = _bo_khoi_loi_doc(mac_dinh)
        if not prompt:
            raise LoiCauHinh("Prompt video cần mô tả cảnh ngoài phần lời đọc tự cập nhật.")
    if prompt.strip() == mac_dinh:
        c.pop("video_prompt", None)
    else:
        c["video_prompt"] = prompt.strip()
    da.luu()


def _chon_tham_chieu(canh: dict, gia_tri: dict) -> dict[str, list[str]]:
    """Kiểm lựa chọn trước khi ghi; thứ tự gửi ảnh luôn theo danh sách cảnh."""
    if not isinstance(gia_tri, dict) or set(gia_tri) != {"nhan_vat", "dao_cu"}:
        raise LoiCauHinh("Ảnh tham chiếu cần có danh sách nhân vật và đạo cụ.")
    ra = {}
    for loai in ("nhan_vat", "dao_cu"):
        ids = gia_tri[loai]
        if not isinstance(ids, list) or any(not isinstance(ma, str) for ma in ids):
            raise LoiCauHinh("Ảnh tham chiếu phải là danh sách mã nhân vật/đạo cụ.")
        co_trong_canh = list(dict.fromkeys(canh.get(loai, [])))
        if any(ma not in co_trong_canh for ma in ids):
            raise LoiCauHinh("Chỉ chọn ảnh tham chiếu của nhân vật/đạo cụ có trong cảnh.")
        ra[loai] = [ma for ma in co_trong_canh if ma in ids]
    return ra


def tham_chieu_anh(da: DuAn, ma: str) -> dict[str, list[str]]:
    """Dự án cũ dùng mọi ảnh; hai danh sách rỗng là chủ động chỉ dùng mô tả."""
    canh = tim_muc(da, "canh", ma)
    mac_dinh = {loai: list(canh.get(loai, [])) for loai in ("nhan_vat", "dao_cu")}
    return _chon_tham_chieu(canh, canh.get("tham_chieu_anh", mac_dinh))


def _mo_ta_khong_anh(da: DuAn, canh: dict) -> list[tuple[str, str, str, str]]:
    chon = tham_chieu_anh(da, canh["id"])
    ra = []
    for loai in ("nhan_vat", "dao_cu"):
        for ma in dict.fromkeys(canh.get(loai, [])):
            if ma not in chon[loai]:
                muc = tim_muc(da, loai, ma)
                ra.append((loai, ma, muc.get("ten", ma), muc.get("mo_ta_hinh", "")))
    return ra


def _refs(da: DuAn, canh: dict) -> list[tuple[dict, dict, Path]]:
    ra = []
    chon = tham_chieu_anh(da, canh["id"])
    for loai in ("nhan_vat", "dao_cu"):
        for ma in chon[loai]:
            muc = tim_muc(da, loai, ma)
            b = ban_dang_chon(da, loai, ma)
            if not b or not anh_da_duyet(da, loai, ma):
                raise LoiCauHinh(f"Cần tạo/chọn và duyệt ảnh tham chiếu: {muc.get('ten', ma)} ({ma}).")
            if b.get("mock") and not _mock(da):
                raise LoiCauHinh(f"Ảnh tham chiếu {ma} là ảnh thử. Chọn ảnh thật trước khi gọi AI.")
            ra.append((muc, b, duong_dan_media(da, b["file"])))
    return ra


def _dau_anh(da: DuAn, loai: str, ma: str) -> str:
    muc = tim_muc(da, loai, ma)
    prompt = muc.get("keyframe_prompt" if loai == "canh" else "mo_ta_hinh", "")
    refs = ([(x["id"], b["id"], _hash_file(p)) for x, b, p in _refs(da, muc)] if loai == "canh"
            else [(b["id"], _hash_file(p)) for b, p in _mau_paths(da, loai, ma)])
    noi_dung = [loai, ma, prompt, _style(da), refs]
    if loai == "canh":
        mo_ta = _mo_ta_khong_anh(da, muc)
        # Không đổi dấu của dự án cũ khi vẫn dùng tất cả ảnh tham chiếu.
        if mo_ta:
            noi_dung.append(mo_ta)
    return _hash(noi_dung)


def anh_mau_dau_vao(da: DuAn, loai: str, ma: str) -> list[dict]:
    if loai not in ("nhan_vat", "dao_cu"):
        raise LoiCauHinh("Ảnh mẫu đầu vào dùng cho nhân vật hoặc đạo cụ.")
    return tim_muc(da, loai, ma).get("media", {}).get("anh_mau_dau_vao", [])


def _mau_paths(da, loai, ma):
    result = []
    for b in anh_mau_dau_vao(da, loai, ma):
        p = duong_dan_media(da, b["file"])
        _kiem_anh(p, loai)
        if _hash_file(p) != b.get("file_hash"):
            raise LoiCauHinh("File ảnh mẫu đã thay đổi. Gỡ mẫu và thêm lại trước khi tạo ảnh.")
        if b.get("mock") and not _mock(da):
            raise LoiCauHinh("Ảnh mẫu là ảnh thử. Chọn ảnh mẫu thật trước khi gọi AI.")
        result.append((b, p))
    return result


@_ghi
def them_anh_mau(da: DuAn, loai: str, ma: str, sources: list[Path]) -> None:
    cu = anh_mau_dau_vao(da, loai, ma)
    if not sources: return
    if len(cu) + len(sources) > 4:
        raise LoiCauHinh("Mỗi nhân vật/đạo cụ dùng tối đa 4 ảnh mẫu. Gỡ bớt mẫu trước khi thêm.")
    paths = [Path(s) for s in sources]
    for p in paths: _kiem_anh(p, loai)
    moi = []
    for source in paths:
        vid = uuid.uuid4().hex
        p = duong_dan_media(da, f"media/{loai}/{ma}/mau_dau_vao/{vid}{source.suffix.lower()}")
        p.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, p)
        mock = any(b.get("mock") and duong_dan_media(da, b["file"]) == source.resolve()
                   for k in ("nhan_vat", "dao_cu", "canh") for x in da.kh.get(k, [])
                   for b in x.get("media", {}).get("anh", []))
        moi.append({"id": vid, "ten": source.name, "file": da.tuong_doi(p),
                    "file_hash": _hash_file(p), "mock": bool(mock)})
    m = tim_muc(da, loai, ma).setdefault("media", {})
    m["anh_mau_dau_vao"] = cu + moi
    m.pop("anh_duyet", None)
    da.luu()


@_ghi
def go_anh_mau(da: DuAn, loai: str, ma: str, sample_id: str) -> None:
    cu = anh_mau_dau_vao(da, loai, ma)
    if not any(b["id"] == sample_id for b in cu):
        raise LoiCauHinh("Không tìm thấy ảnh mẫu đã chọn.")
    m = tim_muc(da, loai, ma).setdefault("media", {})
    m["anh_mau_dau_vao"] = [b for b in cu if b["id"] != sample_id]
    m.pop("anh_duyet", None)
    # Giữ file mẫu để truy lại các phiên bản đã tạo; chỉ bỏ khỏi lần tạo kế tiếp.
    da.luu()


def anh_da_duyet(da: DuAn, loai: str, ma: str) -> bool:
    muc = tim_muc(da, loai, ma)
    b = ban_dang_chon(da, loai, ma)
    if not b or muc.get("media", {}).get("anh_duyet") != b["id"]:
        return False
    try:
        p = duong_dan_media(da, b["file"])
        return (p.is_file() and b.get("dau") == _dau_anh(da, loai, ma)
                and b.get("file_hash") == _hash_file(p))
    except (OSError, LoiCauHinh):
        return False


@_ghi
def luu_prompt(da: DuAn, loai: str, ma: str, prompt: str, motion: str | None = None,
               *, tham_chieu: dict | None = None) -> None:
    muc = tim_muc(da, loai, ma)
    field = "keyframe_prompt" if loai == "canh" else "mo_ta_hinh"
    if not prompt.strip():
        raise LoiCauHinh("Mô tả hình không được để trống.")
    chon = None
    if tham_chieu is not None:
        if loai != "canh":
            raise LoiCauHinh("Chỉ chọn ảnh tham chiếu trong từng cảnh.")
        chon = _chon_tham_chieu(muc, tham_chieu)
        cu = tham_chieu_anh(da, ma)
    # Kiểm hết đầu vào trước khi sửa để lỗi lựa chọn không làm lưu dở prompt.
    if chon is not None:
        muc["tham_chieu_anh"] = chon
        if chon != cu:
            muc.setdefault("media", {}).pop("anh_duyet", None)
    if muc.get(field) != prompt.strip():
        muc[field] = prompt.strip()
        muc.setdefault("media", {}).pop("anh_duyet", None)
    if loai == "canh" and motion is not None:
        muc["motion_prompt"] = motion.strip()
    da.luu()


def _kiem_anh(p: Path, loai: str, *, kiem_ty_le: bool = True) -> None:
    if p.suffix.lower() not in (".png", ".jpg", ".jpeg", ".webp"):
        raise LoiCauHinh("Chỉ nhận ảnh PNG, JPEG hoặc WebP.")
    if not p.is_file() or p.stat().st_size > 15 * 1024 * 1024:
        raise LoiCauHinh("Ảnh không tồn tại hoặc lớn hơn 15 MB.")
    from PySide6.QtGui import QImage
    img = QImage(str(p))
    if img.isNull():
        raise LoiCauHinh("File không phải ảnh hợp lệ.")
    if kiem_ty_le and loai == "canh" and abs(img.width() / img.height() - 16 / 9) > 0.03:
        raise LoiCauHinh("Ảnh cảnh chưa đúng tỉ lệ 16:9, ví dụ 1280×720. "
                         "Hãy tạo hoặc nhập một bản 16:9 rồi duyệt ảnh đó.")


def _khoa_viec(da: DuAn, dau: str) -> str:
    # Giá xác nhận chỉ dùng chặn tăng giá, không làm sinh một yêu cầu tạo mới.
    cau_hinh = dict(da.ch.get("hinh_video", {}))
    if cau_hinh.get("video_dau_vao") == "anh":
        # Mặc định cũ không có trường này, vẫn tìm đúng yêu cầu ảnh đang chờ.
        cau_hinh.pop("video_dau_vao")
    if cau_hinh.get("video_am_thanh") == "tts":
        # Lưu lựa chọn mặc định không làm mất biên nhận đã có từ phiên bản cũ.
        cau_hinh.pop("video_am_thanh")
    if "apimart" in cau_hinh:
        cau_hinh["apimart"] = {k: v for k, v in cau_hinh["apimart"].items() if k != "gia_da_xac_nhan_usd"}
    return _hash([dau, cau_hinh])


def _moi(da: DuAn, loai: str, ma: str, kenh: str, dau: str) -> dict:
    muc = tim_muc(da, loai, ma)
    khoa = _khoa_viec(da, dau)
    cho = muc.setdefault("media", {}).setdefault("dang_cho", {}).setdefault(kenh, {})
    if khoa not in cho:
        vid = time.strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:10]
        folder = Path("media") / loai / ma
        cho[khoa] = {"id": vid, "file": (folder / (vid + (".png" if kenh == "anh" else ".mp4"))).as_posix(),
                     "job": (folder / (vid + ".job.json")).as_posix(), "dau": dau, "khoa": khoa}
        da.luu()
    return cho[khoa]


def _xong(da: DuAn, loai: str, ma: str, kenh: str, viec: dict, record: dict) -> dict:
    media = tim_muc(da, loai, ma).setdefault("media", {})
    media.setdefault(kenh, []).append(record)
    media[kenh + "_chon"] = record["id"]
    if kenh == "anh":
        media.pop("anh_duyet", None)
    media.get("dang_cho", {}).get(kenh, {}).pop(viec.get("khoa"), None)
    da.luu()
    return record


def _provider(da: DuAn):
    from ..providers.fal_media import lay_media
    return lay_media(da.ch, da)


@_ghi
def bo_luot_cho(da: DuAn, loai: str, ma: str, kenh: str = "anh") -> None:
    """Bỏ liên kết đầu việc sau khi người dùng xác nhận; giữ receipt và chi phí.

    Không hủy công việc trên máy chủ và không hoàn tiền. Lần Tạo kế tiếp là yêu cầu mới.
    """
    if kenh not in ("anh", "video"):
        raise LoiCauHinh("Loại đầu việc không hợp lệ.")
    media = tim_muc(da, loai, ma).setdefault("media", {})
    pending = media.get("dang_cho", {}).pop(kenh, {})
    if pending:
        media.setdefault("luot_bo_qua", []).extend({**v, "kenh": kenh} for v in pending.values())
        da.luu()
        da.ghi(f"Đã bỏ liên kết lượt {kenh} đang chờ của {ma}. Lần tạo sau sẽ gửi yêu cầu mới; giữ lịch sử cũ.")


@_ghi
def nhap_anh(da: DuAn, loai: str, ma: str, source: Path) -> dict:
    source = Path(source)
    _kiem_anh(source, loai)
    dau = _dau_anh(da, loai, ma)
    vid = time.strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:10]
    p = duong_dan_media(da, (Path("media") / loai / ma / (vid + source.suffix.lower())).as_posix())
    p.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, p)
    muc = tim_muc(da, loai, ma)
    record = {"id": vid, "file": da.tuong_doi(p), "prompt": muc.get("keyframe_prompt" if loai == "canh" else "mo_ta_hinh", ""),
              "mock": False, "nguon": "nhap", "dau": dau, "file_hash": _hash_file(p)}
    return _xong(da, loai, ma, "anh", {}, record)


@_ghi
def tao_anh(da: DuAn, loai: str, ma: str) -> dict:
    muc = tim_muc(da, loai, ma)
    raw = str(muc.get("keyframe_prompt" if loai == "canh" else "mo_ta_hinh", "")).strip()
    if not raw or raw == "mock frame":
        raise LoiCauHinh("Cần mô tả hình cụ thể trước khi tạo ảnh.")
    refs = _refs(da, muc) if loai == "canh" else []
    mau = _mau_paths(da, loai, ma) if loai != "canh" else []
    prompt = _style(da) + "\n" + raw
    if loai == "canh":
        mo_ta = _mo_ta_khong_anh(da, muc)
        if mo_ta:
            prompt += ("\nCharacters and props without reference images (descriptions only):\n" + "\n".join(
                f"{ten} ({ma}): {mo_ta_hinh}" for _, ma, ten, mo_ta_hinh in mo_ta)
                + "\nApply the shared art style above to these identities, simplifying details as needed. "
                  "Use their distinguishing colors, hair or accessories, and follow the scene's action and poses.")
        if refs:
            prompt += "\nReference images, in order:\n" + "\n".join(
                f"Image {i + 1}: {x.get('ten', x['id'])} ({x['id']}). Preserve its identity and design."
                for i, (x, _, _) in enumerate(refs))
        prompt += "\nOne cinematic 16:9 scene, no panels, no captions, no watermark."
    else:
        if mau:
            prompt += ("\nThe attached input references depict this character/object. Preserve its distinctive "
                       "identity and facial features/design. Apply the age, clothing, pose and other changes "
                       "explicitly requested above. Do not copy reference backgrounds, captions or extra people.")
        prompt += ("\nSingle full-body character reference, neutral three-quarter standing pose, entire body visible, "
                   if loai == "nhan_vat" else "\nSingle prop reference, entire object visible, three-quarter view, ")
        prompt += "plain light background, consistent design, no captions, no watermark."
    dau = _dau_anh(da, loai, ma)
    viec = _moi(da, loai, ma, "anh", dau)
    p = duong_dan_media(da, viec["file"])
    provider = _provider(da)
    ra = provider.tao_anh(prompt, [p for _, _, p in refs] + [p for _, p in mau], p, duong_dan_media(da, viec["job"]))
    ra = duong_dan_media(da, da.tuong_doi(ra))
    # Giữ cả kết quả AI sai tỉ lệ để người dùng xem; chỉ chặn ở bước duyệt.
    _kiem_anh(ra, loai, kiem_ty_le=False)
    record = {"id": viec["id"], "file": da.tuong_doi(ra), "prompt": raw, "prompt_gui": prompt,
              "mock": _mock(da), "nguon": provider.ten, "dau": dau, "file_hash": _hash_file(ra)}
    if mau: record["anh_mau_dau_vao"] = [dict(b) for b, _ in mau]
    da.ghi(f"Đã tạo ảnh {ma}. Chờ ông chọn và duyệt ảnh.")
    return _xong(da, loai, ma, "anh", viec, record)


@_ghi
def chon_ban(da: DuAn, loai: str, ma: str, kenh: str, version_id: str) -> None:
    if not any(b["id"] == version_id for b in cac_ban(da, loai, ma, kenh)):
        raise LoiCauHinh("Không tìm thấy phiên bản đã chọn.")
    tim_muc(da, loai, ma).setdefault("media", {})[kenh + "_chon"] = version_id
    da.luu()


@_ghi
def duyet_anh(da: DuAn, loai: str, ma: str) -> None:
    b = ban_dang_chon(da, loai, ma)
    if not b:
        raise LoiCauHinh("Chưa chọn ảnh để duyệt.")
    p = duong_dan_media(da, b["file"])
    _kiem_anh(p, loai)
    if b.get("dau") != _dau_anh(da, loai, ma) or b.get("file_hash") != _hash_file(p):
        raise LoiCauHinh("Ảnh được tạo từ mô tả/tham chiếu cũ hoặc file đã đổi. Tạo hoặc nhập ảnh mới trước khi duyệt.")
    if b.get("mock") and not _mock(da):
        raise LoiCauHinh("Ảnh thử chỉ được duyệt trong Chế độ thử. Hãy tạo hoặc nhập ảnh thật.")
    tim_muc(da, loai, ma).setdefault("media", {})["anh_duyet"] = b["id"]
    da.luu()


def giong_hien_tai(da: DuAn, sceneid: str) -> bool:
    c = tim_muc(da, "canh", sceneid)
    try:
        return (bool(c.get("am_thanh")) and duong_dan_media(da, c["am_thanh"]).is_file()
                and c.get("am_thanh_ky") == _chu_ky(da.ch, c.get("loi_doc", ""))
                and math.isfinite(float(c.get("thoi_luong", 0))) and float(c.get("thoi_luong", 0)) > 0)
    except (LoiCauHinh, ValueError, TypeError):
        return False


def giay_goi_y(da: DuAn, sceneid: str) -> int:
    if video_giong_ai(da):
        # Ước lượng cho tiếng Việt, không cần tạo TTS để biết độ dài trước.
        c = tim_muc(da, "canh", sceneid)
        loi = str(c.get("loi_doc", ""))
        de_xuat = c.get("thoi_luong_goi_y")
        de_xuat = de_xuat if type(de_xuat) is int and 5 <= de_xuat <= 15 else 0
        return max(5, math.ceil(len(loi.split()) / 3) + 1, de_xuat)
    if not giong_hien_tai(da, sceneid):
        return 5
    return max(1, math.ceil(float(tim_muc(da, "canh", sceneid)["thoi_luong"])))


def _ffmpeg() -> str:
    ff = shutil.which("ffmpeg")
    if not ff:
        try:
            import imageio_ffmpeg
            ff = imageio_ffmpeg.get_ffmpeg_exe()
        except (ImportError, RuntimeError):
            raise LoiCauHinh("Cần FFmpeg để ghép xem trước. Chạy pip install -r requirements.txt hoặc cài FFmpeg.") from None
    return ff


def _do_giay(p: Path) -> float:
    from ..util import thoi_luong_am_thanh
    try:
        seconds = thoi_luong_am_thanh(p)
    except (LoiCauHinh, RuntimeError):
        kq = subprocess.run([_ffmpeg(), "-hide_banner", "-i", str(p)], capture_output=True,
                            text=True, encoding="utf-8", errors="replace", timeout=30,
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", kq.stderr)
        if not m:
            raise LoiCauHinh(f"Không đọc được thời lượng {p.name}.") from None
        seconds = int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3])
    if not math.isfinite(seconds) or seconds <= 0:
        raise LoiCauHinh(f"Thời lượng {p.name} không hợp lệ.")
    return seconds


def _dau_video(da: DuAn, sceneid: str) -> str:
    c = tim_muc(da, "canh", sceneid)
    tu_prompt = video_tu_prompt(da)
    if not tu_prompt:
        b = ban_dang_chon(da, "canh", sceneid)
        if not b or not anh_da_duyet(da, "canh", sceneid):
            raise LoiCauHinh("Cần chọn và duyệt ảnh cảnh hiện tại trước khi tạo video.")
        if b.get("mock") and not _mock(da):
            raise LoiCauHinh("Ảnh cảnh là ảnh thử. Hãy tạo hoặc nhập ảnh thật trước.")
    if video_giong_ai(da):
        if not _mock(da) and da.ch.get("hinh_video", {}).get("video_nha_cung_cap") != "apimart":
            raise LoiCauHinh("Tạo giọng cùng video hiện hỗ trợ APIMart. Chọn APIMart hoặc chế độ ghép giọng riêng.")
        if not str(c.get("loi_doc", "")).strip():
            raise LoiCauHinh("Cần lời đọc của cảnh để AI tạo giọng cùng video.")
        prompt = prompt_video_day_du(da, sceneid) if tu_prompt else _them_loi_doc(
            da, sceneid, _motion_co_dien_xuat(c))
        anh = None if tu_prompt else [b["id"], _hash_file(duong_dan_media(da, b["file"])),
                                     _dau_anh(da, "canh", sceneid)]
        return _hash(["video_giong_ai", "prompt" if tu_prompt else "anh", prompt, c["loi_doc"], anh])
    if not giong_hien_tai(da, sceneid):
        raise LoiCauHinh("Cần tạo giọng cho lời đọc hiện tại và có thời lượng hợp lệ trước khi tạo video.")
    if da.ch.get("giong", {}).get("nha_cung_cap") == "mock" and not _mock(da):
        raise LoiCauHinh("Giọng hiện tại là giọng thử. Chọn giọng thật trước khi tạo video thật.")
    if tu_prompt:
        return _hash(["video_tu_prompt", prompt_video_day_du(da, sceneid), c.get("am_thanh_ky"),
                      _hash_file(duong_dan_media(da, c["am_thanh"]))])
    motion = _motion_co_dien_xuat(c) if _chi_dao_dien_xuat(c) else c.get("motion_prompt", "")
    return _hash([b["id"], _hash_file(duong_dan_media(da, b["file"])), _dau_anh(da, "canh", sceneid),
                  motion, c.get("am_thanh_ky"), _hash_file(duong_dan_media(da, c["am_thanh"]))])


def video_hop_le(da: DuAn, sceneid: str) -> bool:
    b = ban_dang_chon(da, "canh", sceneid, "video")
    if not b:
        return False
    try:
        p = duong_dan_media(da, b["file"])
        return p.is_file() and b.get("dau") == _dau_video(da, sceneid) and b.get("file_hash") == _hash_file(p)
    except (OSError, LoiCauHinh):
        return False


def video_co_task_cu(da: DuAn, sceneid: str, giay: int) -> bool:
    """Đọc biên nhận đúng đầu vào; UI tiếp tục task cũ không phụ thuộc API giá."""
    if da.ch.get("hinh_video", {}).get("video_nha_cung_cap") != "apimart":
        return False
    dau = _hash([_dau_video(da, sceneid), max(5, giay)])
    cho = tim_muc(da, "canh", sceneid).get("media", {}).get("dang_cho", {}).get("video", {})
    viec = cho.get(_khoa_viec(da, dau))
    if not viec:
        return False
    p = duong_dan_media(da, viec["job"])
    if not p.is_file():
        return False
    d = json.loads(p.read_text(encoding="utf-8"))
    return d.get("loai") == "apimart_video" and bool(d.get("task_id") or d.get("output_url") or
        d.get("status") in ("uploading", "upload_unknown", "submitting", "unknown", "failed", "cancelled"))


@_ghi
def tao_video(da: DuAn, sceneid: str, giay: int = 5) -> dict:
    c = tim_muc(da, "canh", sceneid)
    dau = _dau_video(da, sceneid)
    tu_prompt = video_tu_prompt(da)
    motion = prompt_video_day_du(da, sceneid) if tu_prompt else _motion_co_dien_xuat(c)
    if not motion or (not tu_prompt and not str(c.get("motion_prompt", "")).strip()):
        raise LoiCauHinh("Cần mô tả chuyển động trước khi tạo video.")
    if video_giong_ai(da) and not tu_prompt:
        motion = _them_loi_doc(da, sceneid, motion)
    if isinstance(giay, bool) or int(giay) != giay or not 1 <= giay <= 15:
        raise LoiCauHinh("Chọn thời lượng video nguyên từ 1 đến 15 giây.")
    if not _mock(da) and da.ch.get("hinh_video", {}).get("video_nha_cung_cap") == "apimart":
        giay = max(5, giay)
    if not video_giong_ai(da):
        audio_s = _do_giay(duong_dan_media(da, c["am_thanh"]))
        if giay + 0.01 < audio_s:
            raise LoiCauHinh(f"Giọng dài {audio_s:.2f} giây. Chọn clip ít nhất {math.ceil(audio_s)} giây; "
                             "nếu quá 15 giây, tách lời đọc/cảnh trước khi tạo video.")
    b = None if tu_prompt else ban_dang_chon(da, "canh", sceneid)
    viec = _moi(da, "canh", sceneid, "video", _hash([dau, giay]))
    provider = _provider(da)
    ra = provider.tao_video(motion, duong_dan_media(da, b["file"]) if b else None, int(giay),
                            duong_dan_media(da, viec["file"]), duong_dan_media(da, viec["job"]))
    ra = duong_dan_media(da, da.tuong_doi(ra))
    if not ra.is_file() or ra.stat().st_size == 0:
        raise LoiCauHinh("Provider chưa trả file video hợp lệ. Bấm lại để lấy tiếp kết quả cũ.")
    record = {"id": viec["id"], "file": da.tuong_doi(ra), "prompt": motion, "mock": _mock(da),
              "nguon": provider.ten, "dau": dau, "giay": int(giay), "anh_id": b["id"] if b else None,
              "am_thanh_video": "ai" if video_giong_ai(da) else "tts",
              "dau_vao": "prompt" if tu_prompt else "anh", "file_hash": _hash_file(ra)}
    da.ghi(f"Đã tạo clip {sceneid}. " + ("Phát video để kiểm tra giọng AI đọc." if video_giong_ai(da)
                                       else "Có thể ghép với giọng để xem trước."))
    return _xong(da, "canh", sceneid, "video", viec, record)


def _dau_preview(da: DuAn, sceneid: str) -> str:
    if video_giong_ai(da):
        raise LoiCauHinh("Chế độ AI tạo giọng cùng video: phát clip để nghe tiếng gốc. Không cần ghép giọng riêng.")
    if not video_hop_le(da, sceneid):
        raise LoiCauHinh("Clip đang chọn không còn khớp prompt, ảnh hoặc giọng hiện tại. Chọn/tạo clip phù hợp.")
    b = ban_dang_chon(da, "canh", sceneid, "video")
    return _hash([b["id"], b.get("file_hash"), _dau_video(da, sceneid)])


def preview_hien_tai(da: DuAn, sceneid: str) -> Path | None:
    b = tim_muc(da, "canh", sceneid).get("media", {}).get("xem_truoc")
    if b:
        try:
            p = duong_dan_media(da, b["file"])
            if p.is_file() and b.get("dau") == _dau_preview(da, sceneid):
                return p
        except (OSError, LoiCauHinh):
            pass
    return None


xem_truoc_hop_le = preview_hien_tai


@_ghi
def ghep_xem_truoc(da: DuAn, sceneid: str) -> Path:
    dau = _dau_preview(da, sceneid)
    cu = preview_hien_tai(da, sceneid)
    if cu:
        return cu
    c = tim_muc(da, "canh", sceneid)
    b = ban_dang_chon(da, "canh", sceneid, "video")
    clip = duong_dan_media(da, b["file"])
    audio = duong_dan_media(da, c["am_thanh"])
    audio_s, clip_s = _do_giay(audio), _do_giay(clip)
    if clip_s + 0.05 < audio_s:
        raise LoiCauHinh(f"Clip thực tế chỉ dài {clip_s:.2f}s, ngắn hơn giọng {audio_s:.2f}s. Cần clip dài hơn.")
    target_s = audio_s + 0.25
    vid = time.strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:10]
    p = duong_dan_media(da, f"media/canh/{sceneid}/{vid}-xem-truoc.mp4")
    p.parent.mkdir(parents=True, exist_ok=True)
    tam = p.with_name(p.stem + ".part.mp4")
    args = [_ffmpeg(), "-hide_banner", "-loglevel", "error", "-nostdin", "-n", "-i", str(clip), "-i", str(audio),
            "-filter_complex", "[0:v]tpad=stop_mode=clone:stop_duration=1[v];[1:a]apad[a]",
            "-map", "[v]", "-map", "[a]", "-t", f"{target_s:.3f}", "-c:v", "libx264", "-preset", "fast",
            "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", "-movflags", "+faststart", str(tam)]
    result = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180,
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if result.returncode or not tam.is_file():
        tam.unlink(missing_ok=True)
        raise RuntimeError("Không ghép được bản xem trước: " + result.stderr[-600:])
    tam.replace(p)
    c.setdefault("media", {})["xem_truoc"] = {"id": vid, "file": da.tuong_doi(p), "dau": dau}
    da.luu()
    da.ghi(f"Đã ghép bản xem trước {sceneid} có giọng.")
    return p
