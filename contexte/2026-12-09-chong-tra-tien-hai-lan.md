# Chống trả tiền giọng đọc hai lần, khóa sửa bảng khi đang chạy

- Ngày: 2026-12-09
- Trạng thái: Đang áp dụng

## Bối cảnh
Soát code M0–M3 thấy 2 lỗi:
1. ai33 và Vbee gọi bất đồng bộ (gửi -> mã việc -> hỏi trạng thái -> tải file). Nếu khâu hỏi trạng thái hoặc tải file lỗi (mạng, 5xx, quá giờ), cơ chế thử lại gửi lại cả yêu cầu -> bị tính tiền lần nữa (trái F5).
2. App chạy việc nền bằng một bản kế hoạch riêng. Sửa lời đọc trong bảng lúc đang chạy thì bị việc nền lưu đè, mất chỗ sửa.

## Quyết định
1. Ngay sau khi gửi yêu cầu giọng, ghi mã việc ra `du_an/<ten>/am_thanh/<cảnh>.cho.json` (kèm dấu của lời đọc + giọng + tốc độ, và thời điểm). Lần thử sau (kể cả sau khi tắt app) chỉ hỏi tiếp mã việc đó, không gửi mới.
   - Xong, hoặc nhà cung cấp báo lỗi, thì xóa file chờ.
   - Lời đọc/giọng/tốc độ đổi, hoặc việc cũ hơn 6 tiếng, hoặc máy chủ báo 404 cho việc cũ thì bỏ và gửi mới.
2. Trong app, khi đang có việc nền chạy thì khóa sửa bảng Cảnh; chỗ sửa lọt vào lúc đó bị trả lại lời cũ. Xong việc thì mở lại.

## Hệ quả
- Thư mục `am_thanh/` có thể có file `*.cho.json` tạm thời; tự xóa khi xong.
- Kiểm thử mới: `TestKhongTraTienHaiLan` (ai33, Vbee) và phần khóa bảng trong `test_app.py`.
