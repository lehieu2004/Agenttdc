# Thư hỏi điều khoản dữ liệu (bản nháp, chưa gửi)

**Ngày soạn:** 2026-12-12 · **Theo:** [ADR-0010](../../decisions/0010-market-data-agent.md), điểm chốt số 6
**Người gửi:** Director hoặc người được giao. Agent không gửi thư thay. Điền các chỗ `[...]` trước khi gửi.

## Mở nguồn sau khi có trả lời

Cần làm trước một lần: tạo bảng (`python -m app.db.seed`) và đặt mật khẩu Director (`python -m app.cli set-password admin`).

Sau đó Director đổi trạng thái nguồn bằng lệnh dưới đây. Lệnh hỏi mật khẩu Director; tài khoản khác, kể cả Agent, không đổi được. Mỗi lần đổi được ghi vào nhật ký kiểm toán. Đã chạy thử ngày 2026-12-12 trên cơ sở dữ liệu tạm: sai mật khẩu bị từ chối, đúng mật khẩu thì đổi được và có dòng nhật ký.

```powershell
cd backend; .\.venv\Scripts\python.exe -m app.cli market-source-terms MXV DUOC_DUNG_NOI_BO --note "Theo thư MXV ngày ..." --by admin
```

Chọn trạng thái theo nội dung trả lời:

| Trả lời | Trạng thái |
|---|---|
| Chỉ được dùng để phân tích nội bộ | `DUOC_DUNG_NOI_BO`: Agent thu thập, bản tin dùng được; Agent B nhận cảnh báo "không đưa vào video" |
| Được nêu con số trong video, có ghi nguồn | `DUOC_DANG_CONG_KHAI` |
| Không được dùng | `CAM` |
| Chưa trả lời | Giữ `CHUA_KIEM_TRA` (Agent không lấy gì) |

## Nguồn không cần gửi thư (Director tự quyết)

- **USDA FAS:** tài liệu của chính phủ Mỹ, nói chung không có bản quyền tại Mỹ. Chưa đọc được điều khoản riêng của cơ sở dữ liệu PSD. Đề xuất: mở `DUOC_DANG_CONG_KHAI`, ghi nguồn "Bộ Nông nghiệp Mỹ (USDA)".
- **Cục Hải quan:** số liệu thống kê nhà nước công bố công khai. Chưa đọc được trang điều khoản. Đề xuất: mở `DUOC_DANG_CONG_KHAI`, ghi nguồn "Cục Hải quan", nói rõ là số liệu sơ bộ khi dùng số theo kỳ nửa tháng.

Nếu Director muốn chắc chắn hơn, mở `DUOC_DUNG_NOI_BO` trước và nâng lên sau.

---

## 1. Gửi MXV (Sở Giao dịch Hàng hóa Việt Nam)

> **KHÔNG CẦN GỬI.** Director xác nhận ngày 2026-12-12: MXV đã đồng ý cho dùng toàn bộ số liệu. Việc còn lại: lưu văn bản hoặc email đồng ý của MXV làm căn cứ, rồi mở nguồn `DUOC_DANG_CONG_KHAI`. Bản nháp dưới đây giữ lại để tham khảo.

**Gửi tới:** địa chỉ ở mục Liên hệ trên mxv.com.vn (Agent chưa xác nhận địa chỉ email, cần tra trước khi gửi).

**Tiêu đề:** Hỏi về quyền sử dụng giá thanh toán công bố trên mxv.com.vn

Kính gửi Sở Giao dịch Hàng hóa Việt Nam,

[Tên doanh nghiệp] đang xây dựng các nội dung kiến thức ngắn (video TikTok, YouTube) cho lãnh đạo doanh nghiệp về quản trị rủi ro giá nguyên liệu, trước mắt là cà phê (Arabica, Robusta), sau này có thể thêm các mặt hàng khác. Nội dung không đưa ra lời khuyên giao dịch.

Chúng tôi muốn hỏi:
1. Doanh nghiệp có được dùng giá thanh toán cuối phiên công bố công khai trên mxv.com.vn để **phân tích nội bộ** không?
2. Có được **nêu con số giá thanh toán** (ví dụ "giá Robusta kỳ hạn tháng 1/2027 phiên 01/12 là 2.927 USD/tấn, theo MXV") trong video đăng công khai, kèm ghi nguồn MXV không? Nếu cần, điều kiện hay giấy phép là gì?
3. Việc tải tệp CSV trên trang Dữ liệu giao dịch có kèm điều khoản sử dụng không?
4. Chúng tôi đọc trang bằng chương trình tự động mỗi ngày làm việc một lần, chỉ trang công khai, không gọi phần `/api/` (theo robots.txt). Việc này có được phép không?
5. Giá trên trang là giá của sở giao dịch nước ngoài liên thông (ICE). Nếu quyền nêu giá công khai thuộc sở giao dịch gốc, MXV có thể hướng dẫn chúng tôi liên hệ ai không?

[Nếu TDC là thành viên hoặc khách hàng của MXV: ghi rõ ở đây.]

Trân trọng,
[Họ tên, chức vụ, liên hệ]

---

## 2. Gửi ICO (International Coffee Organization), địa chỉ stats@ico.org

**Subject:** Permission to cite ICO indicator prices in short educational videos

Dear ICO Statistics team,

[Company name] in Vietnam produces short educational videos (TikTok, YouTube) for business managers about coffee price risk management. The content gives no trading advice.

We would like to ask:
1. May we cite the daily ICO Composite Indicator Price and group indicator prices, as published free of charge on ico.org, in these videos, with the source stated as "International Coffee Organization (ICO)"?
2. May we cite figures from the monthly Coffee Market Report in the same way?
3. We plan to download the public daily I-CIP PDF once per working day with an automated script, for internal analysis. Is that acceptable?
4. Is there a required attribution wording?

Kind regards,
[Name, title, contact]
