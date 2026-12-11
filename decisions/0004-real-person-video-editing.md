# ADR-0004: Video người thật — hệ thống chỉ dựng

- **Trạng thái:** Đã chốt yêu cầu, chưa triển khai
- **Ngày:** 2026-12-11

## Quyết định
1. Human Director tự quay mặt và giọng thật. Hệ thống chỉ dựng: cắt, phụ đề, hiệu ứng, hình ảnh. Không tạo giả khuôn mặt hay giọng nói.
2. **Video ngắn (`short_video_vertical`) phải dài trên 60 giây** sau khi dựng.
3. Thư mục làm việc nằm trong `VIDEO/` ở gốc dự án, không đưa lên Git:
   - `Video gốc/<số>/` — cảnh quay của từng video.
   - `Video mẫu/` — video tham khảo phong cách.
   - `Hoàn thành/<số>/` — thành phẩm cùng số với video gốc.
4. Chỉ video đã được Human Director `APPROVED` trên Dashboard mới được đưa vào `Hoàn thành/`.

## Tiêu chí nghiệm thu
- `Video gốc/1` cho ra một video 9:16 (1080x1920) dài trên 60 giây, có phụ đề tiếng Việt, hiệu ứng và hình ảnh chèn.
- QC từ chối video ngắn có thời lượng từ 60 giây trở xuống.
- Không ghi đè hay sửa file trong `Video gốc/`.
