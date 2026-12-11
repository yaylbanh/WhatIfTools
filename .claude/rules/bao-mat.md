# Quy tắc: bảo mật và khóa API

- Khóa API **chỉ** nằm trong `.env` ở máy người dùng. `.env` đã có trong `.gitignore` và bị chặn đọc trong `.claude/settings.json`.
- Thêm biến mới thì thêm **tên biến, để trống giá trị** vào `.env.example`.
- Không ghi khóa vào code, config, tài liệu, nhật ký, commit message, hay câu trả lời trong chat. Code đọc khóa từ biến môi trường.
- Không in toàn bộ request hoặc header khi debug. Nếu cần thì che khóa (`sk-...abcd`).
- **Trước mỗi commit** chạy `python scripts/kiem_tra_bi_mat.py`. Báo lỗi thì không commit.
- Lỡ lộ khóa: báo người dùng ngay để thu hồi và tạo khóa mới ở trang nhà cung cấp. Xóa khỏi file thôi là chưa đủ.
- Dịch vụ trung gian (vd ai33) chỉ dùng để test. Video đăng kênh kiếm tiền dùng nguồn có quyền thương mại rõ ràng (xem `contexte/`).
