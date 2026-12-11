# SPEC — WhatIfTools

Trạng thái: **Đã duyệt 2026-12-09** (xem `contexte/2026-12-09-chot-spec.md`). Sửa SPEC phải ghi quyết định mới.

Bổ sung 2026-12-10: bản thử hiện tại làm **hai clip từng cảnh bằng thao tác thủ công**, ảnh qua 9Router với model người dùng chọn; video thử qua fal.ai. Xem `contexte/2026-12-10-anh-video-tung-canh.md`.

Bổ sung cùng ngày: video chọn **APIMart hoặc fal.ai** độc lập với ảnh. Cài đặt nét vẽ gồm người que, hoạt hình 2D, anime, truyện tranh và mô tả riêng; không tự đổi các ảnh đã làm. Xem `contexte/2026-12-10-apimart-video-net-ve.md`.

Cập nhật mới nhất cùng ngày: người dùng chọn **một prompt đầy đủ → video trực tiếp qua APIMart**, không cần tạo/duyệt ảnh nhân vật, đạo cụ hay ảnh cảnh. Thư viện nét vẽ có 64 lựa chọn và 60 ảnh minh họa đóng gói. Luồng tạo từ ảnh vẫn là tùy chọn riêng. Xem `contexte/2026-12-10-video-tu-prompt-va-thu-vien-net-ve.md`.

Bổ sung mới nhất: chọn **AI tạo giọng cùng video** để gửi nguyên văn lời đọc trong prompt cho APIMart, không bắt buộc TTS hoặc ghép giọng. Giữ lựa chọn ghép giọng riêng và dữ liệu cũ. Xem `contexte/2026-12-10-video-tao-giong-cung-ai.md`.

## 1. Mục tiêu
Từ một kịch bản tiếng Việt viết sẵn (truyện ngắn ngôi thứ hai, 10–15 phút), tool tự động dựng thành video hoạt hình 2D hoàn chỉnh để đăng YouTube, chất lượng ngang hoặc hơn kênh mẫu Miko (`sources/phan-tich-kenh-mau-miko.md`).

## 2. Phạm vi
**Trong phạm vi:** phân tích kịch bản, chia cảnh, nhân vật và đạo cụ, giọng đọc, khung hình, video từng cảnh, kiểm lỗi, âm thanh, ghép dựng, đóng gói đăng.
**Ngoài phạm vi:** viết ý tưởng và kịch bản (người dùng làm bên ngoài), tự đăng lên YouTube.

## 3. Quy trình 9 bước

Bản thử hiện tại ưu tiên: **phân tích toàn truyện → chọn nét vẽ → xem/sửa prompt có lời đọc → tạo video và giọng → phát kiểm tra**. TTS và ghép giọng riêng là lựa chọn khác trong Cài đặt → Video. Bước tạo ảnh tham chiếu và storyboard dưới đây chỉ dùng khi chọn luồng video từ ảnh. Các bước hoàn thiện toàn phim vẫn là mục tiêu tiếp theo.

| # | Bước | Đầu vào | Đầu ra | Ổ cắm AI | Người duyệt |
|---|---|---|---|---|---|
| 1 | Phân tích kịch bản | Kịch bản | Danh sách nhân vật, đạo cụ, ~150–180 cảnh (lời đọc nguyên văn, prompt hình, prompt chuyển động, hạng hero/nền, chữ trên màn hình, SFX, cảm xúc) | LLM | ✋ |
| 2 | Nhân vật & đạo cụ | Mô tả hình | Mô tả nhất quán; ảnh tham chiếu tùy chọn khi dùng luồng ảnh | Tạo ảnh nếu cần | ✋ nếu tạo ảnh |
| 3 | Giọng đọc | Lời đọc từng cảnh | Audio và thời lượng chính xác từng cảnh | TTS | – |
| 4 | Khung hình (tùy chọn) | Prompt hình và ảnh tham chiếu đã chọn | 1 ảnh/cảnh (storyboard) | Tạo ảnh | ✋ |
| 5 | Video từng cảnh | Prompt đầy đủ và thời lượng; hoặc ảnh đã duyệt với prompt chuyển động | 1 clip/cảnh | Video (phân tuyến hero/nền ở giai đoạn sau) | – |
| 6 | Kiểm lỗi | Clip | Clip đạt; clip lỗi tạo lại | Vision LLM | ✋ lỗi nặng |
| 7 | Âm thanh | SFX, cảm xúc | Hiệu ứng, nhạc nền, âm "chữ ký" cố định | SFX / nhạc / thư viện | – |
| 8 | Ghép dựng | Tất cả ở trên | MP4 1080p, phụ đề, chữ trên màn hình | Không (FFmpeg) | ✋ |
| 9 | Đóng gói đăng | Kịch bản, video | Tiêu đề, mô tả, chương, thumbnail, Shorts | LLM, tạo ảnh | ✋ |

