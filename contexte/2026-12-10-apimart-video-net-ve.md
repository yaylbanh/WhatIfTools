# Video APIMart và nét vẽ tùy chọn

- Ngày: 2026-12-10
- Trạng thái: Provider APIMart vẫn áp dụng; thư viện nét vẽ và luồng video trực tiếp được cập nhật bởi `2026-12-10-video-tu-prompt-va-thu-vien-net-ve.md`. Upload chỉ dùng khi chọn video từ ảnh.
- Thay thế: phần giới hạn video chỉ qua fal.ai trong `2026-12-10-anh-video-tung-canh.md`; các bước duyệt và tạo thủ công giữ nguyên.

## Bối cảnh
Người dùng xác nhận khóa đang nhập ở ô fal.ai thực tế được cấp tại APIMart. Người dùng cũng muốn chỉnh nét vẽ, chấp nhận người que đơn giản, không cần người thật.

## Quyết định
Video có provider APIMart độc lập với provider ảnh. Bản tích hợp đầu dùng MiniMax-H3-Max, 480P, thời lượng 5–15 giây. Khóa APIMart lưu riêng ở APIMART_API_KEY; nút chuyển khóa nhập nhầm chỉ thao tác trong cửa sổ Cài đặt, không tự chuyển khóa hay gọi dịch vụ.

Nét vẽ chung có người que, hoạt hình 2D đơn giản, anime 2D, truyện tranh và mô tả tùy chỉnh tiếng Việt. Giữ phong cách hiện tại cho tới khi người dùng chọn và lưu phong cách khác.

## Lý do
Đúng dịch vụ cấp khóa, giữ ảnh và giọng đã làm, cho phép chọn thiết kế đơn giản theo mục tiêu người dùng. Không cần xây dựng nhân vật 3D.

## Hệ quả
- Bấm Tạo video sẽ lấy giá tài khoản qua GET ở nền, rồi hiện xác nhận. Không lấy giá bằng cách tạo thử nội dung.
- Ảnh local được upload lên APIMart với thời hạn 3 ngày vì model không nhận Base64. Upload có thể phát sinh phí nếu tài khoản bật upload trả phí và vượt hạn mức; xác nhận phải nêu rõ. Ghi nhận phí upload nếu API trả về và kiểm ngân sách trước tạo video; chưa thể chặn trước phí upload không được API báo giá.
- Lưu task ID, URL upload và biên nhận để tiếp tục sau lỗi mà không gửi trùng yêu cầu tạo video. Không đưa giá xác nhận tạm thời vào định danh đầu việc.
- Thay phong cách làm ảnh duyệt theo phong cách cũ cần tạo/nhập lại và duyệt; không xóa file cũ, không tự tạo lại ảnh/giọng.
- Kiểm thử bằng fixture và HTTP giả. Chưa xác minh khóa thật hoặc chất lượng clip thật; không gọi tạo trả phí trong lượt phát triển.

## Tài liệu API đã đối chiếu
- https://docs.apimart.ai/en/api-reference/videos/minimax-h3/max.md
- https://docs.apimart.ai/en/api-reference/uploads/images.md
- https://docs.apimart.ai/en/api-reference/tasks/status.md
- https://docs.apimart.ai/en/api-reference/account/request-logs.md
