# CLAUDE.md — WhatIfTools

Tool sản xuất video hoạt hình AI dạng "Chuyện gì xảy ra nếu...": đưa **kịch bản viết sẵn** vào, tool **phân tích và dựng thành video**. Tool không viết ý tưởng hay kịch bản.

## Đầu mỗi phiên làm việc
1. Đọc `MAP.md` để biết cái gì nằm ở đâu. Không đoán cấu trúc.
2. Đọc `SPEC.md` (làm gì) và `PLAN.md` (đang ở giai đoạn nào).
3. Đọc các file trong `contexte/` liên quan đến việc sắp làm. Không làm ngược quyết định đã ghi, trừ khi người dùng đồng ý và có ghi quyết định mới.

## Quy tắc (chi tiết trong `.claude/rules/`)
- @.claude/rules/cach-lam-viec.md
- @.claude/rules/cau-truc-va-map.md
- @.claude/rules/quyet-dinh.md
- @.claude/rules/bao-mat.md

## Tóm tắt bắt buộc
- **Hỏi trước khi viết code hoặc tạo file lớn.** Người dùng duyệt hướng làm rồi mới làm.
- Không ghi đè dữ liệu có sẵn, không tạo file thừa.
- Đổi cấu trúc thư mục/file thì cập nhật `MAP.md` ngay trong cùng lượt.
- Quyết định quan trọng thì ghi vào `contexte/` (dùng skill `ghi-quyet-dinh`).
- Sản phẩm giao cho người dùng đặt trong `livrables/`.
- Không đọc, in hay commit khóa API. Khóa chỉ nằm trong `.env`.
- Trả lời bằng tiếng Việt, xưng "tui", gọi người dùng là "ông", câu ngắn, dễ hiểu.

## Skills và agents có sẵn
- Skill `ghi-quyet-dinh`: ghi một quyết định vào `contexte/`.
- Skill `them-nha-cung-cap-ai`: cắm thêm AI mới vào một bước mà không sửa quy trình.
- Skill `so-sanh-model`: test và chọn model AI cho một bước (ảnh, video, giọng).
- Agent `soat-xet`: soát thay đổi theo SPEC, bảo mật và MAP trước khi commit.
- Agent `nghien-cuu-model`: tra cứu API, giá, giới hạn của model AI mới.
