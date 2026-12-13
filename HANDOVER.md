# HANDOVER — TDC AI Enterprise (Foundation + Core Platform + Phòng Media Pilot)

**Ngày cập nhật:** 2026-12-11  
**Thư mục dự án:** `C:\Users\leh14\.gemini\antigravity\scratch\TDC-AI-ENTERPRISE`  
**Trạng thái:** Hoàn thành môi trường phát triển, Foundation Docs, Core Backend (Approval Engine + RBAC), Media Production Pipeline (FFmpeg + RustFS + Claude API), và Dashboard MVP.

---

## 1. Môi trường đã cài đặt & xác minh trên Windows 11
- **Python:** `3.12.10` + `pip 25.0.1` (`C:\Users\leh14\AppData\Local\Programs\Python\Python312`)
- **WSL2:** `Ubuntu` (đã cài lại sạch sẽ, WSL2)
- **Docker Desktop:** `4.102.0` (`Docker 29.10.1`, `Docker Compose v5.8.1`)
- **FFmpeg / FFprobe:** `Gyan.FFmpeg` (`ffmpeg-9.1-full_build`)
- **Node.js / npm / Git / Claude Code:** Đã có sẵn và hoạt động.

---

## 2. Kiến trúc & Các file đã triển khai

### Tài liệu Foundation (`docs/` & `decisions/`)
- `CLAUDE.md` — Quy ước dự án và nguyên tắc bất biến cho AI/Claude Code.
- `decisions/0001-architecture-foundation.md` — ADR nền tảng kiến trúc.
- `decisions/0002-media-department-pilot-scope.md` — ADR phạm vi Pilot Phòng Media.
- `decisions/0003-authentication-and-artifact-integrity.md` — ADR đăng nhập & niêm phong file.
- `docs/01-company-constitution/README.md` — Hiến chương doanh nghiệp AI.
- `docs/02-organization/organization-design.md` — Ban điều hành, 9 phòng ban, Financial Intelligence Center.
- `docs/03-product-requirements/prd-media-pilot.md` — PRD Core Platform + Phòng Media.
- `docs/04-technical-architecture/technical-architecture.md` — Modular Monolith + Agent Runtime.
- `docs/05-data-architecture/data-architecture.md` — Dữ liệu 3 tầng (`RAW` / `VERIFIED` / `APPROVED`) & nhóm bảng DB.
- `docs/07-security-and-approval/approval-engine-policy.md` — Quy trình & 8 điều kiện kỹ thuật của Approval Engine.
- `docs/08-workflow-architecture/media-production-workflow.md` — Quy trình sản xuất Media (`9:16`, `16:9`, `image_poster_thumb`).
- `docs/10-implementation/implementation-plan-media-pilot.md` — Lộ trình triển khai.

### Hạ tầng & Backend (`infrastructure/` & `backend/`)
- `infrastructure/docker-compose.yml` — `pgvector/pgvector:pg16` (`5432`) + `rustfs/rustfs:latest` (`9000`/`9001`).
- `backend/app/db/models.py` — 9 bảng: `departments`, `users`, `tasks`, `asset_versions`, `approval_requests`, `approval_history`, `audit_logs`, `agents`, `agent_runs`.
- `backend/app/db/seed.py` — Seed phòng ban `MEDIA`, 3 vai trò (`admin` — Human Director, `sysadmin`, `media_agent`) và 3 Agent (`media_strategist`, `media_producer`, `ai_controller_qc`).
- `backend/app/core/security.py` — RBAC fail-closed (token phiên `Authorization: Bearer`, xem ADR-0003), ghi `audit_logs` khi bị từ chối.
- `backend/app/services/approval_engine.py` — 7 trạng thái, bắt buộc `version_id` + `approval_scope`, tự động `SUPERSEDED` bản cũ, niêm phong file bằng SHA-256 (`artifact_integrity.py`), chặn Agent/SystemAdmin tự duyệt.
- `backend/app/services/media_pipeline.py` — Sinh Brief/Script/Storyboard (ưu tiên `ANTHROPIC_API_KEY` / `claude-sonnet-4-20250514`, fallback `GEMINI_API_KEY` hoặc mẫu local) → render Pillow + FFmpeg → QC qua `ffprobe`.
- `backend/app/services/storage_service.py` — Upload/đọc từ RustFS S3 (có fallback local khi test offline).
- `backend/app/api/routes/` — `auth.py`, `org.py`, `tasks.py`, `approvals.py`, `media.py` (tải về chính thức bị khóa cho tới khi `APPROVED`), `agents.py`, `audit.py`.

