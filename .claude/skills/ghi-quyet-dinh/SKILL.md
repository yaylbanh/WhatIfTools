---
name: ghi-quyet-dinh
description: Ghi một quyết định quan trọng của dự án WhatIfTools vào contexte/. Dùng khi chốt hoặc đổi model AI, công nghệ, phạm vi, phong cách, hoặc bỏ một hướng đã thử.
---

# Ghi quyết định vào contexte/

1. Kiểm tra `contexte/` xem đã có quyết định cùng chủ đề chưa.
   - Có và vẫn đúng: không ghi lại.
   - Có nhưng bị thay đổi: tạo file mới, ghi "Thay thế: <tên file cũ>", rồi sửa dòng "Trạng thái" của file cũ thành "Đã thay thế bởi <file mới>".
2. Tạo file `contexte/AAAA-MM-JJ-<chu-de-khong-dau>.md` theo mẫu:

```markdown
# <Tên quyết định>

- Ngày: AAAA-MM-JJ
- Trạng thái: Đang áp dụng
- Thay thế: (nếu có)

## Bối cảnh
<Vấn đề gì, đã thử gì, số liệu nào>

## Quyết định
<Chọn gì, 1–3 câu>

## Lý do
<Vì sao, so với phương án khác>

## Hệ quả
<Ảnh hưởng tới SPEC, PLAN, chi phí, việc cần làm tiếp>
```

3. Nếu quyết định làm đổi `SPEC.md` hoặc `PLAN.md` thì sửa luôn hai file đó.
4. Thêm file mới vào `MAP.md` (mục contexte/), cập nhật ngày "Cập nhật lần cuối".
5. Không ghi khóa API, mật khẩu hay thông tin cá nhân vào quyết định.
