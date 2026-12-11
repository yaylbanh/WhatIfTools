# App giao diện desktop

- Ngày: 2026-12-09
- Trạng thái: Đang áp dụng

## Bối cảnh
Người dùng không muốn dùng dòng lệnh, cần app có giao diện ngay từ M0–M3 (trước đó dự định làm ở M7a).

## Quyết định
1. **Chốt PySide6 (Qt)** làm thư viện giao diện (câu hỏi mở trong SPEC). Lý do: có sẵn bảng, tab, phát âm thanh/video (QtMultimedia), dùng tiếp được cho M7a/M7b (ảnh, video).
2. **Làm app sớm** cho M0–M3: danh sách dự án, tạo dự án (chọn file hoặc dán kịch bản), xem đoạn, bảng cảnh (sửa lời đọc, nghe giọng), nhân vật & đạo cụ, nhật ký, cài đặt, chế độ thử.
3. **Cài đặt trong app** sửa trực tiếp `config.toml` (giữ chú thích) và ghi khóa API vào `.env` trên máy. Khóa không bao giờ ghi vào config hay file được commit.
4. Phần lõi (`whatif/` trừ `app/`) vẫn chỉ dùng thư viện chuẩn; dòng lệnh vẫn dùng được song song.
5. Mở app: bấm đúp `WhatIfTools.bat` (tự cài PySide6 lần đầu).

## Hệ quả
- Thêm `requirements.txt` (PySide6).
- Việc nặng chạy ở luồng riêng để app không đơ; nhật ký hiện trực tiếp trong app.
- M7a chỉ cần thêm phần ảnh vào app có sẵn.

## Bổ sung (2026-12-09, tối): sửa màn hình Cài đặt giọng
- Người dùng bấm nhầm nút tải giọng của ai33 khi đang dùng Vbee (chữ "vbee" xuất hiện 2 nghĩa, ô của 3 nhà cung cấp hiện cùng lúc).
- Sửa: chọn nhà cung cấp nào thì chỉ hiện ô của nhà đó; ai33 đổi chữ thành "Kho giọng trong ai33"; ô kỹ thuật (địa chỉ hỏi trạng thái) giấu vào "nâng cao".
- Thêm nút **Nghe thử** cho từng nhà cung cấp: đọc 1 câu (lời cảnh đang chọn hoặc câu mẫu) bằng thông tin đang nhập, kiểm tra luôn khóa. Không ghi chi phí vào dự án.
- Ô bắt buộc còn trống thì tô đỏ và báo đúng tên ô; lỗi khóa sai/hết tiền báo bằng lời dễ hiểu.
