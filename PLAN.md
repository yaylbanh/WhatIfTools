# PLAN — WhatIfTools

Nguyên tắc: làm cái rủi ro nhất trước, cái tốn tiền nhất sau. Mỗi giai đoạn xong phải kiểm tra được.

Nút Start 9Router 2026-12-11: **199/199 test đạt** (37.972 giây), quét bí mật sạch. Đã thêm cạnh Kiểm tra 9Router, dùng worker để giữ giao diện phản hồi và khóa bấm lặp. Tìm bản Node/9Router đã cài, mở server ẩn theo địa chỉ local trong cấu hình, chờ health; giữ dịch vụ đang chạy và không gọi model. Kiểm thử riêng runtime 7/7 và giao diện 13/13 đạt. Đã khởi động thật trên máy tại cổng 20128 thành công; gọi lần hai nhận dịch vụ đang chạy, health vẫn sẵn sàng sau khi lệnh khởi động kết thúc. Không thay dữ liệu dự án hoặc tạo media.

Sửa lỗi đầu ra toàn truyện 2026-12-10: **190/190 test đạt** (32.818 giây), quét bí mật sạch. Model đã từ chối rồi trả rỗng; lượt thứ ba thực tế trả 69 cảnh đủ 2.118 từ/14 đoạn và chỉ đạo, chỉ vướng mã đạo cụ có dấu. Thêm chuẩn hóa đồng bộ mã/tham chiếu với kiểm xung đột; khôi phục kết quả có sẵn sau kiểm toàn văn và sao lưu kế hoạch 114 cảnh, giữ file media, không gọi AI thêm. Các lượt phân tích mới dùng khoảng mã lời nguồn để giảm phần chép lại; từ chối/rỗng dừng ngay, JSON hỏng vẫn được sửa với lịch sử phản hồi. Đã kiểm phủ nguồn, trùng/thiếu/đảo/cắt qua đoạn, hồi phục nguyên văn, không ghi kế hoạch sai và tương thích đầu ra cũ. Chưa gọi AI thật với định dạng nguồn rút gọn; kết quả 69 cảnh là phản hồi thật của yêu cầu trước.

Tuning phân tích diễn xuất 2026-12-10: **182/182 test đạt** (33.998 giây), quét bí mật sạch. Phân tích nhận nét vẽ, bổ sung diễn xuất cụ thể, cách đọc và thời lượng 5–15 giây; yêu cầu mới thiếu trường bị chặn trước khi lưu. Bộ ghép truyền chỉ dẫn đến video từ chữ/ảnh, giọng AI nhận cách đọc và độ dài gợi ý. Đã kiểm đầu ra lưu đủ, cache theo nét vẽ, giữ lời đọc, thiếu/sai dữ liệu không thay kế hoạch, giữ prompt sửa tay và tương thích cũ. Hai prompt web cập nhật luật/mẫu, giữ truyện và bản chụp 191 cảnh. Đối chiếu ba clip thật cho thấy prompt cũ vẫn nguyên vẹn; không sửa kế hoạch, không gọi phân tích hoặc tạo video trả phí trong lượt này. Cần chạy phân tích mới và thử clip để đánh giá chất lượng model.

AI tạo giọng cùng video 2026-12-10: **173/173 test đạt** (44.098 giây), quét bí mật sạch. Thêm lựa chọn âm thanh AI/TTS; gửi nguyên văn lời đọc tiếng Việt trong prompt, không cần file TTS hoặc ghép giọng ở chế độ AI. Đã kiểm prompt sửa tay/đồng bộ câu đọc, hash và biên nhận theo lời/mode, luồng ảnh và cấu hình cũ, UI tạo/phát trực tiếp; xem bố cục dialog bằng fixture ở 1180×800. Cấu hình hiện tại chọn AI theo yêu cầu, giữ nguyên kế hoạch và media. Chưa gọi tạo video trả phí để kiểm chứng giọng đọc mới.

Sửa lỗi báo giá APIMart 2026-12-10: **162/162 test đạt** (30.631 giây), quét bí mật sạch. GET thực tế cho MiniMax-H3-Max/480P/5 giây trả `unit_price_usd = total_usd = 0.1884`, `quantity = 5`; kiểm tra nhân đơn giá với số giây trước đây chặn nhầm. Dùng `total_usd` của spec đã kiểm làm số tiền xác nhận/ngân sách; vẫn kiểm USD, đơn vị, model, spec, số dương hữu hạn, giá tăng và trần ngân sách. GET sau sửa đã đọc giá thành công; không upload hoặc tạo video trả phí. Có fixture phản hồi đã lọc và kiểm gửi một lượt/ghi chi phí đúng tổng.