### Frontend Dashboard (`frontend/`)
- `frontend/src/lib/api.ts` & `frontend/src/app/page.tsx` — Giao diện Next.js gồm:
  - Đăng nhập bằng tài khoản và mật khẩu.
  - Tab **Phòng Media & Approval Center**: tạo task, chạy pipeline, xem trước video/ảnh, duyệt (`APPROVE` / `REVISION_REQUIRED` / `REJECTED`), tải về bản đã duyệt.
  - Tab **Agent Monitoring & Audit Logs**: xem danh sách Agent, lịch sử `agent_runs` và `audit_logs`.

---

## 3. Trạng thái kiểm thử đã xác minh
- **Backend (`backend\.venv\Scripts\pytest.exe -v`):** `21 passed`, gồm test tấn công (`test_approval_bypass.py`) và đăng nhập (`test_auth.py`).
- **Frontend (`frontend\npm run build`):** Biên dịch thành công (`4/4` static pages).

---

## 4. Lệnh khởi chạy hệ thống trên máy
1. Bật **Docker Desktop** từ Windows Start Menu.
2. Khởi chạy DB + Storage và đồng bộ bảng:
   ```powershell
   docker compose -f infrastructure/docker-compose.yml up -d
   cd backend; .\.venv\Scripts\python.exe -m app.db.seed
   ```
   Lần đầu, đặt mật khẩu Director (tối thiểu 12 ký tự):
   ```powershell
   cd backend; .\.venv\Scripts\python.exe -m app.cli set-password admin
   ```
3. Điền `ANTHROPIC_API_KEY` vào file `.env` ở thư mục gốc (không commit `.env`).
4. Chạy Backend (`8000`) & Frontend (`3000`):
   ```powershell
   cd backend; .\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
   cd frontend; npm run dev
   ```
5. **Tự chạy khi mở máy (đã cài):** `infrastructure\start-all.ps1` bật Docker, cơ sở dữ liệu, Backend `8000`, Frontend `3000` (chạy ẩn, cổng nào đang chạy thì bỏ qua). Một lối tắt trong thư mục Startup của Windows gọi tệp này mỗi lần đăng nhập. Nhật ký: `logs\start-all.log`, `backend\logs\backend.log`, `frontend\logs\frontend.log`.
   - Cài lại / gỡ bỏ: `powershell -ExecutionPolicy Bypass -File infrastructure\install-autostart.ps1 [-Remove]`
6. **Truy cập từ ngoài mạng (ADR-0015):** `https://admin.tdcagen.id.vn` (Văn phòng ảo: `/van-phong`). `start-all.ps1` chạy Frontend bản chạy thật chỉ trên `127.0.0.1:3000` và bật đường hầm Cloudflare `tdc-quantri` (`cloudflared`, cấu hình ở `%USERPROFILE%\.cloudflared\config.yml`, nhật ký `logs\tunnel.log`). Trình duyệt gọi `/api/...` cùng địa chỉ; Next.js chuyển sang Backend `127.0.0.1:8000`. Sửa mã Frontend xong phải dựng lại (`npm run build`) và khởi động lại cổng 3000 mới thấy thay đổi.

---

## 5. Hạng mục tiếp theo cần làm (cho AI tiếp nhận)
1. Tích hợp API sinh ảnh/audio/video AI thực tế (ngoài kịch bản Claude) vào `media_pipeline.py` nếu cần.
2. Triển khai **Financial Intelligence Center** (báo cáo tài chính 07:00 `Asia/Ho_Chi_Minh`) và **n8n** scheduling.
3. Telegram đã chạy: gợi ý tuần, kịch bản cả tuần, duyệt và sửa kịch bản (ADR-0006, 0007, 0008). Còn lại: thông báo **Email / Zalo**.
4. Xử lý các giới hạn còn lại trong ADR-0003 (audit log bất biến ở DB, HTTPS, 2FA) trước khi triển khai production.
