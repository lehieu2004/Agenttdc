# ADR-0013: Agent Kiểm duyệt (Agent D)

- **Trạng thái:** **Đã chốt** (Director duyệt 2026-12-13). Đang triển khai.
- **Ngày:** 2026-12-13
- **Chi tiết:** [docs/03-product-requirements/prd-qc-agent.md](../docs/03-product-requirements/prd-qc-agent.md)
- **Liên quan:** ADR-0003 (niêm phong tệp), ADR-0004, ADR-0007 (duyệt gắn mã băm), ADR-0009 (Agent D = bộ phận 6), ADR-0010 (kho số liệu), ADR-0011 (Agent B tự kiểm kịch bản), ADR-0012 (Agent C)

## Bối cảnh
- Agent `ai_controller_qc` chỉ là tên; việc thật là đo kích thước khung cho video thẻ tiêu đề cũ.
- Agent C tự đo rồi **tự nộp** video sang chờ duyệt. Giữa Agent C và Director chưa có lớp kiểm độc lập nào.
- Agent B đã tự kiểm kịch bản (`script-check`), nhưng không ai kiểm cái Director thực sự sắp xem: tệp video, lời nói thật, chữ trên hình, số liệu ở thời điểm video ra đời.
- Danh sách câu cấm và câu lưu ý cuối video vẫn là bản tạm (ADR-0009 điểm 9, ADR-0011).

## Quyết định đề xuất
1. **Agent D kiểm 5 nhóm** trên tệp video (đo lại, không dùng số đo của Agent C): kỹ thuật theo bộ tiêu chuẩn dựng; khớp kịch bản đã duyệt (mã băm, phụ đề, lời nói thật, chữ trên hình); số liệu đối chiếu kho đã xác minh tại thời điểm kiểm; tuân thủ nội dung tài chính; cảnh gốc không bị sửa.
2. **Ba kết quả mỗi mục:** Đạt / Chưa đạt / Cần người xem; mục Chưa đạt có mức CHẶN hoặc CẢNH BÁO.
3. **Chèn Agent D giữa Agent C và Director:** Agent C chỉ tạo bản nháp; Agent D kiểm rồi mới chuyển BẢN NHÁP → IN_REVIEW. Đây là **quyền chuyển trạng thái duy nhất** của D. Với video ngắn, chỉ D hoặc Director được nộp.
4. **Phiếu kiểm tra** lưu trong bảng mới `qc_reports`, **chỉ thêm** (sửa, xóa bị chặn trong mã), gắn mã băm tệp, mã băm kịch bản, phiên bản bộ tiêu chuẩn và phiên bản danh sách câu. Hiện cạnh nút Duyệt trên Bảng điều khiển. Agent E đọc phiếu nối với quyết định của Director.
5. **Danh sách câu dùng chung một nguồn** (sổ tay biên tập mục 12–14) cho Agent B và Agent D; tách thành "câu cấm" (chặn) và "câu cần người xem" (gắn cờ).
6. **Vai trò mới `QC_AGENT`**, tài khoản `qc_agent`. Agent D không duyệt, không từ chối, không phát hành, không sửa video, kịch bản hay danh sách câu.
7. Nhận dạng lời nói trên thành phẩm dùng cùng công cụ chạy trên máy như Agent C (PhoWhisper, giọng không rời máy).
8. Không sửa luồng duyệt của Approval Engine; mọi chặn mới đều có bài kiểm tra tấn công.

## Đã chốt (2026-12-13)
Director duyệt toàn bộ thiết kế và chọn cả 5 phương án đề xuất:
1. Danh sách câu bản đề xuất (35 câu cấm, 16 câu cần người xem) — sổ tay biên tập phiên bản 2, mục 12–13.
2. Câu lưu ý bản B1, chỉ hiện chữ 4 giây cuối — sổ tay mục 14, tiêu chuẩn dựng 1.1 mục 10.
3. Có mục CHẶN thì trả lại; chỉ Director có nút "Vẫn gửi duyệt".
4. Có cho Claude đọc câu lấp lửng, chỉ gắn thêm cờ.
5. Giữ bảng mức và hạn số quá cũ như đề xuất.

### Các câu đã hỏi
1. Danh sách câu cấm và câu cần người xem (PRD, Phụ lục A).
2. Câu lưu ý cuối video và cách hiện (PRD, Phụ lục B).
3. Khi có mục CHẶN: trả lại (Director có nút "Vẫn gửi duyệt") / gửi nhưng tô đỏ / chỉ cảnh báo.
4. Có cho Claude đọc câu "lấp lửng" (chỉ gắn thêm cờ) không.
5. Bảng mức CHẶN/CẢNH BÁO và hạn "số quá cũ".

## Hệ quả
- Agent C đổi một chỗ: thôi tự nộp, gọi Agent D. Bài kiểm tra của Agent C cần chỉnh theo.
- Mỗi video thêm vài phút kiểm (mục tiêu ≤ 5 phút).
- Nghiệm thu đầy đủ phải chờ video thật đầu tiên của Agent C.

## Đã triển khai (2026-12-13)
- Mã Agent D trong `backend/app/qc/`: `rules.py` (đọc danh sách câu từ sổ tay), `numbers.py` (đọc số viết bằng chữ), `checks.py` (5 nhóm, 30 mục), `service.py` (chạy kiểm, ghi phiếu, gửi duyệt hoặc trả lại, báo Telegram).
- Bảng `qc_reports` chỉ thêm dòng; vai trò và tài khoản `qc_agent`; Agent `ai_controller_qc` đổi tên "Agent Kiểm duyệt (Agent D)".
- Approval Engine chỉ thêm bước kiểm người nộp và phiếu khớp mã băm; luồng duyệt không đổi.
- Agent C thôi tự nộp, gọi Agent D sau khi tạo bản nháp; luôn thêm câu lưu ý 4 giây cuối (tiêu chuẩn dựng 1.1).
- Đường `/api/qc/...`, lệnh `qc-video`, `qc-reports`; khung phiếu trên Bảng điều khiển cạnh nút Duyệt.
- 48 bài kiểm tra tự động trong `backend/tests/test_qc_agent.py` (gồm video lỗi cố ý tạo bằng FFmpeg).

## Chưa làm
- Tiêu chí 10, 11, 12 của PRD cần video thật từ cảnh quay trong `Video gốc/1`: đo thời gian kiểm, so tỷ lệ lời khớp với Agent C, theo dõi báo nhầm 2 tuần.
- Chưa chạy tạo bảng và tài khoản trên cơ sở dữ liệu thật; cần chạy lệnh khởi tạo rồi khởi động lại máy chủ.
