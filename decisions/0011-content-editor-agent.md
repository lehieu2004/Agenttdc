# ADR-0011: Agent Biên tập nội dung (Agent B)

- **Trạng thái:** **Đã chốt** (Director duyệt cả 6 phần ngày 2026-12-12). Đang triển khai.
- **Ngày:** 2026-12-12
- **Chi tiết:** [docs/03-product-requirements/prd-content-editor-agent.md](../docs/03-product-requirements/prd-content-editor-agent.md)
- **Liên quan:** ADR-0005, ADR-0007, ADR-0008, ADR-0009 (Agent B = bộ phận 3 và 4), ADR-0010 (kho số liệu Agent B đọc)

## Bối cảnh
Agent B đang chạy bằng 4 lịch trong ứng dụng Claude (ADR-0008). Kiểm tra ngày 2026-12-12 cho thấy:
- Lịch sửa mỗi giờ ghi đè kịch bản, nên bản bị Director chê mất hẳn; `script_reviews` chỉ còn ghi chú và mã băm. Agent Học hỏi (Agent E) sẽ không có nguyên liệu.
- Quy tắc viết được chép riêng trong từng lịch và đã bắt đầu lệch nhau.
- Ý tưởng tuần thiếu số liệu căn cứ có nguồn và ngày, ý chính, thời lượng.
- Agent B không hiện trên Bảng điều khiển.

## Quyết định đề xuất
1. **Kho phản hồi gốc:** bảng mới `script_versions`, chỉ thêm, lưu toàn văn mỗi phiên bản kịch bản. Mã lưu bản Director vừa quyết định trong cùng lần ghi với quyết định, và lưu bản vừa gửi Telegram nếu cơ sở dữ liệu đang chạy. Bản trước và bản sau được ghép theo thời gian, không cần AI tự ghi.
2. **Bản nháp của Director** được nối với bản chuốt qua trường `draft_input_ids` trong tệp kế hoạch.
3. **Sổ tay chung** `docs/06-content/so-tay-bien-tap.md` là nơi duy nhất chứa quy tắc viết. Các lịch chỉ giữ các bước và các lệnh cấm an toàn. Mục "Quy tắc đã xác nhận" chỉ Director thêm.
4. **Ý tưởng tuần đủ 7 trường**; thêm `evidence`, `key_points`, `duration_target_sec` vào tệp kế hoạch (chỉ thêm, không đổi trường cũ).
5. **Agent `content_editor`** trên Bảng điều khiển, không có quyền duyệt; lệnh `content-run` là lệnh ghi duy nhất các lịch được chạy, và chỉ ghi được lần chạy của Agent B.
6. **Lệnh tự kiểm tra `script-check`** (chỉ đọc): độ dài, mã dữ kiện, số nội bộ, câu cấm.
7. Giữ nguyên giờ chạy các lịch, barem, cách duyệt bằng nút Telegram hoặc web.

## Đã chốt (2026-12-12)
1. Duyệt cả 6 phần, gồm thêm trường vào tệp kế hoạch trong `VIDEO/` và lệnh tự kiểm tra `script-check`.
2. **Giữ tên cũ** 3 nhóm nội dung: "Kiến thức dễ hiểu", "Tài chính & hàng hóa", "Góc nhìn cá nhân" (nội dung vẫn theo phạm vi ADR-0009).
3. **Director sửa ở cả hai nơi:** trên Google Sheet khi ngồi máy tính, trên bot Telegram khi dùng điện thoại. Vì vậy thêm việc ghi lại lần sửa trên Sheet: lịch sửa mỗi giờ đọc cột lời thoại, thấy khác tệp kế hoạch thì lưu bản của Director qua lệnh `script-sheet-edit` (mã ghi, không nhờ AI tự giác), cập nhật tệp kế hoạch theo bản của Director và gửi lại để Director bấm Duyệt đúng bản sẽ quay (duyệt vẫn gắn mã băm, ADR-0007).
4. **Thời điểm:** phần lưu bản trước và bản sau chạy trước 18:00 Chủ nhật 13/12; sổ tay, mẫu ý tưởng mới, ghi lần chạy, tự kiểm tra và ghi lần sửa trên Sheet áp dụng cho các lịch từ thứ Hai 14/12.

## Đã triển khai (2026-12-12)
- Bảng `script_versions` (chỉ thêm; sửa, xóa bị chặn trong mã) — `backend/app/db/models.py`.
- Lưu bản Director vừa quyết định cùng lần ghi quyết định (`script_service.review_script`); lưu bản vừa gửi Telegram (`app/notify.py`, gửi vẫn chạy khi cơ sở dữ liệu tắt).
- `backend/app/services/script_history.py` và các lệnh: `script-history`, `script-sheet-edit` (nhận ngày dạng 12/12/2026 như Sheet hiển thị), `script-check`, `content-run`. `content-inputs` in thêm `id`.
- Agent `content_editor` (seed và tự tạo ở lần ghi chạy đầu tiên), không có quyền duyệt.
- Tin gợi ý tuần đủ 7 phần, phần thiếu ghi "(thiếu)"; tệp kế hoạch cũ vẫn gửi như trước.
- Sổ tay `docs/06-content/so-tay-bien-tap.md` phiên bản 1, kèm danh sách câu cấm **tạm thời**.
- Sửa câu Telegram "sửa từ 7h đến 21h" thành "7:30 đến 23:30" cho khớp lịch.
- 24 bài kiểm tra mới (`backend/tests/test_content_editor.py`); toàn bộ 113 bài đạt.

## Chưa làm
- **4 lịch chưa chuyển sang sổ tay** (theo lịch Director chọn: từ thứ Hai 14/12, sau đợt Chủ nhật). Nội dung mới soạn sẵn; nội dung cũ đã lưu bản sao để quay lại.
- Máy chủ đang chạy phải **khởi động lại** thì nút Duyệt/Cần sửa trên Telegram mới lưu bản trước. Lệnh gửi Telegram thì đã lưu ngay.
- Danh sách câu cấm và câu lưu ý cuối video: chờ Director chốt.
- Trang Bảng điều khiển riêng để xem cặp trước–sau: để Agent E làm.

## Hệ quả
- Khi 4 lịch chuyển xong: cập nhật ADR-0008 (lịch đọc sổ tay, ghi lần chạy, ghi lần sửa trên Sheet).
