# Organization Design — TDC AI Enterprise

**Phiên bản:** 1.0  
**Trạng thái:** Foundation Draft

## 1. Nguyên tắc tổ chức
- Mô phỏng cơ cấu doanh nghiệp thực tế phục vụ hệ sinh thái TDC.
- **Không tạo hàng chục Agent ngay từ đầu:** Chuẩn hóa vai trò, quyền hạn và quy trình trước; mở rộng theo từng giai đoạn nghiệm thu.

## 2. Ban điều hành (Executive Layer)

| Vai trò | Loại | Trách nhiệm chính | Giới hạn quyền hạn |
|---|---|---|---|
| **Human Director** | Con người | Giám đốc điều hành thực tế; phê duyệt cuối cùng mọi đầu ra chính thức & đối ngoại. | Toàn quyền quyết định và phê duyệt (`APPROVE`, `REVISION_REQUIRED`, `REJECT`). |
| **AI CMO** | AI Executive | Chiến lược Marketing, định hướng nội dung, phân bổ nguồn lực Marketing, giám sát kết quả chiến dịch. | Không có quyền tự phê duyệt hoặc tự xuất bản. |
| **AI COO** | AI Executive | Điều phối hoạt động, giao việc, theo dõi tiến độ, quản lý quy trình vận hành. | Không có quyền thay đổi `approval_status`. |
| **AI Controller** | AI Executive | Kiểm soát chất lượng, kiểm tra tuân thủ, kiểm soát rủi ro, giám sát quy trình phê duyệt. | Chỉ chuyển trạng thái kiểm tra chất lượng (`IN_REVIEW`), không thay thế Human Director. |

## 3. Chín (09) phòng ban chuyên môn
1. **Strategy & Research**
2. **Financial Intelligence** *(bộ phận nghiên cứu & tổng hợp tài chính dùng chung cho toàn hệ thống)*
3. **Content & Creative**
4. **Media Production**
5. **Social Media**
6. **Growth & Performance**
7. **CRM & Community**
8. **Data & Analytics**
9. **Brand & Quality**

> **Khối Marketing (đã chốt 2026-12-13):** AI CMO phụ trách các phòng 1, 3–9 và dùng chung phòng 2 (Financial Intelligence), tổ chức theo 8 bộ phận chức năng và 5 Agent. Xem [marketing-department-design.md](marketing-department-design.md) và [ADR-0009](../../decisions/0009-marketing-department-structure.md).

## 4. Financial Intelligence Center (Bộ phận dùng chung)
### Các Agent dự kiến (triển khai ở Giai đoạn 7)
1. **Financial News Monitoring Agent** — Theo dõi nguồn tin theo danh sách đã kiểm tra khả năng truy cập (RSS/API/điều khoản).
2. **News Verification Agent** — Đối chiếu nguồn, chống trùng lặp, phân biệt tin mới và tin cũ đăng lại.
3. **Macro Research Agent** — Phân tích vĩ mô từ ngân hàng trung ương & tổ chức quốc tế.
4. **Commodity Intelligence Agent** — Theo dõi dữ liệu hàng hóa (USDA, FAO, EIA, IEA, CFTC...).
5. **Financial Report Agent** — Tổng hợp báo cáo ngày (07:00 `Asia/Ho_Chi_Minh`): Executive Brief (5–10 sự kiện) + Full Intelligence Report.
6. **Market Impact Analyst** — Đánh giá tác động tiềm năng, tách bạch rõ **dữ kiện** và **nhận định**.

### Yêu cầu bắt buộc cho mọi bản tin/báo cáo tài chính
- Nguồn và đường dẫn gốc.
- Thời gian công bố, thời gian sự kiện, thời gian hệ thống thu thập.
- Trạng thái xác minh (`RAW` / `VERIFIED`).
- Phân biệt rõ dữ kiện (facts) và nhận định (analysis).
