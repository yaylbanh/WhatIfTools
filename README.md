# WhatIfTools

Dựng video hoạt hình AI dạng "Chuyện gì xảy ra nếu..." từ kịch bản viết sẵn. Hiện có tạo dự án, phân tích cảnh, giọng đọc và **tạo video trực tiếp từ một prompt cho từng cảnh**. Không cần vẽ nhân vật/đạo cụ hay ảnh cảnh trước. Chưa có ghép tự động cả phim.

## Mở app (cách dễ nhất)
**Bấm đúp `WhatIfTools.bat`.** Lần đầu app tự cài PySide6 và FFmpeg đóng gói qua imageio-ffmpeg (cần mạng, vài phút). Sau khi cập nhật code, đóng app cũ và mở lại file này.

Trong app:
**▶ Start 9Router** nằm cạnh **Kiểm tra 9Router** trên thanh công cụ. Bấm để mở bản 9Router đã cài trên máy và chờ báo sẵn sàng; nếu đã chạy thì giữ nguyên. Nút dùng địa chỉ trong Cài đặt → Phân tích, chạy nền không mở cửa sổ terminal và không gọi AI. Dùng được ngay cả khi chưa chọn dự án. Nếu chưa cài 9Router/Node.js hoặc cổng đang bị ứng dụng khác chiếm, app báo rõ để xử lý.

1. **⚙ Cài đặt**: chọn model 9Router, giọng (ai33, ElevenLabs hoặc Vbee), nhập API key. Khóa được lưu vào `.env` trên máy.
2. **＋ Dự án mới**: chọn file kịch bản hoặc dán kịch bản vào.
3. **① Phân tích toàn truyện** → gửi toàn bộ kịch bản trong một yêu cầu, nhận nhân vật/đạo cụ và toàn bộ cảnh. Xem kết quả ở tab *Cảnh* và *Nhân vật & đạo cụ*. Prompt ảnh/video mới bằng tiếng Việt, giữ hành động và đồ vật theo thời điểm trong truyện.
4. **② Tạo giọng** → chọn cảnh, bấm **▶ Nghe**. Hoặc bấm **▶ Phát toàn bộ giọng** để nghe lần lượt tất cả cảnh theo thứ tự kịch bản, xem số cảnh đang phát và bấm **■ Dừng** khi cần. Dùng file đã tạo, không gọi API; nếu thiếu file thì báo cảnh thiếu trước khi phát, lỗi phát thì dừng và chỉ rõ cảnh. Đổi dự án hoặc nghe riêng một cảnh sẽ kết thúc lượt nghe toàn bộ. Bấm đúp vào lời đọc để sửa, rồi tạo giọng lại cho cảnh đó.
- Tick **Chế độ thử** để chạy toàn bộ mà không gọi AI, không tốn tiền.

## Phân tích kịch bản

Đầu ra AI dùng mã câu nguồn thay cho chép lại toàn bộ lời truyện. App kiểm đủ câu, đúng thứ tự và ghép nguyên văn vào kế hoạch. Mỗi yêu cầu vẫn chứa toàn truyện; các mã câu không phải các lượt phân tích riêng. Nếu model từ chối hoặc trả kế hoạch hoàn toàn rỗng, app dừng và giữ kế hoạch cũ; phản hồi từng lượt được giữ trong bản nháp để xem lỗi.

Mã nhân vật/đạo cụ có dấu được chuẩn hóa cùng các tham chiếu; nếu hai mã trở thành trùng nhau hoặc có tham chiếu không tồn tại thì vẫn báo lỗi. File prompt web phân tích mới dùng mã lời nguồn, kết quả cần được app kiểm và dựng lại lời đọc; không chép JSON thô đè lên kế hoạch.

Phân tích mới nhận nét vẽ đã chọn và chỉ đạo biểu cảm, tư thế, diễn biến trong cảnh, cách đọc lời kể và thời lượng gợi ý. Ví dụ kiệt sức cần vai sụp/chân nặng, khán giả bỏ về phải quay lưng và bước rời đi; không chỉ gắn nhãn cảm xúc. Chỉ dẫn được đưa vào prompt video, phần cách đọc áp dụng khi chọn AI tạo giọng cùng video. Giữ nguyên lời kịch bản.