## 4. Yêu cầu chức năng
- **F0b. Đầu ra phân tích gọn:** AI chọn khoảng mã lời nguồn, app dựng lời nguyên văn và mã cảnh/đoạn sau khi kiểm phủ đủ, liên tục, đúng thứ tự. Vẫn một yêu cầu chứa toàn truyện. Dừng khi model từ chối hoặc trả kế hoạch hoàn toàn rỗng; giữ phản hồi từng lượt để chẩn đoán. Xem `contexte/2026-12-10-phan-tich-dau-ra-gon.md`.
- **F0a. Chỉ đạo diễn xuất:** phân tích nhận nét vẽ đã chọn; mỗi cảnh mới có diễn xuất cụ thể theo từng nhân vật, diễn biến nhìn thấy, cách đọc nguyên văn và thời lượng gợi ý 5–15 giây. Bộ ghép video truyền diễn xuất; giọng AI nhận chỉ dẫn nhấn/ngắt. Kế hoạch cũ giữ nguyên tới khi chủ động phân tích lại. Xem `contexte/2026-12-10-phan-tich-dien-xuat.md`.
- **F0. Phân tích toàn truyện:** một yêu cầu chứa toàn bộ kịch bản, trả nhân vật/đạo cụ/cảnh đồng bộ. Kiểm đủ đoạn, nguyên văn, thứ tự và tham chiếu trước khi lưu; không gửi từng đoạn riêng. Chỉ thay kế hoạch cũ sau khi kết quả hợp lệ và đã sao lưu. Xem `contexte/2026-12-10-phan-tich-toan-truyen.md`.
- **F1. Ổ cắm AI đổi được:** mỗi bước chọn nhà cung cấp qua file cấu hình. Thêm AI mới chỉ cần thêm một adapter (skill `them-nha-cung-cap-ai`).
- **F2. Hai cách tạo giọng:** AI tạo giọng cùng video nhận nguyên văn lời đọc trong prompt, không cần TTS; độ dài do người dùng chọn với gợi ý theo lời đọc. Ghép giọng riêng giữ quy trình tạo TTS trước và lấy thời lượng thực tế.
- **F3. Hai kiểu đầu vào video:** luồng ưu tiên tạo trực tiếp từ một prompt đầy đủ, không yêu cầu ảnh hay duyệt ảnh. Luồng video từ ảnh chỉ dùng ảnh cảnh đã duyệt. Cả hai tạo clip bằng AI và dùng cách tạo giọng đã chọn.
- **F4. Thiết kế nhân vật và đạo cụ:** prompt video tự ghép nét vẽ, tên/mô tả nhân vật và đạo cụ trong cảnh, bố cục/bối cảnh, hành động và máy quay. Người dùng sửa được toàn bộ prompt; bản sửa tay được giữ tới khi chủ động ghép lại. Trong luồng ảnh, chỉ mục được tick dùng ảnh mẫu mới cần ảnh đã duyệt; mục bỏ tick được mô tả bằng chữ. Giữ nhân vật/đạo cụ trong kế hoạch, không xóa để bỏ yêu cầu ảnh. Độ nhất quán giữa các clip tạo từ chữ cần đánh giá bằng clip thật.
- **F4a. Ảnh mẫu đầu vào:** từng nhân vật/đạo cụ có tối đa 4 ảnh mẫu riêng để gửi kèm khi tạo ảnh. Thêm/gỡ không ghi đè ảnh thành phẩm, thay mẫu làm thay đầu việc tạo ảnh và trạng thái hợp lệ của phiên bản cũ.
- **F5. Chạy tiếp được:** lỗi giữa chừng thì chạy lại, việc đã xong bỏ qua, không trả tiền hai lần.
- **F6. Ứng dụng desktop để duyệt:** xem, duyệt, tạo lại, sửa prompt từng cảnh; xem ảnh và phát clip ngay trong app.
- **F7. Chế độ chạy thử miễn phí (mock):** chạy cả quy trình bằng hình và tiếng giả để kiểm tra tool.
- **F8. Xem trước:** bản thử ghép giọng vào clip từng cảnh. Ghép toàn phim từ storyboard là tính năng tùy chọn chưa triển khai, không chặn luồng video trực tiếp.
- **F9. Làm từng cảnh:** chọn cảnh, xem/sửa prompt video đầy đủ, tạo clip và ghép giọng xem trước bằng các nút riêng. Không tự chuyển bước hay chạy toàn dự án. Chế độ trực tiếp ẩn phần prompt ảnh, ảnh mẫu và duyệt ảnh. Luồng ảnh giữ các nút tạo/nhập/duyệt và tạo nhiều mục đã tick; provider/model ảnh cấu hình riêng. APIMart MiniMax-H3-Max hỗ trợ video từ prompt hoặc ảnh; adapter fal hiện tại chỉ hỗ trợ từ ảnh và báo rõ trước khi gửi nếu chọn sai luồng.
- **F10. Thư viện nét vẽ:** tab Phong cách hiển thị 64 preset, tìm/lọc nhóm, xem ảnh lớn và sửa mô tả tiếng Việt. Có 60 ảnh WebP đóng gói, không phụ thuộc ứng dụng nguồn khi chạy; bốn preset cũ giữ nguyên prompt và dùng ảnh minh họa tương ứng. Chọn thẻ chỉ đổi bản nháp; bấm Lưu mới áp dụng. Ảnh mẫu minh họa nét vẽ, không bảo đảm kết quả của model.

