# ADR-0012: Agent Dựng video (Agent C)

- **Trạng thái:** **Đã chốt** (Director duyệt 2026-12-13). Đã triển khai mã; chờ nghiệm thu bằng cảnh quay thật.
- **Ngày:** 2026-12-13
- **Chi tiết:** [docs/03-product-requirements/prd-video-editor-agent.md](../docs/03-product-requirements/prd-video-editor-agent.md)
- **Bộ tiêu chuẩn dựng:** [docs/06-content/tieu-chuan-dung-tdc.md](../docs/06-content/tieu-chuan-dung-tdc.md) (bản 1, tạm thời)
- **Liên quan:** ADR-0002, ADR-0004 (video người thật), ADR-0007 (duyệt gắn mã băm), ADR-0009 (Agent C = bộ phận 5), ADR-0011 (kịch bản của Agent B)

## Bối cảnh
- ADR-0004 chốt: Director tự quay, hệ thống chỉ dựng, video dọc trên 60 giây, `Hoàn thành/` chỉ nhận video đã duyệt. Chưa có mã nào làm việc này: `media_producer` chỉ tạo video câm từ một tấm hình tiêu đề.
- Bộ tiêu chuẩn dựng TDC chưa có.
- Ngày 2026-12-13 Director chốt: **hệ thống tự dựng**; **quay điện thoại nhiều đoạn**; phong cách, logo, nhạc **chờ video mẫu**.

## Quyết định đề xuất
1. **Hệ thống tự dựng bằng FFmpeg** theo bộ tiêu chuẩn dựng TDC bản 1. Director chỉ duyệt hoặc ghi "Cần sửa" trên Bảng điều khiển.
2. **Đầu vào là kịch bản đã duyệt**: chỉ dựng khi lần duyệt mới nhất là `APPROVED` và mã băm còn khớp kịch bản hiện tại.
3. **Phụ đề = đúng lời kịch bản đã duyệt.** Nhận dạng giọng nói chỉ dùng để lấy thời điểm và đo độ khớp; khớp dưới 75% thì không dựng.
4. **Nhận dạng giọng nói chạy trên máy** bằng faster-whisper + PhoWhisper (miễn phí, giọng không rời máy). Không dùng dịch vụ trên mạng. Không có công cụ tạo mặt, tạo giọng, lồng tiếng.
5. **Cảnh gốc chỉ đọc:** ghi mã băm trước và sau mỗi lần dựng; tệp tạm ở thư mục làm việc riêng.
6. **Bảng `video_edit_runs` chỉ thêm**, lưu bảng dựng và phiếu đo mỗi lần dựng, để Agent E so video được duyệt ngay với video bị yêu cầu sửa.
7. **Chép vào `Hoàn thành/<số>/` chỉ sau quyết định `APPROVED` của Director**, kiểm tra niêm phong trước khi chép, không ghi đè.
8. Agent `video_editor` trên Bảng điều khiển, không có quyền duyệt. Cách dựng tấm hình tiêu đề cũ giữ cho hình ảnh và bài kiểm tra cũ.
9. **Làm sạch giọng thật** (Director yêu cầu 2026-12-13): lọc ù, giảm ồn nền, giảm tiếng xì, làm rõ, nén nhẹ, chỉnh độ to; dùng bộ lọc sẵn có của FFmpeg, không tải thêm. Không đổi cao độ, tốc độ hay thay giọng.
10. Bản 1 **tắt** biểu đồ, logo, nhạc nền, hình tạo bằng AI; bật lại sau khi Director gửi video mẫu và tệp có giấy phép.

## Đã chốt (2026-12-13)
1. Director duyệt thiết kế và bộ tiêu chuẩn dựng bản 1, cho phép tải công cụ nhận dạng giọng nói và phông chữ.
2. Hệ thống làm hiệu ứng, đồ họa, phụ đề, cắt ghép và **làm sạch giọng**; hình và giọng vẫn là của Director.
3. Khi "Cần sửa": bản 1 dùng **chỉnh nhanh** trên Bảng điều khiển. Việc cho Claude tự đọc ghi chú (bản 2) chưa làm, chờ Director chọn sau.
4. Tên tệp cảnh quay: `01`, `02`... theo thứ tự quay.

## Đã triển khai (2026-12-13)
- Gói `backend/app/video/`: `vntext.py` (đọc số tiếng Việt, chuẩn hóa chữ), `align.py` (ghép lời nói với kịch bản, chọn lần nói cuối đủ câu, lập điểm cắt, phụ đề, chữ lớn), `render.py` (FFmpeg: cắt, làm sạch giọng, vẽ phụ đề và chữ, chèn ảnh, đo), `speech.py` (nhận dạng trên máy), `standard.py` (bộ tiêu chuẩn bản 1, chỉnh nhanh), `service.py` (điều phối, chặn quyền, chép vào `Hoàn thành/` sau duyệt).
- Bảng `video_edit_runs` chỉ thêm (sửa, xóa bị chặn trong mã); đã tạo trong cơ sở dữ liệu thật. Agent `video_editor` đã thêm, không có quyền duyệt.
- Chép vào `VIDEO/Hoàn thành/<số>/` gắn vào bước Director bấm Duyệt (`routes/approvals.py`); tự kiểm tra lại vai trò, trạng thái và niêm phong; không ghi đè.
- Lệnh `video-edit` và `video-runs`; trên Bảng điều khiển: mục Sản xuất có ô "Dựng video từ cảnh quay" kèm chỉnh nhanh và danh sách lần dựng.
- Nhận dạng giọng nói: faster-whisper 1.2.1 (MIT) + **PhoWhisper-medium** của VinAI (giấy phép BSD-3, kiểm tra trên trang mô hình ngày 2026-12-13; khi công bố kết quả cần ghi nguồn bài báo). Mô hình đổi sang dạng chạy nhanh trên máy, lưu ở `backend/.models/` (không đưa lên kho mã). Bật lọc chỉ nghe tiếng người để máy không bịa chữ ở đoạn im lặng. Chạy bằng bộ xử lý thường; thử 20 giây tiếng mất khoảng 4 giây.
- Phông Be Vietnam Pro Bold (SIL OFL) ở `backend/app/assets/fonts/` kèm tệp giấy phép.
- 21 bài kiểm tra mới (`backend/tests/test_video_editor.py`), có một bài dựng thật bằng FFmpeg; toàn bộ 134 bài đạt.

## Chưa làm
- **Nghiệm thu bằng cảnh quay thật** trong `VIDEO/Video gốc/1` (tiêu chí 1, 4, 7, 8, 9, 13 của PRD) — chờ Director quay.
- Máy chủ đang chạy phải **khởi động lại** mới có nút dựng video và bước chép vào `Hoàn thành/`.
- Biểu đồ số liệu, logo, nhạc nền, phong cách theo video mẫu (bộ tiêu chuẩn bản 2).
- Claude tự hiểu ghi chú "Cần sửa".

## Hệ quả
- Thêm thư viện nhận dạng giọng nói vào backend; lần dựng đầu chậm hơn vì tải mô hình.
- Bộ tiêu chuẩn dựng trở thành tài liệu Agent D chấm và Agent E đề xuất sửa; mỗi video ghi phiên bản bộ tiêu chuẩn đã dùng.
- Khi có video mẫu: cập nhật bộ tiêu chuẩn lên bản 2 và ghi lại ở đây.