Kiểm tra trước bản sửa báo giá 2026-12-10: **160/160 test đạt** (33.791 giây), quét bí mật sạch. Luồng **một prompt đầy đủ → video trực tiếp**, không cần ảnh cảnh/tham chiếu; có thư viện 64 nét vẽ và 60 ảnh minh họa. Đã kiểm thao tác chọn/lưu/hủy phong cách, bố cục gallery ở 1060×780 và 740×600, prompt đầy đủ/ghi đè/ghép lại, gửi video không upload ảnh, tiếp tục task và giữ luồng ảnh cũ. Tạo từ chữ không khởi tạo hay kiểm cấu hình provider ảnh không sử dụng. Đã tạo clip mock cục bộ không cần file ảnh. Chưa gọi tạo video trả phí, chưa đánh giá chất lượng/độ nhất quán của clip thật.

Kiểm tra trước thay đổi này 2026-12-10: **129/129 test đạt** (19.290 giây), quét bí mật sạch. Có video APIMart độc lập với ảnh, khóa riêng, lấy giá tài khoản trước xác nhận, upload ảnh lưu 3 ngày, chống gửi trùng và tiếp tục task cũ không cần lấy giá mới. Có preset Người que đơn giản/2D/anime/truyện tranh, giữ mô tả tùy chỉnh. Giao diện được kiểm tra ở 740×600 bằng dữ liệu giả; chưa dùng khóa thật hay tạo clip trả phí.

Kiểm tra 2026-12-10: `python -m unittest discover -s tests -v -b` đạt **103/103 test** (HTTP giả lập, mock, media cục bộ; không gọi tạo ảnh/video thật trong kiểm thử). Đã kiểm tra tạo nhiều mục đúng danh sách, prompt/mẫu riêng, hủy trước khi tạo, giữ tick mục lỗi, dừng giữa các mục và khi vượt ngân sách. Phát toàn bộ giọng được kiểm tra thứ tự, dừng, chuyển nghe riêng/đổi dự án, thiếu file và lỗi phát; chạy thêm Qt Multimedia thật với 3 WAV cục bộ, tự chuyển đúng thứ tự đến hết (tắt tiếng khi kiểm tra). Phân tích toàn truyện đã kiểm một yêu cầu đầy đủ, từ chối đầu ra thiếu/sai, dùng cache đúng đầu vào, giữ và sao lưu kế hoạch cũ. Chưa gọi phân tích AI thật với prompt mới. Catalog ảnh 9Router trên máy trả về 6 model; chất lượng tạo thật cần người dùng đánh giá.

## Giai đoạn 0 — Chốt nền tảng (chưa code)
- [x] Người dùng duyệt `SPEC.md`, trả lời các câu hỏi mở (2026-12-09).
- [ ] Thiết kế bộ nhân vật và đạo cụ cho kịch bản "xe buýt 19".
- [ ] So sánh model (skill `so-sanh-model`) trong **ngân sách 10 USD**: ảnh trước, rồi 5 cảnh mẫu × 3 model video; giọng ai33 và ElevenLabs.
- [ ] Ghi quyết định chọn model vào `contexte/`.
**Xong khi:** biết chắc AI làm được hoạt hình 2D nhất quán, đã chọn model từng bước.

## Danh sách module (làm từng cái, xong cái nào kiểm tra cái đó)

