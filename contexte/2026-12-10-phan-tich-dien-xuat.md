# Phân tích toàn truyện có chỉ đạo diễn xuất và giọng kể

- Ngày: 2026-12-10
- Trạng thái: Đang áp dụng
- Thay thế: phần yêu cầu nội dung cảnh trong `2026-12-10-phan-tich-toan-truyen.md`; giữ phân tích toàn truyện một yêu cầu, kiểm nguyên văn và sao lưu.

## Bối cảnh
Ba clip đầu chưa thể hiện được kiệt sức, tương phản giữa các vận động viên và khán giả bỏ về. Prompt phân tích cũ giới hạn chuyển động một câu, không nhận nét vẽ đã chọn, chỉ có nhãn cảm xúc chung và chưa chỉ đạo cách đọc. Người dùng yêu cầu chỉnh bước phân tích ban đầu.

## Quyết định
Phân tích toàn truyện nhận phong cách đã chọn, giữ đúng thời điểm, địa điểm, nhận diện, trang phục và vị trí theo hướng di chuyển. Mỗi cảnh mới có `dien_xuat`, `giong_doc`, `thoi_luong_goi_y` cùng prompt khung hình và chuyển động; diễn xuất phải là dấu hiệu nhìn/nghe thấy được, chuyển động có diễn biến phù hợp lời kể.

## Lý do
Nhãn cảm xúc không đủ để chỉ đạo mặt, cơ thể, nhịp hành động hay giọng kể. Kết quả phân tích cần mô tả cụ thể để bước tạo video nhận được chỉ dẫn nhất quán theo toàn truyện và nét vẽ.

## Hệ quả
- `dien_xuat`: chuỗi tiếng Việt chỉ đạo phản ứng từng nhân vật, có thể tương phản nhau; không bắt mọi cảnh đều kịch tính. Cảnh không người dùng diễn biến môi trường phù hợp.
- `giong_doc`: chỉ dẫn giọng kể, ngắt và nhấn chữ có sẵn, không thêm lời vào `loi_doc`. Chế độ giọng AI đưa chỉ dẫn vào phần âm thanh; không coi đây là khả năng điều khiển diễn cảm của provider TTS riêng.
- `thoi_luong_goi_y`: số nguyên 5–15 giây, đủ lời và diễn xuất. Luồng giọng AI dùng gợi ý cùng ước lượng độ dài lời; người dùng vẫn chọn độ dài khi tạo.
- Kết quả phân tích mới thiếu hoặc sai các trường trên bị chặn trước khi thay kế hoạch. Kế hoạch cũ vẫn đọc được; thiếu trường mới thì giữ prompt/hash cũ, không tự sửa media.
- Prompt video mặc định nhận diễn xuất và cảm xúc; prompt sửa tay phần hình giữ tới khi chủ động ghép lại. Cách đọc trong phần âm thanh tự đồng bộ cùng lời đọc. Luồng từ ảnh cũng truyền diễn xuất.
- Thay nét vẽ hoặc luật phân tích làm đổi khóa cache. Phân tích lại chỉ thay kế hoạch sau khi hợp lệ và có bản sao cũ; có thể thay mã cảnh và liên kết media. Không tự chạy lại trên dự án người dùng.
- Hai prompt web cập nhật luật và mẫu đầu ra, giữ nguyên truyện và bản chụp 191 cảnh trong file.
- Kiểm thử cấu trúc, truyền dữ liệu và tương thích bằng dữ liệu giả. Chất lượng thực tế vẫn cần thử clip; không bảo đảm model làm đúng chỉ vì sửa prompt.
