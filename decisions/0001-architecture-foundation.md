# ADR-0001: Nền tảng kiến trúc & Nguyên tắc vận hành TDC AI Enterprise

- **Trạng thái:** Đã chốt (Foundation v1.0)
- **Ngày:** 2026-12-11

## Các quyết định đã chốt
1. **Kiến trúc ban đầu:** Modular Monolith + Agent Runtime (tránh Microservices sớm).
2. **Mô hình vận hành:** AI chủ động làm việc; Human Director giữ quyền phê duyệt cuối cùng qua Approval Engine.
3. **Trung tâm quản trị:** Dashboard là trung tâm duy nhất; Telegram, Email, Zalo là kênh thông báo/dẫn link.
4. **Báo cáo tài chính hằng ngày:** 07:00 mỗi ngày, múi giờ `Asia/Ho_Chi_Minh`.
5. **Lộ trình:** Hoàn thiện Foundation & môi trường phát triển an toàn trước khi xây Backend, Knowledge, Command Center và Agent Runtime.

## Các nội dung chưa chốt / cần xác minh ở các tài liệu tiếp theo
- Nhà cung cấp và mô hình S3-compatible object storage & backup.
- Chi tiết authentication và cơ chế đăng nhập Dashboard.
- Nhà cung cấp Email và phương thức tích hợp Zalo / quyền API thực tế.
- Phương thức triển khai production, ngân sách API & hạ tầng.
- Chính sách lưu trữ dữ liệu và thời hạn lưu.
- Cơ chế phê duyệt đa kênh chi tiết (liên kết thông báo về Dashboard).