| # | Module | Xong khi | Giai đoạn |
|---|---|---|---|
| M0 | Nền móng: cấu hình, khóa từ `.env`, thư mục dự án video, trạng thái, nhật ký, chi phí + trần ngân sách | Tạo được dự án; vượt trần thì dừng | 1 |
| M1 | Đọc kịch bản: tách đoạn, làm sạch | Kịch bản xe buýt ra đúng 14 đoạn | 1 |
| M2 | Phân tích cảnh qua 9Router: nhân vật, đạo cụ, ~150 cảnh, kiểm nguyên văn | Ra `ke_hoach.json` đủ cảnh, không mất chữ | 1 |
| M3 | Giọng đọc: ai33, ElevenLabs, Vbee; thời lượng từng cảnh | Có file giọng mọi cảnh, biết tổng thời lượng | 1 |
| M4 | Provider ảnh 9Router/fal và video APIMart/fal | Gọi được provider theo luồng đã chọn | 2 |
| M5 | Ảnh nhân vật & đạo cụ (tùy chọn) | Đủ ảnh tham chiếu đã chọn khi dùng luồng ảnh | 2 |
| — | **Giai đoạn 0: so sánh model (10 USD)** sau M4–M5 | Chọn được model ảnh và video | 0 |
| M6 | Khung hình từng cảnh (tùy chọn) | Storyboard giữ đúng nhân vật khi dùng luồng ảnh | 2 |
| M7a | App desktop duyệt ảnh (PySide6) — đã có khung app từ M0–M3, thêm phần ảnh | Duyệt được storyboard trong app | 2 |
| M8a | Ghép bản xem trước bằng ảnh | Xem được cả phim dạng ảnh có tiếng | 2 |
| M9 | Video từ prompt đầy đủ hoặc ảnh; phân tuyến hero/nền sau | Ra clip đúng nội dung đã xem/sửa | 3 |
| M7b | App duyệt video | Phát và duyệt clip trong app | 3 |
| M8b | Ghép bản cuối: phụ đề, chữ, SFX, nhạc | Ra MP4 hoàn chỉnh | 3 |
| M10 | Kiểm lỗi tự động | Bắt được clip lỗi | 4 |
| M11 | Đóng gói đăng | Có tiêu đề, mô tả, chương, thumbnail, Shorts | 4 |

## Giai đoạn 1 — M0 → M3
- [x] Tuning bước phân tích: nét vẽ theo cấu hình, diễn xuất/diễn biến cụ thể, cách đọc nguyên văn và gợi ý thời lượng; kiểm trường mới, truyền xuống prompt video, giữ kế hoạch cũ. Chất lượng AI thật chờ thử sau phân tích mới.
- [x] M2 đổi sang phân tích toàn truyện một yêu cầu, prompt giữ hành động/thời điểm, kiểm đủ đoạn/nguyên văn/mã tham chiếu; cache theo đầu vào và sao lưu kế hoạch trước khi thay. Có hai file prompt/mẫu JSON cho web. Chưa kiểm chất lượng với AI thật.
- [x] Tạo giọng hiển thị số cảnh xong/lỗi trong lượt hiện tại; khóa nghe khi chạy và nhả nguồn phát để tránh giữ WAV trên Windows. Đã kiểm tra phát bằng Qt và thay file WAV tạm sau khi nhả nguồn.
- [x] Nút Phát toàn bộ giọng: phát nối tiếp đúng thứ tự cảnh, hiển thị tiến độ/cảnh, dừng và báo file thiếu/lỗi, không tạo lại giọng.
- [x] M0 Nền móng (2026-12-09, đã kiểm thử)
- [x] M1 Đọc kịch bản (2026-12-09, kịch bản xe buýt ra 14 đoạn)
- [~] M2 Phân tích cảnh (9Router) — code xong, kiểm thử giả lập đạt; chờ chạy thật với 9Router trên máy
- [~] M3 Giọng đọc — code xong, kiểm thử giả lập đạt; chờ chạy thật với ai33/ElevenLabs (xác nhận task_url ai33)
- [x] App giao diện cho M0–M3 (làm sớm theo yêu cầu, 2026-12-09) — là nền cho M7a
**Xong khi:** kịch bản xe buýt ra được danh sách cảnh đúng nguyên văn và file giọng đủ cảnh.

