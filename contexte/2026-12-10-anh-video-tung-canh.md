# Ảnh qua 9Router và video xem trước từng cảnh

- Ngày: 2026-12-10
- Trạng thái: Luồng ảnh vẫn dùng được khi chọn; phần video chỉ fal.ai được thay thế bởi `2026-12-10-apimart-video-net-ve.md`, phần bắt buộc ảnh trước video được thay thế bởi `2026-12-10-video-tu-prompt-va-thu-vien-net-ve.md`.
- Thay thế: phần cổng tạo ảnh tại D6 trong `2026-12-09-khoi-dong-du-an.md`; các quyết định khác giữ nguyên.

## Bối cảnh
Người dùng đã có kết quả phân tích kịch bản, muốn thử hai clip trước và tự thao tác từng cảnh. Người dùng yêu cầu bổ sung vào WhatIfTools, chọn model vẽ ảnh qua 9Router trong Cài đặt, tạm hoãn sửa các lỗi nội dung phân tích.

## Quyết định
Ảnh dùng 9Router, có URL và model riêng với phân tích; danh sách lấy từ `/v1/models/image` và cho phép nhập tên model. Mỗi cảnh làm lần lượt tham chiếu → giọng và ảnh cảnh → duyệt ảnh → video → ghép giọng xem trước; không tự nối bước hay chạy hàng loạt. Video thử dùng profile MiniMax H3 Max Turbo I2V qua fal.ai, chưa coi đây là model thắng cuộc so sánh chất lượng.

## Lý do
Người dùng kiểm tra được nhân vật, bố cục và chuyển động ở từng bước trước khi trả phí tạo clip. Model ảnh dùng tài khoản 9Router sẵn có và thay được độc lập với model đọc kịch bản.

## Hệ quả
- Bổ sung theo yêu cầu "chọn nhiều cái vẽ 1 lần": cho phép tick nhiều nhân vật/đạo cụ và xác nhận một lượt tạo ảnh lần lượt. Đây là thao tác do người dùng chọn rõ phạm vi; không tự chạy toàn dự án, duyệt ảnh hay tạo video tiếp. Có tổng giá ước tính, tiến độ, dừng sau ảnh đang xử lý; mục lỗi/chưa làm giữ tick, mục xong bỏ tick.
- Bổ sung theo yêu cầu "Ảnh mẫu đầu vào": mỗi nhân vật/đạo cụ được thêm tối đa 4 mẫu riêng, sao chép vào dự án và gửi kèm khi tạo ảnh; xem/gỡ ngay trong thư viện. Đổi mẫu làm thay chữ ký đầu việc và trạng thái duyệt, giữ ảnh thành phẩm và lịch sử cũ. Không tự chạy lượt tạo trả phí để kiểm thử tính năng.
- Bổ sung cùng ngày theo yêu cầu người dùng: Cài đặt có ô chọn provider ảnh 9Router/fal.ai, cấu hình mỗi bên được giữ riêng; 9Router vẫn là lựa chọn hiện tại. Registry ảnh và tuyến video tách riêng để thêm adapter ảnh mới không sửa pipeline cảnh. APIMart chưa được tích hợp.
- Giữ phiên bản ảnh/video và biên nhận yêu cầu; hỏi tiếp hoặc tải lại không gửi thêm yêu cầu tạo. Trường hợp mất phản hồi lúc gửi cần kiểm tra lịch sử trước khi bắt đầu lượt mới.
- Video dài 1–15 giây và phải đủ thời lượng giọng. Ghép xem trước bằng FFmpeg, dùng imageio-ffmpeg khi máy chưa có FFmpeg/ffprobe.
- Giá ảnh 0 nghĩa là chưa đặt giá/theo gói, không có nghĩa miễn phí. Trần ngân sách chỉ tính được phần có giá ước tính; UI phải nêu rõ khi xác nhận.
- MAP, SPEC và PLAN phản ánh phạm vi thử từng cảnh; chưa đánh dấu hoàn thành phim đầy đủ. Chưa gọi tạo ảnh/video thật trong lượt phát triển này.
- Kiểm tra APIMart theo yêu cầu: có API tạo ảnh dạng task bất đồng bộ; chưa có adapter APIMart ảnh được xác minh trong 9Router hiện tại. Chưa thêm tích hợp hay đổi dịch vụ video theo câu hỏi này.
- Tài liệu API: https://docs.apimart.ai/en/api-reference/images/mai-image-2.7/generation ; https://github.com/decolua/9router/tree/master/open-sse/handlers/imageProviders ; https://fal.ai/models/minimax/h3-max-turbo/image-to-video/api .
