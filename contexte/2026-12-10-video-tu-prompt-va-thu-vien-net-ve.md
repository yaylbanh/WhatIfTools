# Một prompt tạo video và thư viện nét vẽ bằng ảnh

- Ngày: 2026-12-10
- Trạng thái: Phần giọng đọc đã thay thế bởi `2026-12-10-video-tao-giong-cung-ai.md`; nét vẽ và đầu vào video vẫn áp dụng.
- Thay thế: yêu cầu bắt buộc ảnh tham chiếu/ảnh cảnh trước video trong `2026-12-10-anh-video-tung-canh.md`; phần chọn nét vẽ bằng danh sách nhỏ trong `2026-12-10-apimart-video-net-ve.md`. Cấu hình provider và luồng ảnh cũ vẫn dùng được khi chủ động chọn.

## Bối cảnh
Người dùng thấy luồng nhiều ảnh nhân vật/đạo cụ, duyệt ảnh rồi mới video quá phức tạp. Sau khi cân nhắc người que và lựa chọn ảnh tham chiếu, người dùng yêu cầu lấy thư viện phong cách bằng ảnh của StoryToVideo, rồi đổi sang **một prompt tạo video trực tiếp**, không cần prompt ảnh hay ảnh cảnh.

## Quyết định
Luồng hiện tại ghép một prompt video từ nét vẽ, mô tả nhân vật/đạo cụ có trong cảnh, bối cảnh/bố cục và hành động/máy quay. Người dùng sửa được toàn bộ prompt; có nút ghép lại khi muốn dùng mô tả và nét vẽ mới nhất. APIMart MiniMax-H3-Max nhận prompt trực tiếp, không upload ảnh; giữ tạo giọng trước để xác định thời lượng, tạo từng clip và ghép giọng bằng nút riêng.

Tab Phong cách có 64 preset: 60 từ StoryToVideo và bốn preset WhatIfTools giữ nguyên prompt. Đóng gói 60 ảnh WebP gốc (4.243.264 byte, khoảng 4.05 MiB), tìm/lọc nhóm, xem lớn, sửa mô tả rồi Lưu; không phụ thuộc thư mục hay code StoryToVideo khi chạy.

## Lý do
Một prompt đầy đủ giúp người dùng kiểm và sửa nội dung ở một chỗ, bỏ các bước tạo/duyệt ảnh trong luồng làm video đang muốn thử. Thư viện ảnh cho phép chọn nét vẽ trực quan; người que chỉ là một lựa chọn, người dùng vẫn đổi được phong cách.

## Hệ quả
- `hinh_video.video_dau_vao = "prompt"` chọn video trực tiếp; `"anh"` chọn video từ ảnh. Cấu hình cũ thiếu trường này giữ luồng ảnh; cấu hình hiện tại chuyển sang prompt theo yêu cầu người dùng.
- Luồng trực tiếp ẩn ô prompt ảnh, tham chiếu và duyệt ảnh. Thư viện nhân vật/đạo cụ cũ vẫn có thể mở nhưng không cần tạo ảnh để chạy video. Không cần phân tích lại truyện.
- Prompt mặc định dùng dữ liệu phân tích có sẵn. Prompt sửa tay được lưu riêng trong `video_prompt` và không âm thầm thay bằng mô tả mới; người dùng chủ động ghép lại khi cần.
- Tạo từ chữ gửi model, prompt, duration, resolution và aspect_ratio 16:9; không gửi trường ảnh hoặc gọi upload. APIMart giới hạn 7.000 ký tự, clip 5–15 giây và 480P/768P/1080P.
- Adapter fal hiện tại vẫn chỉ tạo từ ảnh; chọn tạo trực tiếp với fal phải báo rõ trước khi gửi yêu cầu trả phí. Mock tạo clip thử bằng FFmpeg mà không cần ảnh đầu vào.
- Giá tài khoản và ngân sách vẫn được kiểm trước khi tạo. Biên nhận phân biệt kiểu đầu vào; tiếp tục task/tải kết quả cũ không gửi thêm lượt tạo. Lượt mất phản hồi lúc gửi không tự gửi lại.
- Trong luồng ảnh, mỗi cảnh chọn những mục cần dùng ảnh mẫu. Chỉ mục tick cần ảnh đã duyệt; mục bỏ tick được mô tả bằng chữ. Đổi lựa chọn/mô tả làm phiên bản cũ không còn khớp; giữ toàn bộ file và lịch sử.
- Giữ file ảnh, video và giọng cũ; đổi phong cách/prompt làm thay nội dung clip cần tạo, không tự chạy lại. Ảnh gallery là minh họa, bốn preset cũ dùng ảnh gần với nét vẽ tương ứng.
- Cần đánh giá hai clip thật, nhất là độ nhất quán nhân vật giữa các clip tạo từ chữ. Không coi kiểm thử offline là đã kiểm chất lượng model. Ghép phim đầy đủ và phân tuyến hero/nền còn ở giai đoạn sau.

## Nguồn đã đối chiếu
- [APIMart MiniMax-H3-Max](https://docs.apimart.ai/en/api-reference/videos/minimax-h3/max): có chế độ text-to-video, trường aspect_ratio, giới hạn prompt/duration và tiếp tục qua task ID.
- `D:/Tools/StoryToVideo/app/styles.py` và `app/prompts.py`: chỉ đọc AST để lấy dữ liệu preset; không import/chạy vì module nguồn có thao tác đổi tên ảnh. 60 ảnh được sao chép nguyên bản, đã kiểm đọc được và đối chiếu SHA-256.