## 5. Yêu cầu phi chức năng
- **An toàn chi phí:** trần ngân sách mỗi video, ghi nhật ký chi phí ước tính từng lần gọi API, dừng khi chạm trần. Ảnh theo gói 9Router cho phép chưa đặt giá (0), khi đó hiển thị rõ trần chưa tính được chi phí ảnh; cần nhập ước tính để áp dụng đầy đủ.
- **Bảo mật:** khóa API chỉ trong `.env` (xem `.claude/rules/bao-mat.md`).
- **Python, chạy trên Windows** (máy người dùng), dạng ứng dụng desktop. Cần FFmpeg.
- **Giọng đọc:** ai33, ElevenLabs và Vbee chính hãng (đều có adapter).
- **Bản quyền:** không dùng nhân vật có bản quyền; giọng, nhạc, SFX khi xuất bản phải có quyền thương mại.

## 6. Tiêu chí hoàn thành bản đầu
- Kịch bản "Chạy theo xe buýt" (`sources/`) ra được video MP4 hoàn chỉnh, nhân vật nhất quán, chi phí nằm trong trần đã đặt.

## 7. Câu hỏi còn mở
- Bộ thư viện làm app desktop: đề xuất PySide6 (Qt), chốt trước giai đoạn 2.
- Model chốt cho từng bước: chờ kết quả `so-sanh-model` (PLAN giai đoạn 0).
- URL hỏi trạng thái task của ai33 (tài liệu chưa hiện rõ).
- Nguồn nhạc nền và SFX có quyền thương mại.
