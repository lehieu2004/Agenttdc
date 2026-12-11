# Media Production Workflow — Phòng Media

**Phiên bản:** 1.0  
**Trạng thái:** Foundation Draft

## 1. Quy trình tổng quát (End-to-End)

```text
[1. Human Director tạo Task]
        |
        v
[2. Media Strategist / Script Agent] -> Brief + Kịch bản + Storyboard (v1)
        |
        v
[3. Media Production Worker] -> Tạo ảnh/clip/audio qua AI API + Render FFmpeg
        |
        v
[4. AI Controller (QC)] -> Kiểm tra định dạng, tỷ lệ, thời lượng, chất lượng
        |
        +--- Lỗi kỹ thuật ---> Quay lại bước 3
        |
        v (Đạt QC -> IN_REVIEW)
[5. Director Approval Center (Dashboard)]
        |
        +--- REVISION_REQUIRED ---> Tạo version mới (v2) -> Quay lại bước 2/3
        +--- REJECTED ------------> Đóng yêu cầu
        +--- APPROVED ------------> Mở khóa tải về (Downloadable Asset)
```

## 2. Quy chuẩn đầu ra theo `approval_scope`

| Scope ID | Loại sản phẩm | Tỷ lệ / Định dạng chuẩn | Ghi chú |
|---|---|---|---|
| `short_video_vertical` | Video ngắn (TikTok / Reels / Shorts) | `9:16` (1080x1920), `.mp4` (H.264 + AAC) | Dài trên 60 giây (ADR-0004); hook 3 giây đầu, phụ đề rõ ràng. |
| `long_video_landscape` | Video dài (YouTube) | `16:9` (1920x1080), `.mp4` (H.264 + AAC) | Cần kịch bản theo chương, thumbnail đi kèm. |
| `image_poster_thumb` | Hình ảnh / Poster / Thumbnail | `16:9` / `1:1` / `4:5`, `.png` hoặc `.jpg` | Đảm bảo độ nét, text dễ đọc ở kích thước nhỏ. |

## 3. Quy tắc kiểm soát phiên bản
- Mỗi lần chỉnh sửa tạo `version_id` mới (`v1`, `v2`, ...).
- Khi `v2` được tạo sau `REVISION_REQUIRED` hoặc chỉnh sửa hậu duyệt, `v1` tự động chuyển sang `SUPERSEDED` nếu từng ở trạng thái `APPROVED`.
