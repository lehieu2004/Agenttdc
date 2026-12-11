# PRD — Core Platform & Phòng Media (Pilot v1.0)

**Phiên bản:** 1.0  
**Trạng thái:** Foundation Draft

## 1. Mục tiêu sản phẩm
Xây dựng nền tảng quản trị & phê duyệt cốt lõi (**Core Platform**) kết nối với quy trình sản xuất của **Phòng Media (Media Production)** để tạo ra các sản phẩm Video ngắn, Video dài và Hình ảnh/Poster/Thumbnail có kiểm soát chặt chẽ, truy vết phiên bản và tải về sau khi được Human Director phê duyệt.

## 2. Đối tượng sử dụng & Quyền hạn
- **Human Director:** Giao nhiệm vụ, xem tiến độ, duyệt/yêu cầu sửa/từ chối sản phẩm trên Dashboard, tải về tài sản đã `APPROVED`.
- **System Admin:** Quản trị hạ tầng, tài khoản, cấu hình kỹ thuật (không có quyền thay thế Human Director duyệt nội dung).
- **AI COO / AI Controller / Media Agents:** Thực thi tác vụ, kiểm tra chất lượng, nộp yêu cầu duyệt (`IN_REVIEW`), **không** có quyền tự duyệt hay đổi `approval_status` sang `APPROVED`/`RELEASED`.

## 3. Yêu cầu chức năng cốt lõi (MVP Phòng Media)

### 3.1. Quản lý nhiệm vụ (Task Board)
- Tạo yêu cầu sản xuất media (loại sản phẩm, kênh mục tiêu, mô tả/brief, deadline).
- Theo dõi trạng thái: `TODO` → `IN_PROGRESS` → `QC_REVIEW` → `WAITING_APPROVAL` → `DONE` / `REVISION_REQUIRED`.

### 3.2. Quy trình sản xuất Media
- **Giai đoạn chuẩn bị:** Sinh Brief chi tiết, Kịch bản (Script), Storyboard/Shot list.
- **Giai đoạn sản xuất:** Sinh hình ảnh/poster/thumbnail hoặc clip/audio qua AI API (cấu hình qua biến môi trường), ghép nối/cắt ghép/resize/render qua **FFmpeg** theo đúng tỷ lệ khung hình từng kênh (9:16 cho Shorts/Reels/TikTok, 16:9 cho YouTube).
- **Giai đoạn QC:** AI Controller kiểm tra thông số kỹ thuật (độ phân giải, thời lượng, tỷ lệ, không thiếu file) và đối chiếu yêu cầu gốc trước khi đẩy sang Approval Center.

### 3.3. Approval Center (Dashboard)
- Hiển thị bản xem trước (video player, image preview), kịch bản, `version_id`, `approval_scope`.
- Nút thao tác của Human Director: `APPROVE`, `REVISION_REQUIRED` (kèm ghi chú sửa), `REJECT`.
- Chỉ sản phẩm ở trạng thái `APPROVED` mới mở khóa nút **Tải về (Download)** chính thức và ghi nhận `published_assets` / `audit_logs`.

## 4. Tiêu chí nghiệm thu (Acceptance Criteria)
1. Agent không thể gọi API hoặc thao tác DB để tự chuyển trạng thái sang `APPROVED` hoặc `RELEASED` (kiểm chứng bằng automated test).
2. Sửa nội dung sau khi duyệt bắt buộc tạo `version_id` mới (`SUPERSEDED` bản cũ) và phải duyệt lại.
3. Tạo và render được ít nhất 1 sản phẩm hoàn chỉnh cho mỗi nhóm: Video ngắn (9:16), Video dài (16:9), Hình ảnh/Thumbnail, xem trước và tải về từ Dashboard sau khi duyệt.
