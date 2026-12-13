# ADR-0014: Agent Học hỏi (Agent E)

- **Trạng thái:** **Đã chốt** (Director duyệt toàn bộ thiết kế 2026-12-13). Đã triển khai; chờ dữ liệu thật để nghiệm thu chạy thật.
- **Ngày:** 2026-12-13
- **Chi tiết:** [docs/03-product-requirements/prd-learning-agent.md](../docs/03-product-requirements/prd-learning-agent.md)
- **Liên quan:** ADR-0009 (Agent E = bộ phận 2, 7, 8; bộ nhớ phong cách), ADR-0011 (bản trước–sau của Agent B), ADR-0012 (thông số dựng của Agent C), ADR-0013 (phiếu kiểm tra của Agent D)

## Bối cảnh
- Mục tiêu dài hạn của Phòng Marketing: sau 1–2 tháng AI nắm cách diễn đạt và phong cách dựng của Director, để Director chủ yếu định hướng và duyệt. Không có Agent E, AI mắc lại đúng những lỗi đã được sửa.
- Nguyên liệu học đã được Agent B, C, D lưu trong các bảng chỉ thêm. Nhưng kiểm tra cơ sở dữ liệu thật ngày 2026-12-13: mới có 1 lần "Cần sửa" kịch bản và lần đó xảy ra trước khi có bảng phiên bản, nên **chưa có cặp trước–sau nào dùng được**; 0 video, 0 phiếu kiểm tra, 0 số liệu xem.
- Sổ tay biên tập mục 15 và tiêu chuẩn dựng mục 13 đã chừa chỗ "Quy tắc đã xác nhận", chỉ Director thêm.

## Quyết định đề xuất
1. **Một Agent cho 3 bộ phận** (2, 7, 8), như ADR-0009. Bộ phận 8 là phần chính; bộ phận 7 có ngay phần đo trong hệ thống, phần số liệu xem chờ video được đăng; bộ phận 2 ❓ đề xuất để sau.
2. **Kho phản hồi gốc dùng lại các bảng chỉ thêm đã có** của B, C, D; Agent E chỉ đọc. Thêm bảng `feedback_points` (ý sửa tách từ mỗi cặp trước–sau), chỉ thêm.
3. **Kho quy tắc** là bảng `style_rules` (hai loại: diễn đạt, dựng) và lịch sử `style_rule_events` (chỉ thêm). Trạng thái: Đề xuất → Đã xác nhận / Từ chối; Đã xác nhận → Ngừng áp dụng.
4. **Chỉ Director đổi trạng thái quy tắc**, chặn bằng mã và phân quyền (vai trò mới `LEARNING_AGENT` không có quyền này; quản trị kỹ thuật cũng không), ghi nhật ký khi bị từ chối, có bài kiểm tra tấn công. Quy tắc không phải sản phẩm đối ngoại nên không đi qua Approval Engine, nhưng dùng cùng kiểu kiểm soát.
5. **Các điều kiện đề xuất nằm trong mã**, không chỉ trong lời dặn AI: căn cứ ≥ 2 ý sửa từ ≥ 2 kịch bản hoặc video khác nhau; không dùng ý "riêng cho bài này"; tối đa 5 đề xuất mỗi tuần (gồm cả đề xuất dọn hằng tháng).
6. **Agent B, C đọc quy tắc qua tài liệu sẵn có:** khi Director quyết định, mã viết lại phần giữa hai dấu mốc trong sổ tay mục 15 (diễn đạt) và tiêu chuẩn dựng mục 13 (dựng). Không sửa lịch nào của Agent B, không đổi giờ chạy. Quy tắc dựng đổi con số trong tiêu chuẩn chỉ tạo việc "lên bản tiêu chuẩn mới", không tự đổi mã của Agent C.
7. **Báo cáo tuần Chủ nhật 21:00** ❓ trên trang mới "Học hỏi" của Bảng điều khiển; Telegram chỉ gửi tin báo kèm đường dẫn ❓.
8. **Số liệu xem** ❓: bắt đầu bằng tệp Director tải từ trang quản lý kênh; cổng chính thức của nền tảng làm sau; không tự đọc trang TikTok/YouTube (trái điều khoản).
9. Lập lịch bằng Windows Task Scheduler như Agent A; Claude API chỉ dùng để tách ý sửa, gom nhóm và viết câu đề xuất.

## Đã chốt (2026-12-13)
1. **Xác nhận quy tắc ở cả Telegram:** nút Xác nhận / Từ chối từng quy tắc, chỉ nhận từ tài khoản Telegram của Director, đi qua cùng hàm quyết định trong mã (như ADR-0007). Sửa câu chữ, ngừng áp dụng trên Bảng điều khiển. Thay điểm 7 ở trên ("Telegram chỉ báo").
2. **Số liệu xem:** YouTube lấy tự động qua cổng chính thức (Director cho phép chỉ đọc một lần); TikTok tải tệp tay mỗi tuần.
3. **Bộ phận 2 làm ngay** trong bản 1 (ghi chép video mẫu, đường dẫn Director gửi; không tự theo dõi kênh khác, không chép nội dung).
4. **Báo cáo tuần 21:00 Chủ nhật.**

