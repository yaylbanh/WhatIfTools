# Quyết định khởi động dự án

- Ngày: 2026-12-09
- Trạng thái: Đang áp dụng; phần cổng ảnh D6 đã thay thế bởi `2026-12-10-anh-video-tung-canh.md`.

## D1. Thể loại: truyện ngắn ngôi thứ hai theo mẫu kênh Miko
- **Bối cảnh:** phân tích bản chép lời 2 video top của Miko (5,9 triệu và 1,9 triệu view) cho thấy họ làm truyện ngắn có cốt truyện, không phải video giải thích.
- **Quyết định:** kịch bản dạng truyện ngắn kể ở ngôi "bạn", có gieo – gặt, khoa học cài xen, mục tiêu sai → bài học đúng, dài 10–15 phút.
- **Hệ quả:** tool phải xử lý kịch bản dài, nhiều nhân vật, nhiều cảnh (~150–180).

## D2. Kịch bản viết bên ngoài tool
- **Quyết định:** tool chỉ nhận kịch bản và dựng video. Ý tưởng và kịch bản do người dùng cùng AI làm riêng.
- **Hệ quả:** bỏ bước ý tưởng và kịch bản khỏi SPEC.

## D3. 100% video AI, phong cách hoạt hình 2D anime
- **Quyết định:** mọi cảnh là clip AI (không dùng ảnh tĩnh trong bản cuối), phong cách 2D cel-shaded, bối cảnh Việt Nam.
- **Hệ quả:** chi phí cao (ước tính 100–200 USD cho video đầu, cần kiểm lại sau giai đoạn 0). Cần chia hạng cảnh hero/nền để tiết kiệm.

## D4. Ổ cắm AI đổi được qua cấu hình
- **Quyết định:** mỗi bước có một ổ cắm; chọn nhà cung cấp trong file cấu hình; thêm AI mới bằng adapter.
- **Lý do:** model AI thay đổi liên tục, người dùng muốn điều chỉnh sau này.

## D5. Giọng trước → ảnh trước → video sau
- **Quyết định:** tạo giọng để biết thời lượng; tạo và duyệt khung hình trước khi tạo video.
- **Lý do:** tạo video tốn tiền nhất; duyệt bằng ảnh rẻ và nhanh; tạo video thẳng từ chữ dễ lệch nhân vật.

## D6. Nguồn AI
- **Cổng gọi model video và ảnh:** fal.ai (một tài khoản, đổi model bằng tên endpoint).
- **Giọng đọc:** ai33.pro chỉ dùng để test (rẻ nhưng nguồn gốc và quyền thương mại không rõ). Video đăng kênh dùng ElevenLabs hoặc Vbee chính chủ.
- **Model cụ thể:** chưa chốt, chờ giai đoạn 0.

## D7. Luật nội dung
- Không dùng nhân vật hoặc thương hiệu có bản quyền (Goku, Gojo...), không dùng người thật.
- Có người duyệt ở các mốc quan trọng để giữ dấu ấn con người, an toàn với chính sách nội dung "hàng loạt" của YouTube.

## D8. Cách làm việc với AI trợ lý
- Hỏi trước khi viết code hoặc tạo nhiều file (người dùng đã yêu cầu rõ).
