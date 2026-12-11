---
name: so-sanh-model
description: Test và chọn model AI cho một bước của WhatIfTools (ảnh, video hero, video nền, giọng đọc) bằng cách chạy cùng mẫu trên nhiều model rồi chấm điểm. Dùng ở giai đoạn 0 hoặc khi có model mới.
---

# So sánh model cho một bước

1. **Chọn mẫu cố định:** 5–10 cảnh tiêu biểu từ kịch bản trong `sources/` (có cảnh chạy, cận mặt, nhiều nhân vật, đạo cụ lặp lại). Dùng cùng ảnh đầu vào và prompt cho mọi model.
2. **Chọn 3–4 ứng viên** (agent `nghien-cuu-model` có thể đề xuất). Ước tính chi phí trước và báo người dùng **trước khi chạy**.
3. **Chạy và lưu** kết quả vào `livrables/so-sanh-model/<buoc>-<ngay>/`, đặt tên `<canh>_<model>.<duoi>`.
4. **Chấm điểm 1–5** theo tiêu chí:
   - Ảnh/video: giữ đúng nhân vật, giữ phong cách 2D (không trôi sang ảnh thật), chuyển động tự nhiên (nhất là cảnh chạy), lỗi hình (tay chân, chữ méo), thời gian tạo, giá mỗi giây hoặc mỗi tấm.
   - Giọng: tự nhiên, đúng dấu tiếng Việt, cảm xúc, giá, quyền thương mại.
5. **Lập bảng so sánh** `livrables/so-sanh-model/<buoc>-<ngay>/ket-qua.md` và đề xuất 1 model chính, 1 dự phòng.
6. **Người dùng chốt** thì ghi quyết định (skill `ghi-quyet-dinh`) và cập nhật cấu hình tool.
