# Phân tích toàn truyện trong một yêu cầu

- Ngày: 2026-12-10
- Trạng thái: Phần chỉ đạo nội dung cảnh đã thay thế/bổ sung bởi `2026-12-10-phan-tich-dien-xuat.md`; cơ chế toàn truyện, kiểm nguyên văn và sao lưu vẫn áp dụng.
- Thay thế: mục 4 về phân tích hai lượt/chia đoạn song song trong `2026-12-09-m0-m3-ky-thuat.md`.

## Bối cảnh
Người dùng thấy cảnh mở đầu marathon thành đứng nghỉ bên đường và nhân vật mang huy chương quá sớm.
Người dùng yêu cầu phân tích toàn truyện một lượt trong tool và có prompt để thử trên ChatGPT web.

## Quyết định
Gửi toàn bộ truyện trong một yêu cầu LLM, trả nhân vật, đạo cụ và toàn bộ cảnh cùng nhau. Đoạn chỉ dùng
để kiểm nguyên văn/thứ tự. Prompt tiếng Việt phân biệt hành động, thời điểm, thiết kế ổn định và đồ vật
tạm thời; nhãn hero/nền không làm thay đổi hành động. Giữ mọi dự án đang có cho tới khi người dùng chủ động phân tích lại.

## Lý do
Truyện hiện tại khoảng 2.118 từ. Chia yêu cầu độc lập làm mất ngữ cảnh giữa mở đầu và cao trào về sau.
Một yêu cầu đầy đủ giúp model có cùng ngữ cảnh khi xác định nhân vật và viết cảnh; chất lượng ngữ nghĩa vẫn cần duyệt.

## Hệ quả
- Một yêu cầu bình thường thay cho một lượt nhân vật cộng nhiều lượt chia đoạn. Nếu kết quả sai và cấu hình
  cho phép thử lại, mỗi lần thử vẫn gửi toàn truyện; không bảo đảm một lần gọi luôn thành công.
- Kiểm đủ đoạn, nguyên văn, thứ tự, prompt không rỗng, mã nhân vật/đạo cụ đúng loại, id cảnh liên tục.
  Đây là kiểm cấu trúc/nội dung lời đọc, không phải bộ kiểm ngữ nghĩa ảnh tự động.
- Lưu `phan_tich_full.json` kèm dấu đầu vào để phục hồi kết quả khi lỗi lưu; không ghép cache chia đoạn cũ.
  Model báo chạm giới hạn đầu ra thì báo lỗi rõ, không lưu kế hoạch cụt, không tự quay lại chia đoạn.
- Phân tích lại chỉ thay kế hoạch sau khi đạt kiểm tra, sao lưu kế hoạch cũ trong `ke_hoach_truoc_phan_tich/`.
  Chia lại có thể đổi mã/liên kết ảnh/giọng; bản sao giữ dữ liệu cũ nhưng không tự khôi phục liên kết mới.
- Hai file trong `livrables/`: prompt phân tích mới toàn truyện và prompt đọc toàn truyện để sửa 191 cảnh
  hiện có. Cả hai có mẫu JSON; bản giữ 191 cảnh không đổi lời đọc. Chưa có nút nhập JSON web trong app.
- Chưa gọi phân tích AI thật trong lượt phát triển; không thay dữ liệu dự án đang làm.
