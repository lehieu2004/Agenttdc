# ADR-0007: Duyệt kịch bản trên Telegram hoặc web

- **Trạng thái:** Đã triển khai
- **Ngày:** 2026-12-12
- **Thay thế:** Điểm 2 của ADR-0006 (Telegram chỉ thông báo), riêng với **kịch bản**.

## Bối cảnh
Human Director muốn duyệt kịch bản ngay trên Telegram hoặc trên web. Quy tắc dự án là không tạo nhiều hệ thống phê duyệt độc lập.

## Quyết định
1. Telegram là **nút bấm từ xa** của cùng một hệ thống: web và Telegram gọi chung `script_service.review_script`, lưu chung bảng `script_reviews` và nhật ký.
2. Chỉ áp dụng cho kịch bản (tài liệu nội bộ). **Video, hình ảnh và mọi sản phẩm đối ngoại vẫn chỉ duyệt trên Dashboard** qua Approval Engine.
3. Chỉ nghe đúng cuộc chat riêng đã kết nối; kiểm tra cả người bấm và nơi bấm. Nếu có nhiều hơn một Director thì Telegram từ chối.
4. Kết quả duyệt gắn với SHA-256 của kịch bản. AI sửa kịch bản thì duyệt cũ mất hiệu lực. Nút trên tin nhắn cũ không duyệt được bản mới.
5. Kết quả nằm trong cơ sở dữ liệu. AI ghi "đã duyệt" vào tệp kế hoạch cũng không có tác dụng.

## Giới hạn
- Backend và Docker phải đang chạy thì nút mới được xử lý. Telegram giữ thao tác tối đa 24 giờ.
- Người có quyền vào tài khoản Telegram của Director có thể duyệt kịch bản; nên bật xác minh hai bước.
- "Cần sửa" được AI xử lý mỗi giờ từ 7h đến 21h (lịch `tdc-sua-kich-ban-moi-gio` trong ứng dụng Claude), khi ứng dụng đang mở.
