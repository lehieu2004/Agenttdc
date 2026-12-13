# ADR-0015: Đưa Bảng điều khiển ra mạng — chạy trên máy Director, mở qua Cloudflare Tunnel

- **Trạng thái:** **Đã chốt** (Director chọn phương án A ngày 2026-12-13). **Đã triển khai 2026-12-13:** `https://admin.tdcagen.id.vn` (đường hầm `tdc-quantri`, tên miền mua ở PA Việt Nam, nameserver chuyển về Cloudflare). Đã thử từ ngoài mạng: `/` và `/van-phong` mở được, `/api/...` đòi đăng nhập, đường khác của máy chủ Python không ra ngoài.
- **Cấu hình đường hầm (không đưa vào git, là bí mật):** `%USERPROFILE%\.cloudflared\config.yml`, tệp khóa `<id>.json` và `cert.pem` cùng thư mục.
- **Ngày:** 2026-12-13
- **Liên quan:** ADR-0001 (kiến trúc nền tảng), ADR-0003 (đăng nhập và phân quyền)

## Bối cảnh
- Director muốn trang web của hệ thống chính là **Bảng điều khiển**: đăng nhập từ bất cứ đâu, điều khiển toàn bộ Agent, duyệt nội dung, xem Văn phòng ảo 3D.
- Máy chủ Python khá nặng: có mô hình nhận dạng giọng nói PhoWhisper (`backend/.models/`) và phần dựng video. Các gói máy chủ miễn phí (Render, Railway) không đủ bộ nhớ, bị ngủ khi không dùng và không giữ được lịch chạy 07:00.
- Ba phương án đã xét: **A.** chạy trên máy Director rồi mở ra mạng qua Cloudflare Tunnel; **B.** thuê máy chủ riêng chạy Docker 24/7; **C.** ghép các dịch vụ đám mây miễn phí (Vercel + Render + Supabase). C bị loại vì lý do trên.

## Quyết định
1. **Chọn A trước**, chuyển sang B khi cần chạy 24/7 không phụ thuộc máy Director. Cách đóng gói giữ nguyên để việc chuyển chỉ là chép sang và chạy lại.
2. **Một địa chỉ duy nhất ra mạng.** Trình duyệt chỉ gọi `/api/...` trên cùng địa chỉ với Bảng điều khiển; Next.js chuyển tiếp sang máy chủ Python ở `127.0.0.1:8000` (`frontend/next.config.mjs`). Máy chủ Python, cơ sở dữ liệu, kho tệp **không** mở cổng nào ra mạng.
3. **Mở ra mạng bằng Cloudflare Tunnel** (`cloudflared`): kết nối đi ra từ máy, không mở cổng trên bộ định tuyến, có HTTPS sẵn.
4. **Bảng điều khiển chạy bản chạy thật** (`next build` + `next start`), không chạy bản phát triển khi đã mở ra mạng (`infrastructure/start-all.ps1`).
5. **Bảo mật không đổi so với ADR-0003:** bắt buộc đăng nhập, khóa tài khoản khi đoán sai mật khẩu nhiều lần, quyền duyệt chỉ của Human Director và được chặn ở máy chủ. Next.js nâng lên bản vá 15.1.12 trước khi mở ra mạng.
6. Văn phòng ảo 3D phục vụ tại `/van-phong` trên cùng địa chỉ (trang tĩnh, dựng bằng `docs/tien-do/tinh_van_phong.py`).

## Hệ quả
- Hệ thống chỉ hoạt động khi máy Director bật và có mạng; lịch 07:00 lỡ nếu máy tắt. Đây là lý do để chuyển sang B sau.
- Màn hình điều khiển Agent (bật/tắt, giao việc, xem nhật ký từng Agent) là việc làm tiếp, chưa có trong quyết định này.
