# Technical Architecture — Modular Monolith + Media Pilot

**Phiên bản:** 1.0  
**Trạng thái:** Foundation Draft

## 1. Kiến trúc tổng thể (Local / Docker Compose)

```text
+-------------------------------------------------------------------+
|                        Next.js Dashboard                          |
|         (Task Board | Media Preview | Approval Center)            |
+---------------------------------+---------------------------------+
                                  | REST / JSON (Auth + RBAC)
+---------------------------------v---------------------------------+
|                    FastAPI Modular Monolith                       |
|  [auth] [org] [tasks] [approval] [assets] [agents] [media_pipe]   |
+--------+-------------------+-------------------+------------------+
         |                   |                   |
+--------v--------+ +--------v--------+ +--------v--------+
|   PostgreSQL    | |  Object Storage | |  Media Worker   |
|   + pgvector    | | (MinIO / Local) | | (Python+FFmpeg) |
+-----------------+ +-----------------+ +--------+--------+
                                                 |
                                        +--------v--------+
                                        | AI Inference API|
                                        | (Claude/Gemini) |
                                        +-----------------+
```

## 2. Công nghệ & Vai trò từng thành phần
- **Backend (`Python 3.12 + FastAPI`):** Xử lý nghiệp vụ, RBAC, Approval Engine, quản lý Task, Asset versioning và điều phối Agent Runtime.
- **Frontend (`Next.js`):** Giao diện Dashboard duy nhất để quản lý công việc, xem trước video/ảnh và thực hiện phê duyệt.
- **Database (`PostgreSQL + pgvector`):** Lưu dữ liệu nghiệp vụ, lịch sử phê duyệt (`approval_history`), kiểm toán (`audit_logs`) và tri thức vector.
- **Object Storage (`MinIO` S3-compatible trong Docker Compose):** Lưu file gốc, file trung gian, video/ảnh thành phẩm theo `version_id`.
- **Media Processing (`FFmpeg`):** Ghép video, chuyển tỷ lệ khung hình (9:16, 16:9), chèn âm thanh/phụ đề, xuất thumbnail.
- **AI Inference (`.env`):** Kết nối Claude API / Gemini API ở runtime. Không hardcode key trong code.

## 3. Cấu trúc Module trong Backend (Modular Monolith)
- `auth/`: Xác thực người dùng, tách biệt role `HUMAN_DIRECTOR`, `SYSTEM_ADMIN`, `AGENT_SERVICE`.
- `org/`: Phòng ban (`departments`), vai trò (`roles`), quyền (`permissions`).
- `tasks/`: Quản lý nhiệm vụ, phân công, kết quả.
- `approval/`: **Approval Engine** — kiểm soát chuyển trạng thái, `version_id`, `approval_scope`, khóa phát hành/tải về chính thức.
- `assets/`: Quản lý phiên bản file (`asset_versions`), presigned/authenticated download.
- `agents/`: Agent Registry, `agent_runs`, tool permissions.
- `media_pipeline/`: Logic tạo Brief, Script, Storyboard, gọi AI media API và chạy FFmpeg worker.
