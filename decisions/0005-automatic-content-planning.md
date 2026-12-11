# ADR-0005: AI tự lập kế hoạch tháng và viết kịch bản hằng ngày

- **Trạng thái:** Đã chốt
- **Ngày:** 2026-12-11

## Quyết định
1. Đầu mỗi tháng AI tự lập kế hoạch; 07:00 mỗi ngày (`Asia/Ho_Chi_Minh`) AI giao **1 kịch bản video ngắn**. Human Director không phải chỉ đạo từng kịch bản.
2. Kịch bản ghi vào Google Sheet để kiểm soát số lượng, đồng thời lưu `VIDEO/Kế hoạch/<YYYY-MM>.json` để Dashboard hiển thị.
3. **Nguồn AI:** tác vụ hẹn giờ của ứng dụng Claude theo lựa chọn của Human Director, chưa dùng Claude API. Đây là ngoại lệ so với nguyên tắc "Claude Code không phải máy chủ 24/7": máy và ứng dụng phải bật; lỡ giờ thì chạy bù khi mở lại.
4. Kịch bản là tài liệu nội bộ. Video thành phẩm vẫn phải qua Approval Engine.

## Quy tắc nội dung
- **Người xem:** lãnh đạo, quản lý doanh nghiệp lớn. Lời nói đời thường, ít học thuật; thuật ngữ nào dùng phải giải thích ngay bằng ví dụ.
- **Nhóm nội dung:** Tài chính & hàng hóa; Kiến thức dễ hiểu; Góc nhìn cá nhân.
- **Độ dài:** 220–270 tiếng, khoảng 75–95 giây khi nói; không được từ 60 giây trở xuống.
- **Số liệu thật** phải có nguồn và ngày. Ví dụ giả định phải nói rõ là ví dụ.
- **Không** khuyến nghị mua bán, không hứa lợi nhuận.
- **Không bịa** trải nghiệm hay thông tin về TDC. Chỗ cần chuyện thật ghi `[CHUYỆN CỦA BẠN: ...]`.