Kế hoạch cũ không tự có chỉ dẫn mới. **Phân tích lại từ đầu** dùng luật mới và sao lưu kế hoạch cũ; chia lại có thể đổi mã cảnh/liên kết media nên cần xem kết quả trước khi tạo tiếp. Prompt video sửa tay vẫn giữ; dùng **Ghép lại prompt từ nội dung và nét vẽ** khi muốn lấy chỉ dẫn mới vào phần hình.

Phân tích mới không chạy riêng từng đoạn; đoạn chỉ dùng để kiểm lời đọc. Kết quả thiếu đoạn/sai nguyên văn/thiếu prompt/sai mã tham chiếu bị chặn trước khi lưu. Model báo giới hạn đầu ra thì báo lỗi, không nhận kế hoạch cụt. Kết quả đã nhận lưu tại `phan_tich_full.json` để phục hồi nếu lỗi lưu. Dự án có kế hoạch vẫn được giữ nguyên; **Phân tích lại từ đầu** chỉ thay sau khi có kết quả hợp lệ và đã sao lưu trong `ke_hoach_truoc_phan_tich/`, nhưng mã cảnh mới có thể không khớp ảnh/giọng cũ.

Thử trên web: gửi nguyên file `livrables/prompt-web-phan-tich-full.txt` để phân tích mới, hoặc `livrables/prompt-web-giu-191-canh.txt` để đọc toàn truyện và sửa prompt cho 191 cảnh đang làm. Cả hai đã kèm kịch bản và mẫu JSON đầu ra. File 191 cảnh là bản chụp dự án lúc xuất; kết quả web cần kiểm tra trước khi áp dụng, app chưa có nút nhập JSON web. Không chép JSON cập nhật prompt đè lên `ke_hoach.json`.

## Thử hai video trực tiếp từ prompt

1. **Cài đặt → Phong cách**: chọn thẻ ảnh, hoặc tìm “người que” rồi chọn nét thích. Có 64 preset, lọc theo nhóm, xem ảnh lớn và sửa mô tả bằng tiếng Việt. Bấm **Lưu** để áp dụng. Các ảnh trong thư viện là minh họa nét vẽ; mở/xem/chọn không gọi AI.
2. **Cài đặt → Video**: chọn **APIMart**, cách tạo trực tiếp từ prompt và âm thanh **AI tạo giọng cùng video**. Nhập khóa từ apimart.ai; model MiniMax-H3-Max hỗ trợ 480P/768P/1080P, 5–15 giây. Nếu đã nhập nhầm khóa APIMart ở fal, dùng **Chuyển khóa đã nhập nhầm ở fal** rồi Lưu.
3. Chọn một cảnh → **③ Tạo video cảnh đang chọn**. Tool ghép sẵn **một prompt video đầy đủ** gồm nét vẽ, mô tả nhân vật/đạo cụ của cảnh, bối cảnh, hành động và máy quay. Sửa ngay trong ô đó nếu cần. Không có bước tạo/duyệt ảnh trong luồng này.
4. Lời đọc của cảnh tự ghép vào cuối prompt để AI kể bằng tiếng Việt trong video. Sửa lời đọc ở bảng Cảnh nếu cần. Chọn độ dài đủ đọc câu → **Tạo video và giọng**. App lấy giá tài khoản và hiện xác nhận trước khi gửi; tạo từ chữ không upload ảnh hoặc file TTS.
5. Clip xong → **Phát video có tiếng** để kiểm tra hình và câu đọc. Model có thể đọc lệch chữ hoặc đổi chất giọng giữa các cảnh; cần nghe thử trước khi làm nhiều cảnh. Làm tương tự cảnh thứ hai.

