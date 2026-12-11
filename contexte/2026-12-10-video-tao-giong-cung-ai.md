# AI tạo giọng cùng video

- Ngày: 2026-12-10
- Trạng thái: Đang áp dụng
- Thay thế: phần bắt buộc tạo TTS trước và ghép giọng riêng trong `2026-12-10-video-tu-prompt-va-thu-vien-net-ve.md`. Các quyết định về nét vẽ, ảnh tùy chọn và provider vẫn giữ.

## Bối cảnh
Người dùng muốn đưa nguyên văn lời đọc vào lúc tạo video để AI tạo cả hình lẫn giọng. Clip APIMart đã tạo có luồng âm thanh, nhưng prompt cũ yêu cầu không thêm lời thuyết minh và chưa gửi lời đọc của cảnh. Vì vậy âm thanh đó không phải bản đọc kịch bản đã yêu cầu.

## Quyết định
Thêm lựa chọn `hinh_video.video_am_thanh = "ai"`: ghép nguyên văn `loi_doc` vào prompt và yêu cầu giọng kể tiếng Việt ngoài hình, đọc đủ câu, không tự thêm thoại. Video dùng tiếng do model tạo; không bắt buộc tạo TTS trước hoặc ghép giọng sau. Giữ lựa chọn `"tts"` cho luồng ghép giọng riêng; cấu hình cũ thiếu trường này vẫn chạy như trước.

## Lý do
Phù hợp thao tác người dùng muốn: xem một prompt đầy đủ, chọn độ dài, tạo video và giọng, phát kết quả. APIMart MiniMax-H3-Max có khả năng tạo âm thanh cùng video; không cần thêm dịch vụ giọng đọc cho lựa chọn này.

## Hệ quả
- Lời đọc đồng bộ từ cảnh vào phần cuối prompt; sửa lời đọc ở bảng Cảnh. Giữ chỉnh sửa hình ảnh/chuyển động trong prompt riêng. Bỏ câu cấm giọng do tool cũ tự thêm khi dùng chế độ AI.
- Đổi lời đọc hoặc chế độ âm thanh làm clip cũ không còn khớp; không xóa ảnh, video, file giọng hoặc lịch sử. Tiếp tục yêu cầu cũ theo biên nhận, giữ xác nhận giá và kiểm ngân sách.
- Không gửi tham số API âm thanh chưa được tài liệu hỗ trợ. Lời đọc và yêu cầu âm thanh nằm trong trường `prompt`; tạo từ chữ không upload ảnh hay audio TTS.
- Gợi ý độ dài theo số tiếng chỉ là ước lượng. Chọn đủ thời gian đọc, trong giới hạn 5–15 giây của model. Người dùng phải nghe kiểm tra; chưa có bảo đảm đọc đúng từng chữ tiếng Việt hay giữ cùng chất giọng giữa các cảnh.
- Kiểm thử bằng dữ liệu tạm, provider giả và HTTP giả; chưa tạo video trả phí để kiểm chứng giọng đọc mới.

## Nguồn
[APIMart MiniMax-H3-Max](https://docs.apimart.ai/en/api-reference/videos/minimax-h3/max): tạo video có âm thanh, nhận prompt, thời lượng và đầu vào chữ/ảnh. Tài liệu không công bố trường chọn giọng hoặc bảo đảm đọc đúng tiếng Việt.
