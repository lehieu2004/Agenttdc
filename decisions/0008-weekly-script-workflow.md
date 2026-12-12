# ADR-0008: Kịch bản theo tuần

- **Trạng thái:** Đã triển khai
- **Ngày:** 2026-12-12
- **Thay đổi:** ADR-0005 (viết kịch bản từng ngày lúc 07:00).

## Bối cảnh
Human Director muốn chốt kịch bản cả tuần vào tối Chủ nhật, để trong tuần chỉ quay và dựng video.

## Quyết định
| Khi nào | Lịch trong ứng dụng Claude | Việc |
|---|---|---|
| 20:00 Thứ Bảy | `tdc-goi-y-tuan` | Lên 7 gợi ý (tiêu đề, câu mở đầu, vì sao tuần này) và gửi Telegram |
| Trước 18:00 Chủ nhật | — | Director nhắn bot: chọn hoặc đổi ý, gửi bản nháp |
| 18:00 Chủ nhật | `tdc-kich-ban-tuan` | Viết hoặc chuốt đủ 7 kịch bản, chấm barem, gửi từng kịch bản kèm nút duyệt |
| Mỗi giờ 7:30–23:30 | `tdc-sua-kich-ban-moi-gio` | Sửa kịch bản bị bấm "Cần sửa" và gửi lại |
| 06:45 mỗi ngày | `tdc-kich-ban-hang-ngay` | Dự phòng: hôm nay chưa có kịch bản thì viết |

1. Tin nhắn thường của Director được lưu vào bảng `content_inputs` cho đúng tuần (trước 18:00 Chủ nhật thì cho tuần tới, sau đó thì cho tuần kế tiếp). AI đọc bằng `python -m app.cli content-inputs`.
2. Tin nhắn chỉ là ý tưởng hoặc bản nháp. Không tin nhắn nào duyệt được kịch bản; chỉ nút ✅ Duyệt hoặc web mới duyệt (ADR-0007).
3. Bản nháp của Director được **chuốt lại, không viết mới**: giữ ý, chuyện thật và giọng văn, kèm 3 thay đổi chính.
4. Mỗi kịch bản chấm barem 100 điểm: câu mở đầu 20, một ý chính 15, ví dụ cụ thể 15, dễ đọc thành tiếng 15, dùng được ngay 10, đúng và an toàn 10, độ dài 10, kết thúc 5. Dưới 80 thì AI tự sửa tối đa 2 lần, sau đó ghi rõ cần Director bổ sung gì.
5. Điểm do AI tự chấm, chỉ để tham khảo; quyết định vẫn là của Director.
