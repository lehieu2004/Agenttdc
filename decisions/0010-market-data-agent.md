# ADR-0010: Agent Dữ liệu thị trường (Agent A)

- **Trạng thái:** **Đã chốt** (Director đồng ý toàn bộ đề xuất ngày 2026-12-12). Đã triển khai phần lõi, xem mục "Đã triển khai".
- **Ngày:** 2026-12-12
- **Chi tiết:** [docs/03-product-requirements/prd-market-data-agent.md](../docs/03-product-requirements/prd-market-data-agent.md)
- **Liên quan:** ADR-0009 (cơ cấu Phòng Marketing), ADR-0008 (kịch bản tuần), [data-architecture.md](../docs/05-data-architecture/data-architecture.md)

## Bối cảnh
ADR-0009 xếp Agent A (Dữ liệu thị trường) ở bước 3 của thứ tự triển khai và là Agent đầu tiên của Financial Intelligence Center. Hiện các lịch viết kịch bản tự tìm số liệu trên web mỗi lần chạy, không lưu nguồn, ngày hay trạng thái xác minh. Nguyên tắc 4 của tài liệu Phòng Marketing đòi số liệu trong kịch bản chỉ lấy từ tầng *đã xác minh*, nhưng tầng này chưa tồn tại.

Kiểm tra trên web ngày 2026-12-12 cho thấy: giá sàn ICE không có gói miễn phí và đăng công khai cần giấy phép; Bloomberg cấm thu thập tự động; MXV, ICO chưa có điều khoản tái sử dụng rõ ràng; CONAB theo giấy phép CC BY-ND 3.0. Chi tiết ở mục 3 của PRD.

## Quyết định đề xuất
1. **Mặt hàng là cấu hình:** bảng `commodities` nạp từ tệp cấu hình; mở rộng sang 4 nhóm phái sinh bằng cách thêm dòng.
2. **Kho số liệu riêng** gồm `commodities`, `market_sources`, `market_raw_items` (chỉ thêm), `market_facts`, `market_fact_events` (chỉ thêm), `market_insights`, `market_bulletins`. Dữ kiện và nhận định nằm ở hai bảng khác nhau.
3. **RAW → VERIFIED chỉ qua bộ quy tắc trong mã nguồn** (đúng nguồn, con số có nguyên văn trong tài liệu gốc, hợp lý, đủ nguồn đối chiếu với tin thứ cấp). Lệch nguồn thành `CONFLICT`. Không sửa dữ kiện đã lưu, chỉ thay bằng bản mới (`SUPERSEDED`).
4. **Nguồn có trạng thái điều khoản**; chỉ Director đổi được. Không lấy tự động từ ICE, Reuters, Bloomberg.
5. **4 nguồn làm trước (đề xuất):** ICO, USDA FAS, Hải quan Việt Nam, MXV, mỗi nguồn chỉ bật sau khi hoàn tất điều kiện ở mục 3.2 của PRD.
6. **Chạy kết hợp, nghiêng về backend:** thu thập, xác minh, lưu trữ trong backend Python, lập lịch bằng Windows Task Scheduler cho tới khi có n8n; Claude API chỉ dùng để đọc tài liệu khó và soạn bản tin.
7. **Vai trò RBAC mới `market_data_agent`**, `can_approve = false`, không đọc `.env`, chỉ gọi tên miền trong danh sách.
8. **Bản tin thị trường tuần** thứ Sáu, nội bộ, gửi Telegram + Dashboard, nộp Approval Engine với phạm vi `internal_market_bulletin`.

## Đã chốt (2026-12-12)
Director đồng ý toàn bộ đề xuất ở mục 9 của PRD:
1. ~~Mặt hàng đi cùng cà phê: cao su RSS3 và TSR20, cộng tối đa 1 mặt hàng sàn ICE.~~ **Sửa lại cùng ngày 2026-12-12: tạm thời chỉ làm cà phê** (Arabica, Robusta và số liệu cà phê tổng hợp). Cao su, đường, ca cao… đã có sẵn trong cấu hình nhưng tắt; Director sẽ thông báo khi cần bật.
   - **2026-12-12, Director yêu cầu thêm:** 20 mặt hàng của 3 nhóm còn lại được lưu vào cấu hình, **tất cả đang tắt**, chỉ bật khi Director nói: nông sản (ngô, đậu tương, lúa mì, khô đậu tương, dầu đậu tương), kim loại (bạc, bạch kim, đồng, nhôm, quặng sắt, chì, thiếc, kẽm, niken), năng lượng (dầu WTI, dầu Brent, khí tự nhiên, xăng RBOB, gasoil, dầu sưởi). Mã MXV lấy từ trang MXV; MXV chưa có nhóm năng lượng trên trang nên 6 mặt hàng năng lượng chưa có mã MXV.
