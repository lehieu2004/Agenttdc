# Thư hỏi điều khoản dữ liệu (bản nháp, chưa gửi)

**Ngày soạn:** 2026-12-12 · **Theo:** [ADR-0010](../../decisions/0010-market-data-agent.md), điểm chốt số 6
**Người gửi:** Director hoặc người được giao. Agent không gửi thư thay. Điền các chỗ `[...]` trước khi gửi.

Sau khi có trả lời, Director đổi trạng thái nguồn bằng lệnh:

```powershell
cd backend; .\.venv\Scripts\python.exe -m app.cli market-source-terms MXV DUOC_DUNG_NOI_BO --note "Theo thư MXV ngày ..." --by admin
```

---

## 1. Gửi MXV (Sở Giao dịch Hàng hóa Việt Nam)

**Tiêu đề:** Hỏi về quyền sử dụng giá thanh toán công bố trên mxv.com.vn

Kính gửi Sở Giao dịch Hàng hóa Việt Nam,

[Tên doanh nghiệp] đang xây dựng các nội dung kiến thức ngắn (video TikTok, YouTube) cho lãnh đạo doanh nghiệp về quản trị rủi ro giá nguyên liệu, trước mắt là cà phê và cao su. Nội dung không đưa ra lời khuyên giao dịch.

Chúng tôi muốn hỏi:
1. Doanh nghiệp có được dùng giá thanh toán cuối phiên công bố công khai trên mxv.com.vn để **phân tích nội bộ** không?
2. Có được **nêu con số giá thanh toán** (ví dụ "giá Robusta kỳ hạn tháng 1/2027 phiên 01/12 là 2.927 USD/tấn, theo MXV") trong video đăng công khai, kèm ghi nguồn MXV không? Nếu cần, điều kiện hay giấy phép là gì?
3. Việc tải tệp CSV trên trang Dữ liệu giao dịch có kèm điều khoản sử dụng không?
4. Chúng tôi đọc trang bằng chương trình tự động mỗi ngày làm việc một lần, chỉ trang công khai, không gọi phần `/api/` (theo robots.txt). Việc này có được phép không?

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
