# ADR-0009: Cơ cấu Phòng Marketing — 8 bộ phận chức năng, 5 Agent

- **Trạng thái:** **Đã chốt** (Director chốt 2026-12-13: giữ 8 bộ phận chức năng, 5 Agent). Đã triển khai cả 5 Agent, đang chạy thử và chờ nghiệm thu; xem ADR-0010 đến ADR-0014.
- **Ngày:** 2026-12-12 (đề xuất) · 2026-12-13 (chốt)
- **Chi tiết:** [docs/02-organization/marketing-department-design.md](../docs/02-organization/marketing-department-design.md)
- **Liên quan:** ADR-0002 (Phòng Media thí điểm), ADR-0004 (video người thật), ADR-0005, ADR-0008 (kịch bản tuần)

## Bối cảnh
Director đã trao đổi với ChatGPT về một phòng AI Agent Marketing để xây thương hiệu TDC về hàng hóa phái sinh (cà phê Arabica, Robusta, nguyên liệu công nghiệp) trên TikTok và YouTube. ChatGPT đề xuất 8 bộ phận. Hệ thống hiện tại mới có Phòng Media với 3 Agent và quy trình kịch bản tuần.

Đối chiếu cho thấy hệ thống đã làm tốt khâu ý tưởng, kịch bản và duyệt kịch bản, nhưng **chưa có**: nghiên cứu thị trường, nghiên cứu truyền thông, phân tích hiệu quả và học phong cách.

## Quyết định
1. Phòng Marketing là một **khối do AI CMO phụ trách**, ghép từ các phòng đã có trong `organization-design.md`, không phải phòng ban thứ 10. Giai đoạn này Director đóng vai CMO.
2. Giữ **8 bộ phận chức năng** như đề xuất của ChatGPT, nhưng chỉ chạy **5 Agent**:
   - A. Dữ liệu thị trường (bộ phận 1), là Agent đầu tiên của Financial Intelligence Center.
   - B. Biên tập nội dung (bộ phận 3 và 4), mở rộng từ `media_strategist` và các lịch kịch bản tuần.
   - C. Dựng video (bộ phận 5), là `media_producer`.
   - D. Kiểm duyệt (bộ phận 6), mở rộng từ `ai_controller_qc`.
   - E. Học hỏi (bộ phận 2, 7 và 8), mới.
3. **Bộ nhớ phong cách** gồm kho phản hồi gốc (chỉ thêm, không sửa), kho quy tắc diễn đạt và kho quy tắc dựng. Agent E chỉ được **đề xuất** quy tắc. Chỉ Director đổi được trạng thái quy tắc, và ràng buộc này phải được kiểm soát bằng phân quyền trong mã nguồn.
4. Số liệu thật trong kịch bản chỉ được lấy từ tầng *đã xác minh*.
5. Giữ lịch tuần hiện có (ADR-0008) cho tới khi Director quyết định khác.

## Thứ tự triển khai đề xuất
1. Lưu bản trước và bản sau cho mỗi lần Director sửa kịch bản. Hiện `script_reviews` chỉ lưu ghi chú và mã băm, nên đây là điều kiện để học phong cách. **Đã làm 2026-12-12, xem ADR-0011.**
2. Viết bộ tiêu chuẩn dựng TDC và danh sách câu cấm (Director chốt nội dung).
3. Agent A với 3–4 nguồn đầu tiên.
4. Agent E và kho quy tắc.
5. Mở rộng Agent D sang kiểm tra nội dung.

## Đã chốt
- **2026-12-12 — Người xem chính:** lãnh đạo, quản lý doanh nghiệp, giữ như ADR-0005. Hàng hóa phái sinh được trình bày như công cụ quản trị rủi ro giá cho doanh nghiệp, không phải công cụ đầu cơ. Nhóm nội dung "Kiến thức giao dịch" đổi thành "Kiến thức phòng ngừa rủi ro".
- **2026-12-12 — Phạm vi chủ đề:** giai đoạn đầu chỉ làm cà phê (Arabica, Robusta) và nhóm nguyên liệu công nghiệp. Thay phạm vi rộng "Tài chính & hàng hóa" của ADR-0005.
- **2026-12-12 — Mở rộng sau này:** khi giai đoạn đầu chạy ổn (Director quyết thời điểm), mở ra cả 4 nhóm hàng hóa phái sinh và thêm người xem là nhà đầu tư cá nhân. Thiết kế dữ liệu phải cho phép thêm mặt hàng bằng cấu hình, không phải làm lại.

- **2026-12-12 — Áp dụng ngay:** theo yêu cầu của Director, 3 lịch trong ứng dụng Claude (`tdc-goi-y-tuan`, `tdc-kich-ban-tuan`, `tdc-kich-ban-hang-ngay`) đã có thêm mục "PHẠM VI CHỦ ĐỀ": chỉ cà phê và nguyên liệu công nghiệp, phái sinh nói dưới góc quản trị rủi ro giá, ưu tiên nguồn ICO, USDA, CONAB, ICE, MXV, Hải quan. Giờ chạy, barem chấm điểm, tên 3 nhóm nội dung và cách gửi Telegram giữ nguyên. Kịch bản đã viết trước ngày này không bị viết lại; gợi ý chưa có kịch bản mà nằm ngoài phạm vi sẽ được thay khi lịch chạy.

- **2026-12-13 — Cơ cấu:** Director chốt giữ **8 bộ phận chức năng, 5 Agent** như mục "Quyết định". Mỗi Agent được xây trong một cuộc trò chuyện riêng.

Các điểm mở khác đã được chốt trong ADR riêng của từng Agent:
- **Mặt hàng:** ADR-0010 thu hẹp thêm, **tạm thời chỉ làm cà phê**. Các mặt hàng nguyên liệu công nghiệp và 3 nhóm còn lại đã có trong cấu hình nhưng đang tắt, chỉ bật khi Director yêu cầu. Phạm vi "cà phê và nguyên liệu công nghiệp" ở trên là giới hạn ngoài; phạm vi đang chạy là cà phê.
- **Số ý tưởng và số video mỗi tuần:** giữ 7 gợi ý lúc 20:00 thứ Bảy và 7 video mỗi tuần (ADR-0008, ADR-0011).
- **Phần mềm dựng:** hệ thống tự dựng, Director quay điện thoại nhiều đoạn (ADR-0012).
- **Danh sách câu cấm và câu lưu ý cuối video:** Director chốt 2026-12-13 (ADR-0013, sổ tay biên tập bản 2).

## Chưa quyết định
- Video mẫu: Director gửi 15–30 video vào `VIDEO/Video mẫu/`.
- Phong cách thương hiệu (logo, màu, nhạc nền): tạm tắt cho tới khi có video mẫu (ADR-0012).

## Hệ quả
- Cơ cấu này là căn cứ cho ADR-0010 đến ADR-0014 và cho bảng tiến độ `TIEN-DO-AGENT.md`.
- Tách thêm Agent (ví dụ tách bộ phận 2 khỏi Agent Học hỏi, hoặc tách ý tưởng khỏi biên tập) cần một ADR mới.
