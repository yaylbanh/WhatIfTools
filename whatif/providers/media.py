"""Đăng ký provider ảnh; quy trình cảnh chỉ dùng giao diện tạo ảnh/video chung."""
from __future__ import annotations

from ..config import LoiCauHinh


def _nine_router(ch, da):
    from .nine_router_media import NineRouterMedia
    return NineRouterMedia(ch, da)


def _fal(ch, da):
    from .fal_media import FalMedia
    return FalMedia(ch, da)


def _apimart(ch, da):
    from .apimart_media import ApiMartMedia
    return ApiMartMedia(ch, da)


# Thêm adapter và khai báo tại đây; không sửa pipeline từng cảnh.
NHA_CUNG_CAP_ANH = {
    "9router": {"ten": "9Router", "tao": _nine_router},
    "fal": {"ten": "fal.ai", "tao": _fal},
}

NHA_CUNG_CAP_VIDEO = {
    "fal": {"ten": "fal.ai", "tao": lambda ch, da: _fal(ch, da)},
    "apimart": {"ten": "APIMart", "tao": _apimart},
}


class Media:
    def __init__(self, ch, da=None):
        ma = ch.get("hinh_video", {}).get("nha_cung_cap", "9router")
        tu_prompt = ch.get("hinh_video", {}).get("video_dau_vao") == "prompt"
        if ma not in NHA_CUNG_CAP_ANH and not tu_prompt:
            raise LoiCauHinh(f"Nhà cung cấp ảnh chưa được hỗ trợ: {ma}. Chọn lại trong Cài đặt → Vẽ ảnh.")
        self._ch, self._da, self._ma_anh, self._anh = ch, da, ma, None
        video_ma = ch.get("hinh_video", {}).get("video_nha_cung_cap", "fal")
        if video_ma not in NHA_CUNG_CAP_VIDEO:
            raise LoiCauHinh("Nhà cung cấp video chưa được hỗ trợ. Chọn lại trong Cài đặt → Video.")
        self.video = NHA_CUNG_CAP_VIDEO[video_ma]["tao"](ch, da)
        self.ten = (f"Video: {NHA_CUNG_CAP_VIDEO[video_ma]['ten']}" if tu_prompt else
                    f"Ảnh: {NHA_CUNG_CAP_ANH[ma]['ten']} · Video: {NHA_CUNG_CAP_VIDEO[video_ma]['ten']}")

    @property
    def anh(self):
        # Video từ chữ không phụ thuộc URL, model hay khóa của dịch vụ ảnh.
        if self._anh is None:
            if self._ma_anh not in NHA_CUNG_CAP_ANH:
                raise LoiCauHinh("Nhà cung cấp ảnh chưa được hỗ trợ. Chọn lại trong Cài đặt → Vẽ ảnh.")
            self._anh = NHA_CUNG_CAP_ANH[self._ma_anh]["tao"](self._ch, self._da)
        return self._anh

    def uoc_tinh(self, loai, so_tham_chieu=0, giay=5):
        provider = self.video if loai == "video" else self.anh
        return provider.uoc_tinh(loai, so_tham_chieu, giay)

    def tao_anh(self, prompt, refs, dich, job_file):
        return self.anh.tao_anh(prompt, refs, dich, job_file)

    def tao_video(self, prompt, anh, giay, dich, job_file):
        return self.video.tao_video(prompt, anh, giay, dich, job_file)
