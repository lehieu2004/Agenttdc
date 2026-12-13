# ADR-0016: Màn hình điều khiển Agent trên Bảng điều khiển

- **Trạng thái:** **Đã chốt** (Director yêu cầu làm ngay 2026-12-13, sau ADR-0015). Đã triển khai bản 1.
- **Ngày:** 2026-12-13
- **Liên quan:** ADR-0003 (phân quyền), ADR-0010 (Agent A, lịch Windows), ADR-0011 (Agent B, lịch trong ứng dụng Claude), ADR-0014 (Agent E), ADR-0015 (Bảng điều khiển ra mạng)

## Bối cảnh
- Bảng điều khiển đã ra mạng (`admin.tdcagen.id.vn`). Director muốn điều khiển toàn bộ Agent từ đó.
- Các Agent chạy theo **ba cách khác nhau**:
  - **Lịch Windows** (thư mục `\TDC\` trong Task Scheduler): Agent A (thu thập sáng, chiều, bản tin tuần), Agent E (học hỏi tuần).
  - **Lịch trong ứng dụng Claude**: Agent B (4 lịch). Máy chủ không điều khiển được các lịch này.
  - **Chạy khi được giao**: Agent C (dựng video, trang Sản xuất), Agent D (kiểm duyệt, trang Phê duyệt).

## Quyết định
1. **Trang mới "Agent"** trên Bảng điều khiển: mỗi Agent một thẻ gồm tình trạng (đang bật / tạm dừng), cách chạy, các lịch (lần chạy tới, lần chạy trước, kết quả), 5 lượt chạy gần nhất, đoạn cuối nhật ký.
2. **Ba thao tác**, chỉ cho Agent chạy bằng lịch Windows:
   - **Chạy ngay** một lịch (`schtasks /run`). Bị chặn khi Agent đang tạm dừng.
   - **Tạm dừng**: tắt mọi lịch Windows của Agent và đặt `agents.is_active = false`.
   - **Bật lại**: ngược lại.
   Agent B: chỉ hiển thị, kèm lời nhắc bật/tắt trong ứng dụng Claude. Agent C, D: dẫn sang trang Sản xuất / Phê duyệt để giao việc.
3. **Danh sách lịch và tệp nhật ký nằm cứng trong mã** (`app/services/agent_control.py`). Người dùng chỉ chọn một khóa có sẵn; máy chủ không bao giờ chạy tên lịch hay lệnh lấy từ yêu cầu gửi lên.
4. **Quyền:** chỉ Human Director và quản trị kỹ thuật (`SYSTEM_ADMIN`) xem và thao tác. Các tài khoản Agent bị từ chối và ghi nhật ký (như mọi chỗ khác, ADR-0003). Điều khiển Agent là vận hành, **không** phải duyệt nội dung: không thao tác nào ở đây đổi `approval_status`.
5. **Mọi thao tác ghi nhật ký kiểm toán:** `AGENT_RUN_NOW`, `AGENT_PAUSED`, `AGENT_RESUMED`.

## Chưa làm (bản sau)
- Giao việc tự do bằng lời cho một Agent (cần hàng đợi việc và Agent điều phối; gắn với AI COO).
- Sửa giờ chạy của lịch từ trang web.
- Điều khiển 4 lịch của Agent B (cần chuyển các lịch này về máy chủ).