Không cần tạo giọng riêng trong chế độ AI. Nếu muốn dùng giọng TTS đã có, chọn **Ghép giọng riêng** trong Cài đặt → Video rồi dùng các nút tạo giọng và ghép xem trước như trước. Cấu hình cũ thiếu lựa chọn âm thanh giữ luồng ghép giọng riêng.

Không cần phân tích lại truyện để đổi nét vẽ hoặc chuyển sang tạo trực tiếp. Mô tả cảnh có sẵn được dùng để ghép prompt video. Nếu đã sửa tay prompt đầy đủ, bản sửa được giữ nguyên; bấm **Ghép lại prompt từ nội dung và nét vẽ** để đưa nét vẽ/mô tả mới nhất vào ô, rồi Lưu. Giọng và file ảnh/video cũ vẫn giữ lại. Thử hai cảnh để đánh giá chuyển động và độ nhất quán nhân vật trước khi làm nhiều cảnh.

[Tài liệu APIMart MiniMax-H3-Max](https://docs.apimart.ai/en/api-reference/videos/minimax-h3/max) xác nhận chế độ tạo từ chữ; prompt tối đa 7.000 ký tự. Adapter fal hiện tại dùng video từ ảnh, nên cần chọn APIMart cho luồng trực tiếp.

## Luồng tạo từ ảnh (tùy chọn)

Chọn cách tạo từ ảnh trong **Cài đặt → Video** nếu muốn kiểm bố cục bằng ảnh trước. Cấu hình cũ chưa có lựa chọn cách tạo vẫn giữ luồng ảnh. Các chức năng ảnh dưới đây không bắt buộc khi tạo video trực tiếp từ prompt.

1. Mở **Cài đặt → Vẽ ảnh → Nhà cung cấp ảnh**. Chọn **9Router**, bấm **Lấy danh sách model ảnh từ 9Router** và chọn model muốn dùng; API key dùng chung với tab Phân tích. Hoặc chọn **fal.ai** để dùng bộ FLUX.2 Flash; nhập khóa fal.ai ở tab Video. Cấu hình của mỗi bên được giữ riêng khi đổi qua lại, model phân tích và provider video không đổi. Nhà cung cấp mới cần thêm adapter tương ứng; không phải mọi API đều chỉ cần thay URL.
2. Trong **Video → Nhà cung cấp video**, chọn đúng nơi cấp khóa. **APIMart** dùng khóa từ apimart.ai, model MiniMax-H3-Max, clip 5–15 giây. Nếu đã nhập nhầm khóa APIMart ở fal, bấm **Chuyển khóa đã nhập nhầm ở fal** rồi **Lưu**. Không cần gửi khóa trong chat. Khi Tạo video, app lấy giá tài khoản ở nền và hiện xác nhận trước khi upload/tạo clip; dùng ảnh đầu vào lưu 3 ngày tại APIMart. Upload có thể tính thêm phí nếu tài khoản bật upload trả phí; phí trả về được ghi nhận. **fal.ai** vẫn có cấu hình/khóa riêng và nút kiểm tra chỉ đọc như trước.
3. Chọn một dòng trong tab **Cảnh**, mở cửa sổ làm cảnh. Tick những nhân vật/đạo cụ cần **dùng ảnh mẫu**; chỉ các mục đã tick cần tạo/nhập và duyệt ảnh. Mục bỏ tick được mô tả bằng chữ trong prompt, vẫn giữ trong truyện. Cấu hình cũ mặc định tick tất cả để giữ ảnh đã duyệt.
4. Trong tab **Cảnh**, tick **Show prompt ảnh** / **Show prompt video** để hiện từng cột (mặc định ẩn); bấm đúp prompt để mở và chỉnh sửa. Hai lựa chọn hiển thị được giữ khi tải lại bảng trong phiên app. Tạo giọng riêng cảnh này, tạo ảnh cảnh và duyệt ảnh sau khi xem. Ảnh cảnh phải 16:9; model cần nhận được ảnh tham chiếu. Model/adapter chưa hỗ trợ sẽ bị chặn trước khi tạo; hiện hỗ trợ nhiều ảnh qua Codex, NanoBanana và Antigravity. Nếu model trả sai tỉ lệ, vẫn xem được ảnh nhưng cần tạo/nhập bản 16:9 để duyệt.
5. Chọn số giây đủ chứa giọng → **Tạo video** → **Ghép giọng xem trước** → phát kết quả. Lặp lại với cảnh thứ hai. Mỗi nút chỉ làm một bước; không tự chạy cảnh khác.

Các phiên bản được giữ trong `du_an/<ten>/media/`. Đổi prompt, tham chiếu hoặc giọng sẽ làm ảnh/clip cũ cần kiểm tra lại. Chế độ thử tạo ảnh và clip giả để kiểm tra thao tác, không thể dùng chúng cho lượt tạo AI thật.

Tab **Nhân vật & đạo cụ** hiển thị thẻ ảnh cùng trạng thái duyệt. Bấm một thẻ rồi **Tạo ảnh / Nhập ảnh / Duyệt ảnh**, chọn phiên bản và sửa/lưu prompt ngay ở khung lớn bên phải, không mở popup làm ảnh. **Phóng to** mở rộng khung ảnh tại chỗ. Có tìm theo tên/mã, lọc nhân vật/đạo cụ và lọc đã có ảnh/chưa có ảnh/đã duyệt. Bản nháp prompt được giữ khi đổi thẻ trong phiên làm việc; bấm Lưu prompt để lưu xuống dự án. Khi tạo/nhập ảnh, app khóa đổi mục/dự án và chờ hoàn thành trước khi đóng.

**Vẽ nhiều mục một lần:** tick ô trên từng thẻ, hoặc **Tick tất cả đang hiện**, rồi bấm **Tạo ảnh đã chọn (N)**. App xác nhận danh sách và tổng giá ước tính, sau đó vẽ lần lượt bằng prompt đang sửa và ảnh mẫu riêng từng mục; ảnh cũ được giữ thành phiên bản. Tick vẫn được giữ khi lọc, nên danh sách xác nhận bao gồm cả mục đang ẩn (có báo số lượng). Mục xong tự bỏ tick, mục lỗi/chưa làm giữ tick để thử tiếp, không tự duyệt ảnh hoặc tạo video. **Dừng sau ảnh đang vẽ** hoàn tất lượt đang gửi rồi dừng trước mục tiếp theo; vượt trần ngân sách cũng dừng.

Nếu đang chờ kết quả, bấm lại để lấy tiếp lượt cũ. Khi mất phản hồi lúc gửi, kiểm tra lịch sử nhà cung cấp trước khi dùng **Bắt đầu lượt mới**; lượt mới có thể tính thêm phí. Giá ảnh bằng 0 nghĩa là **chưa đặt giá/theo gói**, nên trần chi phí chưa tính được phần này; đặt giá ước tính nếu cần kiểm soát ngân sách ảnh.

API đã được kiểm tra bằng phản hồi giả lập; chất lượng ảnh/video thật cần đánh giá trên hai cảnh thử sau khi chọn model. APIMart đã có adapter video riêng; chưa có adapter ảnh APIMart hoặc kết nối ảnh APIMart trực tiếp qua 9Router được xác minh.

**Chỉnh nét vẽ:** mở **Cài đặt → Phong cách**, chọn ảnh mẫu hoặc sửa mô tả rồi Lưu. Thư viện chứa 60 mẫu từ StoryToVideo cùng bốn preset cũ: Người que đơn giản, Hoạt hình 2D đơn giản, Anime 2D và Truyện tranh. 60 ảnh WebP được đóng gói cùng tool, không cần mở StoryToVideo. Không tự đổi phong cách khi mở Cài đặt. Trong luồng ảnh, đổi phong cách cần tạo/nhập lại và duyệt ảnh theo nét mới; trong luồng trực tiếp, xem/sửa prompt video theo nét mới rồi tạo clip. Không tự tạo lại media.

Ô prompt cho phép nhập tiếng Việt hoặc tiếng Anh. Prompt cũ không tự dịch; nội dung mới gửi nguyên văn cùng phong cách chung. **Nhập ảnh** là chọn ảnh làm kết quả cho nhân vật/đạo cụ.

**Ảnh mẫu đầu vào:** chọn nhân vật/đạo cụ → **Thêm ảnh mẫu** (tối đa 4 PNG/JPEG/WebP, mỗi ảnh tối đa 15 MB) → xem/gỡ mẫu nếu cần → viết prompt → **Tạo ảnh**. Mẫu được sao chép vào dự án và gửi kèm tới provider, không tự trở thành ảnh thành phẩm. **Xem mẫu** hiển thị mẫu trong khung lớn; bấm **Xem kết quả** để quay lại. Có thể chọn file ảnh nhân vật nhỏ tuổi trong thư mục `media` làm mẫu cho cùng người khi trưởng thành; mỗi người khác nhau nên có mẫu riêng. Model cần hỗ trợ ảnh tham chiếu, không hỗ trợ thì app báo lỗi trước khi gửi yêu cầu tạo. Đổi/gỡ mẫu làm ảnh đã duyệt cần được tạo/nhập lại cho đúng đầu vào; các phiên bản cũ vẫn được giữ.

## Cài đặt (Windows)
1. **Python 3.11 trở lên**, khi cài nhớ tick "Add python.exe to PATH". App tự cài các gói trong `requirements.txt` khi cần.
2. **FFmpeg**: ưu tiên bản trong PATH; app dùng bản đóng gói nếu chưa cài. Đo thời lượng giọng bằng ffprobe nếu có, hoặc FFmpeg đóng gói. Cài tay bằng `python -m pip install -r requirements.txt`.
3. **9Router** đang chạy (giống tool dub-voice, mặc định `http://localhost:20128/v1`).
4. Sao chép `.env.example` thành `.env`, điền khóa cần dùng (`AI33_API_KEY`, `ELEVENLABS_API_KEY`, `VBEE_APP_ID` + `VBEE_TOKEN`, `NINE_ROUTER_API_KEY`, `APIMART_API_KEY`, `FAL_KEY`). Dùng app thì nhập trong Cài đặt là được.
5. Mở `config.toml`, điền:
   - `[phan_tich.9router] model`: tên model trong 9Router.
   - `[giong.ai33] voice_id`, `[giong.elevenlabs] voice_id` hoặc `[giong.vbee] voice_id`.

## Dùng bằng dòng lệnh (không cần app)
Mở cmd ở thư mục này:

```bat
whatif kiem-9router                                   :: kiểm tra 9Router chạy và trả lời được
whatif ds-giong ai33 --nha vbee                       :: xem danh sách giọng Vbee qua ai33 để chọn voice_id
whatif tao xe-buyt-19 --kich-ban sources\kich-ban-xe-buyt-19.md   :: M0: tạo dự án
whatif doc xe-buyt-19                                 :: M1: xem kịch bản tách đoạn (không gọi AI)
whatif phan-tich xe-buyt-19                           :: M2: chia cảnh, nhân vật, đạo cụ
whatif giong xe-buyt-19                               :: M3: giọng đọc từng cảnh
whatif trang-thai xe-buyt-19                          :: xem tiến độ và chi phí
```

- **Chạy thử miễn phí:** thêm `--mock` ngay sau `whatif` (vd `whatif --mock phan-tich xe-buyt-19`). Không gọi AI thật.
- **Lỗi giữa chừng:** chạy lại đúng lệnh đó, phần đã xong được bỏ qua.
- **Sửa lời đọc** trong `du_an/<ten>/ke_hoach.json` rồi chạy lại `giong`: chỉ cảnh bị sửa được tạo lại.
- Dữ liệu mỗi video nằm ở `du_an/<ten>/` (không đưa lên git).

## Kiểm thử
```bat
python -m unittest discover -s tests -v
```
Dùng mock và máy chủ giả lập 9Router/ai33, không tốn tiền.
