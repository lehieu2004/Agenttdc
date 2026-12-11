# Implementation Plan — Core Platform & Phòng Media Pilot

**Phiên bản:** 1.0  
**Trạng thái:** Foundation Draft

## Lộ trình từng bước (từ Foundation đến sản phẩm chạy được)

### Bước 1: Development Foundation (Giai đoạn 2)
- Tạo `docker-compose.yml` (PostgreSQL + pgvector, MinIO S3-compatible).
- Tạo skeleton `backend/` (Python 3.12 + FastAPI + Alembic/SQLAlchemy + pytest) và `frontend/` (Next.js).
- Thiết lập `.env.example` (không chứa key thật).
- **Nghiệm thu:** `docker compose up -d` chạy ổn định; backend `/health` và frontend chạy được ở local.

### Bước 2: Core Backend & Approval Engine (Giai đoạn 3)
- Triển khai schema DB cốt lõi (`users`, `roles`, `departments`, `tasks`, `approval_requests`, `approval_history`, `asset_versions`, `audit_logs`).
- Triển khai RBAC tách biệt `HUMAN_DIRECTOR`, `SYSTEM_ADMIN`, `AGENT_SERVICE`.
- Triển khai **Approval Engine** + bộ test kiểm tra Agent **không thể** tự duyệt hoặc vượt rào trạng thái.
- **Nghiệm thu:** Toàn bộ unit/integration test cho Approval Engine & RBAC pass 100%.

### Bước 3: Command Center / Dashboard (Giai đoạn 5 - MVP)
- Màn hình Task Board (tạo yêu cầu sản xuất media, theo dõi trạng thái).
- Màn hình Approval Center (xem trước video/ảnh/kịch bản, nút `APPROVE` / `REVISION_REQUIRED` / `REJECT`, tải về bản `APPROVED`).
- **Nghiệm thu:** Human Director thao tác trọn vẹn luồng tạo task → duyệt → tải về trên Dashboard.

### Bước 4: Media Agent Runtime & FFmpeg Pipeline (Giai đoạn 6 + 8 Pilot)
- Xây dựng Media Pipeline (Brief → Script/Storyboard → AI Media Generation → FFmpeg assembly/resize → AI Controller QC → nộp `IN_REVIEW`).
- Tích hợp lưu trữ asset lên MinIO theo `version_id` và `approval_scope`.
- **Nghiệm thu:** Tạo tự động và duyệt thành công ít nhất 1 Video ngắn (9:16), 1 Video dài (16:9), và 1 Hình ảnh/Thumbnail.