2. Nguồn làm trước: ICO, USDA FAS, Hải quan Việt Nam, MXV; mỗi nguồn chỉ bật khi đã rõ điều khoản.
3. Chạy kết hợp, nghiêng về backend.
4. Giá trong video: hỏi MXV bằng văn bản; trong lúc chờ chỉ dùng giá chỉ báo ICO, không đọc giá sàn trong video.
   - **2026-12-12, Director báo: MXV đồng ý cho dùng toàn bộ số liệu.** Giá MXV được dùng cả nội bộ lẫn trong video, có ghi nguồn "MXV". Trạng thái nguồn MXV chuyển sang `DUOC_DANG_CONG_KHAI` khi Director chạy lệnh `market-source-terms` (cần mật khẩu Director).
5. Bản tin tuần: 17:00 thứ Sáu, qua Approval Engine với phạm vi `internal_market_bulletin`.
6. Director hoặc người được giao liên hệ MXV, ICO; Agent A soạn sẵn thư.
7. Director tự đăng ký khóa API USDA và tự điền vào `.env`.

## Đã triển khai (2026-12-12)
- Bảng `market_commodities`, `market_sources`, `market_raw_items`, `market_facts`, `market_fact_events`, `market_insights`, `market_bulletins` (`backend/app/market/models.py`). Tài liệu gốc và lịch sử trạng thái bị chặn sửa, xóa ngay trong mã; dữ kiện chỉ đổi được trạng thái.
- Cấu hình mặt hàng và nguồn: `backend/app/market/config/*.json` (JSON thay cho YAML để không thêm thư viện).
- Quy tắc xác minh, chống trùng, thay bản cũ, xung đột: `backend/app/market/verification.py`.
- Lấy tài liệu chỉ từ tên miền được phép, tôn trọng robots.txt: `backend/app/market/fetcher.py`.
- Bộ đọc tự động đầu tiên: bảng giá thanh toán MXV (`readers/mxv.py`), đã chạy thử trên trang thật.
- Vai trò `MARKET_DATA_AGENT`, tài khoản `market_data_agent`, phòng `FIN_INTEL` trong `seed.py`.
- Bản tin tuần và đồng bộ kết quả duyệt: `backend/app/market/bulletin.py`.
- Lệnh: `market-collect`, `market-facts`, `market-attention`, `market-import`, `market-bulletin`, `market-sources`, `market-source-terms` (hỏi mật khẩu Director).
- 29 bài kiểm tra trong `backend/tests/test_market.py`.

## Chưa làm
- Tất cả nguồn vẫn ở trạng thái `CHUA_KIEM_TRA` nên chưa lấy gì: chờ Director đổi trạng thái sau khi có trả lời của MXV, ICO…
- Bộ đọc tự động cho ICO, USDA, Hải quan: hiện nhập qua lệnh `market-import` (người hoặc AI đề xuất con số, máy kiểm tra nguyên văn). Đọc PDF cần cài thêm thư viện `pypdf`; chưa cài thì dữ kiện từ PDF giữ RAW.
- Đặt lịch chạy trong Windows Task Scheduler; giao diện Dashboard cho kho số liệu và đổi điều khoản nguồn.
- Cập nhật các lịch của Agent B để đọc kho thay vì tự tìm số liệu (thuộc phiên Agent B).

## Hệ quả
- Không viết code cho tới khi Director chốt ADR này (và các điểm liên quan của ADR-0009).
- Khi chốt: thêm bảng mới, vai trò mới, lệnh `market-collect` và `market-facts`; cập nhật các lịch của Agent B để đọc kho thay vì tự tìm số liệu (thay đổi đó thuộc phiên của Agent B).
- Khi nguồn giá cho video được chốt, cập nhật mục 8 của tài liệu Phòng Marketing.
