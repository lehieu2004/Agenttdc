# CLAUDE.md — TDC AI Enterprise

## 1. Tổng quan dự án
**TDC AI Enterprise** là hệ thống AI Agent mô phỏng cơ cấu tổ chức và phương thức vận hành của một doanh nghiệp thực tế phục vụ hệ sinh thái TDC.
- **Trạng thái hiện tại:** Giai đoạn 1 — **FOUNDATION** (đang hoàn thiện tài liệu nền tảng, chưa viết code nghiệp vụ và chưa tạo Agent).
- **Ngôn ngữ làm việc:** Tiếng Việt.

## 2. Nguyên tắc vận hành bất biến
1. **AI chủ động làm việc:** AI nghiên cứu, phân tích, lập kế hoạch, phân công, sản xuất nội dung, kiểm tra chất lượng và đề xuất phương án.
2. **Human Director giữ quyền phê duyệt cuối cùng:**
   - Mọi đầu ra chính thức và sản phẩm đối ngoại PHẢI được Human Director phê duyệt qua **Approval Engine** trước khi phát hành.
   - Không Agent nào được tự phê duyệt, tự xuất bản, tự gửi nội dung đối ngoại, hoặc tự sửa `approval_status`.
   - Kiểm soát bằng cơ chế kỹ thuật (tách biệt quyền quản trị kỹ thuật và quyền duyệt nội dung), không chỉ dựa vào prompt.
3. **Dashboard là trung tâm quản trị duy nhất:** Telegram, Email, Zalo chỉ là kênh thông báo, nhận yêu cầu và cung cấp đường dẫn về Dashboard. Không tạo nhiều hệ thống phê duyệt độc lập.
4. **Báo cáo tài chính hằng ngày:** 07:00 mỗi ngày theo múi giờ `Asia/Ho_Chi_Minh`.

## 3. Kiến trúc mục tiêu
- **Mô hình:** Modular Monolith + Agent Runtime (chưa dùng Microservices).
- **Stack dự kiến:** Python 3.12 + FastAPI (Backend), Next.js (Frontend), PostgreSQL + pgvector (Database), n8n (Automation), S3-compatible storage, Docker Compose.
- **Tách biệt vai trò:** Claude Code là môi trường phát triển; Claude API là suy luận runtime (Claude Code không phải máy chủ chạy 24/7).

## 4. Quy tắc phát triển cho Claude Code
- **Không viết code hoặc tạo Agent** khi chưa hoàn thiện tài liệu Foundation và tiêu chí nghiệm thu từng giai đoạn.
- **Không tự ý tạo cấu trúc thư mục hàng loạt** trước khi hoàn thiện tài liệu thiết kế.
- **Không để API key / secrets trong mã nguồn.**
- **Không tự ý xóa dữ liệu, reset môi trường hoặc ghi đè cấu hình.**
- **Ghi nhận mọi quyết định kiến trúc quan trọng** vào `decisions/` và phân biệt rõ thiết kế dự kiến với chức năng đã triển khai.

## 5. Bản đồ tri thức dự án (graphify)
- Bản đồ nằm ở `graphify-out/` (không đưa vào lịch sử git): `graph.json`, `GRAPH_REPORT.md`, `graph.html`.
- **Trước khi trả lời câu hỏi về kiến trúc, liên kết giữa tài liệu và mã, hoặc "X nằm ở đâu / ai gọi Y":** xem `graphify-out/GRAPH_REPORT.md` hoặc chạy `graphify query "<câu hỏi>"`, `graphify def|callers|callees <tên>` trước khi tìm thủ công trong tệp.
- Bản đồ là ảnh chụp tại lần dựng gần nhất; khi trích dẫn, đọc lại đúng dòng trong tệp gốc để xác nhận.
- **Cập nhật:** phần mã tự dựng lại sau mỗi lần commit (git hook). Sau khi thêm hoặc sửa tài liệu (`docs/`, `decisions/`, `*.md`), chạy `/graphify . --update`.
