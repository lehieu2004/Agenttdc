# ADR-0002: Triển khai Vertical Slice đầu tiên — Phòng Media (Media Production)

- **Trạng thái:** Đã chốt
- **Ngày:** 2026-12-11

## Quyết định
Ưu tiên hoàn thiện **Phòng Media (Media Production)** làm vertical slice nghiệp vụ đầu tiên trên nền tảng **Core Platform (Approval Engine + Dashboard + Agent Runtime)**.

## Phạm vi Pilot Phòng Media
1. **Đầu ra chính:**
   - Video ngắn (TikTok / Reels / Shorts).
   - Video dài (YouTube).
   - Hình ảnh / Poster / Thumbnail.
2. **Mức độ tự động hóa:**
   - Tạo Brief, Kịch bản, Storyboard và tạo/xử lý media tự động (AI API + FFmpeg).
   - Dừng ở bước **tải về (Downloadable Approved Asset)** sau khi Human Director phê duyệt trên Dashboard (chưa auto-publish lên mạng xã hội ở giai đoạn này).
3. **Nguyên tắc kiểm soát:**
   - Mọi sản phẩm media đều phải qua `AI Controller` (QC) và `Human Director` (Approval Center).
   - Bắt buộc tách `approval_scope` theo kênh/định dạng (ví dụ: bản duyệt cho `tiktok_short` không mặc nhiên hợp lệ cho `youtube_long`).