## Giai đoạn 2 — M4 → M8a
- [x] Thư viện 64 nét vẽ bằng ảnh trong tab Phong cách: tìm, lọc nhóm, xem lớn, sửa mô tả rồi lưu. Đóng gói 60 WebP (4.05 MiB), giữ nguyên bốn prompt cũ; không phụ thuộc StoryToVideo khi chạy.
- [x] Luồng ảnh cho tick từng nhân vật/đạo cụ cần ảnh mẫu. Mục bỏ tick dùng mô tả chữ; không xóa dữ liệu truyện, không yêu cầu ảnh của mục đó. Dữ liệu cũ mặc định chọn tất cả để giữ dấu duyệt.
- [x] Cài đặt nét vẽ: người que, hoạt hình 2D, anime, truyện tranh và tự mô tả bằng tiếng Việt; chỉ đổi khi người dùng chọn/lưu, ảnh cũ giữ lại và cần duyệt ảnh theo nét mới.
- [x] Nút kiểm tra khóa fal trong Cài đặt bằng GET yêu cầu xác thực, không tạo media; dùng ô đang nhập, xử lý phần bao ngoài khi dán khóa, báo 401/403 riêng và không lộ phản hồi chứa khóa. Chưa xác minh khóa thật của người dùng.
- [x] Tab Cảnh có checkbox Show prompt ảnh / Show prompt video để hiện/ẩn độc lập hai cột; bấm đúp mở chỉnh sửa, giữ lựa chọn hiển thị khi tải lại bảng trong phiên app.
- [x] Tab nhân vật/đạo cụ dạng thư viện ảnh: thumbnail, ảnh lớn, phóng to, lọc theo loại/trạng thái và giữ lựa chọn khi tải lại (2026-12-10). Đã kiểm tra chỉ đọc với 16 mục thật, nhận 7 ảnh và 6 ảnh duyệt; dữ liệu dự án không đổi.
- [x] Tạo/nhập/duyệt, chọn phiên bản và sửa prompt trực tiếp trong khung lớn của thư viện; khóa đổi dự án/đóng app khi xử lý. Nhãn prompt cho phép tiếng Việt hoặc tiếng Anh, không tự dịch prompt cũ.
- [x] Ảnh mẫu đầu vào riêng cho nhân vật/đạo cụ: thêm/xem/gỡ, sao chép vào dự án, gửi kèm cho provider, cập nhật chữ ký đầu việc/duyệt và ước tính theo số mẫu. Chưa gọi API ảnh thật để đánh giá độ bám mẫu.
- [x] Tick nhiều nhân vật/đạo cụ để tạo ảnh lần lượt: xác nhận danh sách/ước tính, prompt và mẫu riêng, báo tiến độ, giữ tick mục lỗi, dừng sau mục đang chạy hoặc khi vượt ngân sách; không tự duyệt hay chuyển sang video.
- [~] M4–M6, M7a: đã thêm adapter ảnh 9Router, chọn model ảnh riêng, ảnh tham chiếu và ảnh cảnh có duyệt thủ công; kiểm thử giả lập đạt. Chưa tạo ảnh thật trong lượt phát triển này.
- [ ] M8a: ghép storyboard toàn phim chưa triển khai.
**Xong khi:** xem được toàn bộ phim dạng storyboard có tiếng.

## Giai đoạn 3 — M9, M7b, M8b
- [x] Tùy chọn AI tạo giọng cùng video: lời đọc nguyên văn trong prompt, không bắt buộc TTS; phát âm thanh gốc. Giữ cách ghép giọng riêng và dữ liệu cũ. Đã kiểm thử offline; cần nghe clip thật để đánh giá tiếng Việt.
- [x] APIMart nhận video trực tiếp từ prompt với khung 16:9, không đọc/upload ảnh. Giữ kiểm giá, ngân sách, biên nhận và tiếp tục task cũ; fal báo chưa hỗ trợ luồng chữ trước khi gửi yêu cầu.
- [x] Một ô prompt video đầy đủ ghép nét vẽ, nhân vật, đạo cụ, bối cảnh và chuyển động; sửa tay, lưu, hoặc chủ động ghép lại. Luồng trực tiếp ẩn bước ảnh, giữ giọng và phiên bản cũ. Cần thử hai clip thật trước khi chốt chất lượng.
- [x] Adapter video APIMart MiniMax-H3-Max, 480P/768P/1080P, 5–15 giây; cấu hình và khóa tách riêng fal. Chuyển khóa nhập nhầm trong Cài đặt bằng thao tác rõ ràng, không đọc/đổi khóa thật trong lượt phát triển. Giá/upload/task/retry được kiểm thử giả lập; chất lượng thật chờ thử một cảnh.
- [~] Bản thử hai cảnh: tạo clip riêng bằng MiniMax H3 Max Turbo qua fal.ai, xem clip trong app, ghép giọng từng cảnh bằng FFmpeg. Đã kiểm thử mock/HTTP giả và ghép MP4 thật cục bộ; chờ người dùng chọn model, tạo và đánh giá hai clip thật.
- [ ] Phân tuyến model hero/nền, duyệt video toàn phim và ghép cuối chưa triển khai.
**Xong khi:** ra MP4 hoàn chỉnh của video đầu tiên.

## Giai đoạn 4 — M10, M11
- [ ] Chạy video thứ hai để đo thời gian và chi phí thật.
**Xong khi:** quy trình chạy lặp lại được cho video mới.
