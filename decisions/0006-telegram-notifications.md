# ADR-0006: Thông báo qua Telegram

- **Trạng thái:** Đã triển khai
- **Ngày:** 2026-12-11

## Quyết định
1. Gửi hai loại tin cho Human Director: kịch bản mỗi ngày và sản phẩm chờ duyệt. Zalo tạm hoãn theo yêu cầu.
2. Telegram chỉ để **thông báo**; không nhận lệnh, không duyệt qua Telegram.
3. Kết nối bằng `python -m app.notify setup`. Chỉ người mở link dùng một lần mới được kết nối, nên người lạ tìm thấy bot cũng không nhận được tin.
4. Token nằm trong `.env`, không đưa lên Git và không xuất hiện trong thông báo lỗi.
5. Telegram lỗi thì quy trình duyệt vẫn chạy bình thường.
