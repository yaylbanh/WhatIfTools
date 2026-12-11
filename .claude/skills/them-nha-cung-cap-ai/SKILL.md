---
name: them-nha-cung-cap-ai
description: Cắm thêm một AI/nhà cung cấp mới (LLM, TTS, ảnh, video, SFX, nhạc) vào một bước của WhatIfTools mà không sửa quy trình. Dùng khi muốn thử hoặc đổi sang model mới.
---

# Thêm nhà cung cấp AI vào một ổ cắm

Chỉ áp dụng khi mã nguồn tool đã có (xem `MAP.md`). Hỏi người dùng trước khi viết code.

1. **Xác định ổ cắm:** bước nào trong `SPEC.md` (phân tích, giọng, ảnh, video hero, video nền, kiểm lỗi, SFX, nhạc).
2. **Tra cứu API** (giao agent `nghien-cuu-model` nếu chưa rõ): endpoint, cách xác thực, tên tham số (prompt, ảnh đầu vào, ảnh cuối, thời lượng), định dạng kết quả, giá, giới hạn, quyền thương mại.
3. **Viết adapter** theo đúng giao diện chung của ổ cắm đó. Không sửa các bước khác.
4. **Khóa API:** đọc từ biến môi trường. Thêm tên biến (để trống giá trị) vào `.env.example`. Không ghi khóa vào code hay config.
5. **Khai báo trong file cấu hình:** tên nhà cung cấp, endpoint, tên tham số, giá ước tính (để tính trần ngân sách).
6. **Test:** chạy 1–3 mẫu thật, kiểm tra kết quả tải về đúng và chi phí được ghi nhật ký.
7. **Ghi quyết định** (skill `ghi-quyet-dinh`) nếu chuyển hẳn sang nhà cung cấp này. Cập nhật `MAP.md` nếu thêm file.
8. Chạy `python scripts/kiem_tra_bi_mat.py` trước khi commit.
