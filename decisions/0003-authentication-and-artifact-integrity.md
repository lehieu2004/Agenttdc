# ADR-0003: Đăng nhập Dashboard & niêm phong file phê duyệt

- **Trạng thái:** Đã triển khai (môi trường phát triển)
- **Ngày:** 2026-12-11

## Bối cảnh
Kiểm thử tấn công cho thấy có thể vượt qua Approval Engine: file đã duyệt bị phiên bản mới ghi đè, System Admin tự tạo được Human Director, và header `X-User-Id` cho phép mạo danh Director.

## Quyết định
1. **Đăng nhập:** mật khẩu (scrypt) + token phiên ngẫu nhiên, hết hạn sau 12 giờ; DB chỉ lưu hash. Sai 5 lần khóa 15 phút. Bỏ `X-User-Id` và `/api/auth/dev-personas`. Agent dùng token cấp từ máy chủ.
2. **Tài khoản Director:** không tạo được qua API. Mật khẩu chỉ đặt bằng `python -m app.cli` trên máy chủ.
3. **Niêm phong file:** lưu SHA-256 khi nộp duyệt; kiểm tra lại khi xem trước, duyệt, phát hành và tải về. Sai hoặc thiếu checksum thì từ chối (fail-closed).
4. **Phiên bản:** mỗi lần sản xuất có đường dẫn file riêng. Bản mới `SUPERSEDED` mọi bản trước đang `DRAFT`, `IN_REVIEW`, `APPROVED` hoặc `RELEASED`.
5. **Thứ tự khóa DB:** luôn khóa `tasks` trước `approval_requests` để tránh deadlock.

## Hệ quả
- Sản phẩm tạo trước thay đổi này không có checksum nên phải chạy lại pipeline và duyệt lại.
- `/versions` chỉ nhận file trong thư mục của đúng task.

## Giới hạn còn lại
- Người có quyền truy cập máy chủ hoặc DB vẫn có thể đặt lại mật khẩu Director hay sửa dữ liệu. `audit_logs` chưa được DB chặn sửa/xóa.
- Agent có thể nộp duyệt qua `/versions` + `/submit` mà chưa qua QC tự động; Director vẫn phải duyệt.
- Token phiên nằm trong `sessionStorage`. Trước production cần HTTPS và cân nhắc cookie HttpOnly, 2FA.
