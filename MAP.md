# MAP — bản đồ dự án WhatIfTools

Cập nhật lần cuối: 2026-12-11 (nút Start 9Router trên thanh công cụ)

> Quy tắc: đọc file này trước khi tìm hoặc tạo file. Đổi cấu trúc thì cập nhật file này trong cùng lượt.

```
WhatIfTools/
├── CLAUDE.md                 # Hướng dẫn gốc cho AI: đọc gì đầu phiên, quy tắc tóm tắt
├── MAP.md                    # Bản đồ này
├── SPEC.md                   # Yêu cầu (đã duyệt): tool nhận kịch bản -> dựng video (9 bước, ổ cắm AI)
├── PLAN.md                   # Danh sách module M0–M11 và tiến độ theo giai đoạn
├── README.md                 # Cài đặt và các lệnh dùng tool
├── config.toml               # Cấu hình: chọn AI từng bước, model 9Router, giọng, ngân sách (không chứa khóa)
├── whatif.bat                # Chạy tool bằng dòng lệnh trên Windows: whatif <lệnh>
├── WhatIfTools.bat           # Mở app, tự cài PySide6 và imageio-ffmpeg khi thiếu
├── requirements.txt          # PySide6 cho app; imageio-ffmpeg cho đo thời lượng và ghép video
├── .mcp.json                 # Kết nối MCP cấp dự án (hiện để trống, xem ghi chú bên dưới)
├── .env                      # Khóa API thật - CHỈ ở máy này, không commit, AI bị chặn đọc
├── .env.example              # Danh sách tên biến khóa API (để trống giá trị)
├── .gitignore                # Chặn .env, du_an/, file media nặng, file tạm
├── .claude/
│   ├── settings.json         # Quyền: chặn đọc .env, chặn lệnh nguy hiểm; hook quét bí mật trước git commit
│   ├── rules/
│   │   ├── cach-lam-viec.md      # Hỏi trước khi code, không ghi đè, không file thừa, tiết kiệm API
│   │   ├── cau-truc-va-map.md    # Vị trí đặt file, bắt buộc cập nhật MAP.md
│   │   ├── quyet-dinh.md         # Khi nào và cách ghi quyết định vào contexte/
│   │   └── bao-mat.md            # Khóa API chỉ trong .env, quét trước commit, xử lý khi lộ khóa
│   ├── skills/
│   │   ├── ghi-quyet-dinh/SKILL.md        # Mẫu và quy trình ghi quyết định
│   │   ├── them-nha-cung-cap-ai/SKILL.md  # Cắm AI mới vào một ổ cắm mà không sửa quy trình
│   │   └── so-sanh-model/SKILL.md         # Test, chấm điểm, chọn model cho từng bước
│   └── agents/
│       ├── soat-xet.md           # Soát thay đổi (SPEC, bảo mật, MAP), chỉ đọc
│       └── nghien-cuu-model.md   # Tra API, giá, giới hạn, quyền thương mại của model mới
├── contexte/
│   ├── 2026-12-09-khoi-dong-du-an.md   # Quyết định D1–D8: thể loại, phạm vi, 100% video 2D, ổ cắm AI, nguồn AI...
│   ├── 2026-12-09-chot-spec.md         # Python, app desktop, giọng ai33 + ElevenLabs, ngân sách giai đoạn 0 = 10 USD
│   ├── 2026-12-09-m0-m3-ky-thuat.md    # 9Router cho phân tích, chỉ thư viện chuẩn, CLI trước, cách chạy tiếp
│   ├── 2026-12-09-app-giao-dien.md     # Chốt PySide6, làm app sớm cho M0–M3, khóa nhập trong app lưu vào .env
│   ├── 2026-12-09-chong-tra-tien-hai-lan.md # Lưu mã việc giọng để thử lại không trả tiền 2 lần; khóa sửa bảng khi đang chạy
│   ├── 2026-12-10-anh-video-tung-canh.md # Ảnh qua 9Router, model tự chọn, clip và ghép giọng từng cảnh thủ công
│   ├── 2026-12-10-apimart-video-net-ve.md # Video qua đúng dịch vụ APIMart, khóa riêng và lựa chọn nét vẽ
│   ├── 2026-12-10-video-tu-prompt-va-thu-vien-net-ve.md # Một prompt tạo video, bỏ bước ảnh bắt buộc, gallery nét vẽ
│   ├── 2026-12-10-video-tao-giong-cung-ai.md # Gửi lời đọc trong prompt để AI tạo cả hình và giọng
│   ├── 2026-12-10-phan-tich-dien-xuat.md # Chỉ đạo biểu cảm, diễn biến, cách đọc và thời lượng từng cảnh
│   ├── 2026-12-10-phan-tich-dau-ra-gon.md # Tham chiếu lời nguồn, dừng từ chối/rỗng, giữ lịch sử phản hồi
│   └── 2026-12-10-phan-tich-toan-truyen.md # Thay chia đoạn bằng một yêu cầu toàn truyện, kiểm và sao lưu
├── sources/
│   ├── kich-ban-xe-buyt-19.md          # Kịch bản mẫu đầu tiên (bản nháp 1) - dùng để test tool
│   └── phan-tich-kenh-mau-miko.md      # Công thức nội dung của kênh mẫu
├── whatif/                   # Mã nguồn Python; lõi HTTP dùng thư viện chuẩn, media cần Qt/FFmpeg
│   ├── __main__.py           # Cho phép chạy: python -m whatif
│   ├── cli.py                # Các lệnh: tao, doc, phan-tich, giong, trang-thai, ds-du-an, kiem-9router, ds-giong
│   ├── config.py             # M0: đọc config.toml và .env
│   ├── router_runtime.py     # Tìm và mở 9Router local chạy nền, kiểm health và tránh mở trùng
│   ├── project.py            # M0: dự án video, ke_hoach.json, nhật ký, chi phí, trần ngân sách
│   ├── util.py               # M0: HTTP, tải file, thử lại, chạy song song, đọc JSON từ AI, đo thời lượng
│   ├── kich_ban.py           # M1: tách đoạn, làm sạch kịch bản
│   ├── phong_cach.py         # 64 preset nét vẽ; giữ 4 prompt cũ, dữ liệu độc lập với StoryToVideo
│   ├── assets/
│   │   └── style_previews/   # 60 ảnh WebP minh họa đóng gói (4.05 MiB), chỉ đọc khi hiển thị
│   ├── app/                  # App giao diện desktop (PySide6)
│   │   ├── __main__.py       # Chạy: python -m whatif.app
│   │   ├── cua_so.py         # Cửa sổ chính, cài đặt phân tích/giọng/ảnh 9Router/video, chọn model ảnh riêng
│   │   ├── hinh_video.py     # Một prompt tạo video, ghép giọng; vẫn có luồng ảnh và tick tham chiếu tùy chọn
│   │   ├── phong_cach.py     # Gallery thẻ ảnh nét vẽ, tìm/lọc nhóm, xem lớn và chọn trong Cài đặt
│   │   ├── thu_vien_anh.py   # Thẻ ảnh, tạo/nhập/duyệt tại chỗ, ảnh mẫu đầu vào, phiên bản, prompt và worker
│   │   └── cai_dat.py        # Sửa config.toml (giữ chú thích) và ghi khóa vào .env
│   ├── providers/            # Ổ cắm AI
│   │   ├── __init__.py       # Bảng đăng ký nhà cung cấp cho từng bước
│   │   ├── llm.py            # 9Router, mock
│   │   ├── tts.py            # ai33, ElevenLabs, Vbee, mock
│   │   ├── nine_router_media.py # Catalog/model ảnh, ảnh tham chiếu, lưu kết quả để tải lại không gửi lại
│   │   ├── media.py          # Đăng ký provider ảnh và định tuyến ảnh/video độc lập
│   │   ├── apimart_media.py   # Video từ chữ/ảnh, giá tài khoản, upload chỉ khi có ảnh, tiếp tục task cũ
│   │   └── fal_media.py      # Queue fal video/ảnh, biên nhận và dự trù ngân sách, provider mock
│   └── buoc/                 # Các bước quy trình
│       ├── phan_tich.py      # M2: toàn truyện một yêu cầu, kiểm đủ cảnh/nguyên văn/mã, cache và sao lưu
│       ├── giong.py          # M3: giọng đọc từng cảnh, thời lượng
│       └── hinh_video.py     # Ghép/lưu prompt video đầy đủ; luồng ảnh tùy chọn, kiểm phiên bản và ghép preview
├── tests/
│   ├── test_m0_m3.py         # Kiểm thử M0–M3 bằng mock và máy chủ giả lập 9Router/ai33
│   ├── test_phan_tich_full.py # Một yêu cầu toàn văn, chặn kết quả thiếu, cache đúng đầu vào, giữ dữ liệu cũ
│   ├── test_app.py           # App/config bằng fixture; không đọc khóa hoặc gọi mạng thật
│   ├── test_router_runtime.py # Start local, cổng bận, lỗi/timeout và không mở trùng, không gọi model
│   ├── test_hinh_video.py    # Duyệt, phiên bản cũ, thử lại và ghép MP4/AAC cục bộ
│   ├── test_hinh_video_app.py # Thao tác dialog media thủ công, không tự chuyển bước
│   ├── test_fal_media.py     # Queue, biên nhận, chi phí, URL và thử lại fal giả lập
│   ├── test_apimart_media.py # T2V/I2V APIMart, không upload ở T2V, giá/lỗi/chống gửi trùng bằng HTTP giả
│   ├── test_nine_router_media.py # Catalog, chọn model, tham chiếu, tải lại, không POST trùng
│   ├── test_media_settings.py # Chọn model ảnh độc lập, tải nền, giữ lựa chọn, lưu vào config tạm
│   ├── test_media_providers.py # Thay adapter ảnh, giữ tuyến video và cấu hình cũ
│   ├── test_thu_vien_anh.py  # Tạo/nhập tại chỗ, đúng mục, duyệt thủ công, bản nháp và khóa worker
│   └── test_media_audio.py   # Đo WAV/MP3, fallback FFmpeg khi thiếu ffprobe, không gọi API
├── du_an/                    # (tự sinh) kịch bản/kế hoạch, phan_tich_full.json, ke_hoach_truoc_phan_tich/, am_thanh/, media/, media_jobs/, nhật ký, chi phí
├── scripts/
│   └── kiem_tra_bi_mat.py    # Quét khóa API trước commit (chạy tay hoặc qua hook)
└── livrables/                # Sản phẩm giao người dùng, media nặng không vào git
    ├── prompt-web-phan-tich-full.txt # Toàn truyện + luật phân tích mới + mẫu JSON, dán/gửi lên web
    └── prompt-web-giu-191-canh.txt   # Toàn truyện + 191 cảnh/nhân vật hiện có + mẫu JSON cập nhật prompt
```

## Ghi chú
- **Có M0–M3 và bản thử ảnh/video từng cảnh của M4–M7/M9.** Chưa có ghép toàn phim; chất lượng hai clip thật chờ kiểm tra sau khi chọn model.
- **MCP:** chưa cần server nào ở cấp dự án. Khi cần (vd: GitHub, fal.ai) thì thêm vào `.mcp.json`, dùng biến môi trường cho khóa, và ghi quyết định vào `contexte/`.
