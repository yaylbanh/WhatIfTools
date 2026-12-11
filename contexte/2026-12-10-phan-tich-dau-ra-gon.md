# Phân tích toàn truyện bằng tham chiếu lời nguồn

- Ngày: 2026-12-10
- Trạng thái: Đang áp dụng
- Thay thế: yêu cầu AI chép lại toàn bộ `loi_doc` trong đầu ra phân tích. Giữ toàn bộ quyết định về diễn xuất, nét vẽ, một yêu cầu toàn truyện và kiểm trước khi lưu.

## Bối cảnh
Lượt phân tích 14 đoạn/2.118 từ bằng model người dùng chọn trả lời từ chối xuất trọn JSON, sau đó trả ba danh sách rỗng. Chưa có bằng chứng phản hồi bị cắt do giới hạn token. Lượt thử lại cũ gửi gần nguyên yêu cầu và ghi đè phản hồi đầu tiên.

## Quyết định
Đánh mã các câu/cụm lời nguồn và gửi cùng toàn truyện trong một yêu cầu. AI chọn khoảng `loi_tu`/`loi_den` cho mỗi cảnh, app lấy lời nguyên văn từ nguồn và tự đánh mã cảnh/đoạn. Giữ chỉ dẫn khung hình, diễn biến, diễn xuất, giọng kể và thời lượng; viết gọn, không lặp thiết kế/nét vẽ ở từng trường.

## Lý do
Loại bớt phần chép lại truyện và giảm gánh nặng bảo đảm nguyên văn cho model. Các đơn vị nguồn là mốc tham chiếu, không phải cảnh định sẵn hoặc các yêu cầu phân tích độc lập.

## Hệ quả
- Kiểm khoảng nguồn theo thứ tự, phủ đủ, không trùng/thiếu/đảo/vượt giới hạn hay gộp qua ranh giới đoạn. Chỉ dựng kế hoạch sau khi hợp lệ.
- Kế hoạch lưu vẫn có `id`, `doan`, `loi_doc` như trước. Câu trả lời đầy đủ theo định dạng cũ còn được kiểm bằng đường tương thích.
- Từ chối hoặc kế hoạch hoàn toàn rỗng dừng ngay, không tự gửi lại cùng yêu cầu. JSON hỏng hoặc kế hoạch có nội dung nhưng sai cấu trúc vẫn có thể thử sửa theo cấu hình.
- Bản nháp giữ phản hồi từng lượt để chẩn đoán, đồng thời giữ `tra_loi` cuối và dấu cache. Kế hoạch/media cũ chỉ đổi khi kết quả mới hợp lệ và đã sao lưu.
- Không tự đổi model, nhà cung cấp hoặc số từ mỗi cảnh. Giảm đầu ra không bảo đảm mọi model sẽ hoàn thành; cần kiểm phản hồi thực tế.
- Lượt thứ ba của yêu cầu cũ sau đó trả 69 cảnh đủ nguyên văn 14 đoạn và đầy đủ chỉ đạo, nhưng có mã `xe_buýt_ho_tro`. Chuẩn hóa mã và mọi tham chiếu cùng lúc thành dạng không dấu; chặn trùng sau chuẩn hóa, mã thiếu và tham chiếu không tồn tại. Không thay lời hoặc tự sửa diễn biến của model.