## Tiêu chí nghiệm thu
PRD mục 10: 11 tiêu chí đo ngay bằng bài kiểm tra tự động (đạt = "Agent Học hỏi đã xây xong"), và 8 tiêu chí chạy thật cần từ 4 đến 8 tuần dữ liệu, có tiêu chí phụ thuộc video thật và việc đăng video.

## Chưa quyết định
Xem PRD mục 13: nơi xác nhận quy tắc, cách lấy số liệu xem, làm bộ phận 2 ngay hay để sau, giờ báo cáo, việc mã tự ghi quy tắc vào sổ tay và tiêu chuẩn dựng.

## Hệ quả
- Thêm vai trò, tài khoản, 5 bảng mới (chỉ thêm), một thư mục mã mới, một trang Bảng điều khiển, một tác vụ lịch. Không sửa mã Agent A–D.
- Sổ tay biên tập và tiêu chuẩn dựng có thêm hai dấu mốc; phần giữa do mã viết.
- Nghiệm thu đầy đủ kéo dài tới khoảng tháng 2/2027.

## Đã triển khai (2026-12-13)
- Mã trong `backend/app/learning/`: `models.py` (6 bảng: `feedback_points`, `style_rules`, `style_rule_events`, `video_metrics`, `channel_notes`, `learning_reports`; mọi bảng trừ `style_rules` chặn sửa, xóa; `style_rules` chặn mọi thay đổi không đi qua hàm quyết định của Director), `rules.py` (đề xuất, quyết định, ghi sổ tay và tiêu chuẩn giữa hai dấu mốc, giữ nguyên kiểu xuống dòng của tệp), `sources.py` (đọc bản trước–sau của Agent B, quyết định video và phiếu Agent D; chỉ đọc), `ai.py` (Claude tách ý sửa, gom nhóm, ghi chép video mẫu), `metrics.py` (tệp CSV TikTok, YouTube qua cổng chính thức chỉ đọc), `notes.py` (ghi chép kênh khác, chặn trích dài, bỏ ghi chép chép lời video), `service.py` (lần chạy tuần, báo cáo, Telegram).
- Vai trò `LEARNING_AGENT`, tài khoản và Agent `learning_agent` "Agent Học hỏi (Agent E)", không quyền duyệt. Đã tạo trên cơ sở dữ liệu thật (không xóa gì).
- Telegram: tin báo tuần kèm đường dẫn; mỗi đề xuất một tin có nút Xác nhận / Từ chối, đi qua cùng hàm quyết định (`telegram_bot.py` thêm một nhánh, nút kịch bản không đổi).
- Đường `/api/learning/...` (xem, quyết định, đề xuất, ghi chép); trang **"Học hỏi"** trên Bảng điều khiển: báo cáo tuần, thẻ quy tắc (Xác nhận / Sửa câu chữ rồi xác nhận / Từ chối / Ngừng áp dụng), cặp trước–sau, số liệu xem, ghi chép kênh khác.
- Lệnh `learning-run`, `learning-report`, `style-rules` (chỉ đọc), `metrics-import`, `youtube-connect`.
- Sổ tay biên tập mục 15 và tiêu chuẩn dựng mục 13 có hai dấu mốc; các lịch của Agent B không sửa, không đổi giờ.
- Tác vụ Windows Task Scheduler `TDC\Agent E - hoc hoi tuan`, 21:00 Chủ nhật, lần đầu 20/12/2026 (`backend/scripts/learning-week.cmd`, nhật ký `backend/logs/learning-week.log`).
- Thư mục `VIDEO/So lieu/TikTok/` cho tệp số liệu TikTok.
- 36 bài kiểm tra tự động (`backend/tests/test_learning_agent.py`).

## Chưa làm
- **Khởi động lại máy chủ** để trang "Học hỏi" và nút Telegram dùng mã mới.
- **Kết nối YouTube:** Director tạo ứng dụng loại "Desktop app" trên Google Cloud (miễn phí, bật YouTube Analytics API và YouTube Data API), rồi chạy `python -m app.cli youtube-connect` một lần. Chưa kết nối thì báo cáo ghi "chưa kết nối", không lỗi.
- Tên cột của tệp TikTok tải về chưa được thử trên tệp thật; mã nhận nhiều cách viết tiếng Anh và tiếng Việt và liệt kê cột lạ. Kiểm lại với tệp thật đầu tiên.
- Nghiệm thu chạy thật: PRD mục 10.2 (4 đến 8 tuần).
