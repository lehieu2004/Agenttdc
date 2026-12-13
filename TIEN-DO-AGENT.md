# BẢNG THEO DÕI TIẾN ĐỘ XÂY DỰNG AGENT — TDC AI Enterprise

**Cập nhật lần cuối:** 2026-12-13 (Chủ nhật)
**Người cập nhật:** Claude (mỗi khi xong một việc sẽ đánh dấu ở đây và ghi vào "Nhật ký" cuối trang)

> **Cách đọc:**
> - [x] = đã xong · [ ] = chưa xong
> - ⏳ = đang chờ Director quyết hoặc gửi tài liệu · 🔒 = chưa làm được vì bị chặn bởi việc khác
> - Phần trăm = số đầu việc đã xong ÷ tổng số đầu việc (cả thiết kế, xây dựng và chạy thật). Không phải cam kết thời gian.
>
> **Trang xem đẹp:** https://claude.ai/artifact/FXyijKZ5Kq1BYRW329M7wi — số liệu lấy từ `docs/tien-do/*.json`, luôn cập nhật cùng tệp này.

---

## 1. TỔNG QUAN

| # | Hạng mục | Tiến độ | Tình trạng | Việc tiếp theo |
|---|---|---|---|---|
| 0 | Nền tảng chung (duyệt, đăng nhập, Bảng điều khiển, Telegram) | **64%** (7/11) | Đang chạy | Thông báo Email/Zalo; bảo mật trước khi đưa lên mạng |
| A | Agent Dữ liệu thị trường | **75%** (12/16) | Đang chạy thật | Chạy thật 2 tuần để nghiệm thu; chờ ICO trả lời |
| B | Agent Biên tập nội dung | **53%** (9/17) | Mã xong, chuẩn bị chạy thật | **Thứ Hai 14/12: chuyển 4 lịch sang sổ tay** |
| C | Agent Dựng video | **93%** (14/15) | Mã xong, chờ cảnh quay thật | **Director quay, chép vào `Video gốc/1`, khởi động lại máy chủ** |
| D | Agent Kiểm duyệt | **82%** (9/11) | Mã xong, chờ video thật | **Khởi động lại máy chủ**; kiểm video thật đầu tiên khi Agent C dựng được |
| E | Agent Học hỏi | **14%** (1/7) | Dự thảo thiết kế, chờ Director duyệt | **Director duyệt ADR-0014 và chốt 5 điểm** |
| — | Báo cáo tài chính 07:00 hằng ngày | **0%** (0/3) | Chưa bắt đầu | Làm sau khi Agent A ổn định |

```
Nền tảng   █████████████░░░░░░░  64%
Agent A    ███████████████░░░░░  75%
Agent B    ███████████░░░░░░░░░  53%
Agent C    ███████████████████░  93%
Agent D    ████████████████░░░░  82%
Agent E    ███░░░░░░░░░░░░░░░░░  14%
BC 07:00   ░░░░░░░░░░░░░░░░░░░░   0%
TỔNG       █████████████░░░░░░░  65%  (52/80 đầu việc)
```

---

## 2. VIỆC CẦN DIRECTOR QUYẾT (đang chặn tiến độ)

Đây là những việc **chỉ anh/chị làm được**. Chưa xong thì các Agent liên quan đứng chờ.

- [ ] ⏳ **Đưa cảnh quay thật vào `VIDEO/Video gốc/1`** (đánh số 01, 02...) **và khởi động lại máy chủ** → cần để nghiệm thu Agent C
- [x] Duyệt ADR-0012 (Agent Dựng video) — 13/12
- [x] Duyệt bộ tiêu chuẩn dựng bản 1 — 13/12, thêm yêu cầu làm sạch giọng
- [x] Đồng ý tải công cụ nhận dạng giọng nói và phông chữ Be Vietnam Pro — 13/12
- [x] Khi bấm "Cần sửa" video: dùng chỉnh tay (bản 1); để Claude tự đọc ghi chú (bản 2) chọn sau
- [ ] ⏳ Gửi 15–30 video mẫu vào `VIDEO/Video mẫu/` → cần để chỉnh phong cách, logo, nhạc
- [x] Chốt danh sách câu cấm và câu lưu ý cuối video — 13/12 (35 câu cấm, 16 câu cần người xem, câu lưu ý chữ 4 giây cuối)
- [x] Duyệt ADR-0013 (Agent Kiểm duyệt) — 13/12
- [ ] ⏳ **Duyệt toàn bộ thiết kế Agent Học hỏi (ADR-0014)** — đã chốt 13/12: xác nhận quy tắc cả trên Telegram; YouTube tự lấy số liệu, TikTok tải tay; làm ngay phần học kênh khác; báo cáo 21:00 Chủ nhật
- [ ] ⏳ Chốt cơ cấu phòng Marketing (ADR-0009): giữ 8 bộ phận, 5 Agent?
- [ ] ⏳ Đăng ký khóa USDA (nếu vẫn muốn dùng nguồn này)
- [ ] ⏳ Lưu lại văn bản/email MXV đồng ý cho dùng số liệu làm căn cứ

---

## 3. CHI TIẾT TỪNG HẠNG MỤC

### 0. Nền tảng chung — 64%

- [x] Tài liệu nền tảng: hiến chương, sơ đồ tổ chức, kiến trúc, dữ liệu, quy chế duyệt
- [x] Cơ sở dữ liệu và kho lưu tệp chạy bằng Docker
- [x] Approval Engine: 7 trạng thái, niêm phong tệp, chặn Agent tự duyệt
- [x] Đăng nhập thật, phân quyền, ghi nhật ký khi bị từ chối
- [x] Bảng điều khiển tiếng Việt (kế hoạch, duyệt, xem nhật ký Agent)
- [x] Telegram: thông báo, duyệt kịch bản, kịch bản cả tuần
- [x] Kế hoạch nội dung tự động hằng ngày
- [ ] Thông báo qua Email — **0%**
- [ ] Thông báo qua Zalo — **0%**
- [ ] Bảo mật trước khi đưa lên mạng: nhật ký không sửa được ở cơ sở dữ liệu, HTTPS, đăng nhập 2 lớp — **0%**
- [ ] Lịch chạy tự động bằng n8n (hiện dùng lịch của Windows, chỉ chạy khi máy bật) — **0%**

### A. Agent Dữ liệu thị trường — 75%

**Thiết kế**
- [x] Tài liệu yêu cầu và ADR-0010 — Director đã chốt
- [x] Chốt mặt hàng: tạm thời chỉ cà phê
- [x] Chốt dùng giá MXV, ghi nguồn "MXV"

**Xây dựng**
- [x] Bảng dữ liệu chỉ thêm, chống trùng, quy tắc xác minh
- [x] Cấu hình 31 mặt hàng (chỉ bật cà phê)
- [x] Bộ đọc giá MXV — chạy được trên trang thật
- [x] Bộ đọc ICO — viết xong, **nguồn còn khóa chờ ICO trả lời**
- [x] Bộ đọc Hải quan — viết xong, **nguồn còn khóa chờ Director mở**
- [ ] Bộ đọc USDA — 🔒 trang chặn chương trình đọc tự động, không vượt chặn
- [ ] Bộ đọc giá cao su RSS3 — chưa tìm được trang có giá
- [x] Lệnh cho Agent B đọc kho số liệu
- [x] Bản tin thị trường tuần, nộp duyệt, gửi Telegram
- [x] Lịch chạy: 07:30 và 17:30 thứ Hai–Sáu; bản tin 17:00 thứ Sáu
- [x] 33 bài kiểm tra tự động đạt
- [ ] Trang riêng trên Bảng điều khiển để xem kho số liệu — **0%**

**Nghiệm thu chạy thật**
- [ ] Chạy thật 2 tuần liên tiếp, Director xem kết quả — **chưa bắt đầu đếm**

👉 **Việc tiếp theo:** theo dõi 2 tuần chạy thật; mở nguồn Hải quan khi Director sẵn sàng; làm trang xem số liệu.

### B. Agent Biên tập nội dung — 53%

**Thiết kế**
- [x] Tài liệu yêu cầu và ADR-0011 — Director duyệt cả 6 phần
- [x] Sổ tay biên tập bản 1

**Xây dựng**
- [x] Lưu bản trước và bản sau mỗi lần duyệt / cần sửa (không sửa, không xóa được)
- [x] Ghi lần Director sửa trên Google Sheet
- [x] Tin gợi ý tuần đủ 7 phần
- [x] Lệnh tự kiểm tra kịch bản (thiếu/thừa chữ, số không có nguồn, câu cấm)
- [x] Agent `content_editor` hiện trên Bảng điều khiển, không có quyền duyệt
- [x] 24 bài kiểm tra mới; toàn bộ 113 bài đạt
- [ ] **Khởi động lại máy chủ** để nút Duyệt/Cần sửa trên Telegram lưu bản trước–sau
- [ ] **Thứ Hai 14/12: chuyển 4 lịch sang đọc sổ tay** (nội dung mới đã soạn, bản cũ đã lưu)
- [ ] Cập nhật ADR-0008 sau khi chuyển lịch
- [x] Danh sách câu cấm chính thức — 13/12, sổ tay bản 2 (mục 12–14)

**Nghiệm thu chạy thật (14–27/12)**
- [ ] 100% lần "Cần sửa" có cặp bản trước–sau
- [ ] Mọi lần chạy đều đọc sổ tay
- [ ] 7/7 ý tưởng đủ 7 phần; ít nhất 5/7 có số liệu căn cứ
- [ ] Bảng điều khiển hiện đủ các lần chạy
- [ ] Có số đo mốc: tỷ lệ duyệt ngay lần đầu, số lần sửa trung bình

👉 **Việc tiếp theo:** khởi động lại máy chủ, rồi thứ Hai chuyển 4 lịch. Lần chạy thật đầu tiên với sổ tay: 20:00 thứ Bảy 19/12.

### C. Agent Dựng video — 93%

**Thiết kế**
- [x] Tài liệu yêu cầu (PRD)
- [x] ADR-0012
- [x] Bộ tiêu chuẩn dựng TDC bản 1 (có làm sạch giọng)
- [x] Director duyệt 3 tài liệu trên — 13/12
- [x] Lưu tài liệu và mã vào kho mã — 13/12

**Xây dựng**
- [x] Cài công cụ nhận dạng giọng nói (PhoWhisper, chạy trên máy) và phông chữ
- [x] Chỉ dựng khi kịch bản đã được duyệt và còn khớp
- [x] Ghép nhiều đoạn, cắt đầu/cuối/khoảng lặng, giữ lần nói lại cuối
- [x] Phụ đề đúng lời kịch bản, khớp giọng nói
- [x] Chữ lớn, hình chèn, phóng nhẹ, làm sạch giọng, chỉnh độ to
- [x] Bảng `video_edit_runs` lưu phiếu đo mỗi lần dựng
- [x] Chờ duyệt; chỉ chép vào `Hoàn thành/` sau khi Director duyệt
- [x] Chỉnh nhanh khi "Cần sửa" (ô "Dựng video" ở mục Sản xuất)
- [x] Bài kiểm tra tự động: 21 bài mới, toàn bộ 134 bài đạt

**Nghiệm thu chạy thật**
- [ ] Dựng thử từ cảnh quay thật trong `Video gốc/1` — ⏳ chờ cảnh quay và khởi động lại máy chủ

👉 **Việc tiếp theo:** Director quay, chép vào `Video gốc/1`, khởi động lại máy chủ; Claude chạy nghiệm thu.

### D. Agent Kiểm duyệt — 82%

**Thiết kế**
- [x] Phần kiểm tra kỹ thuật cũ (độ phân giải, thời lượng)
- [x] Tài liệu yêu cầu và ADR-0013
- [x] Director chốt câu cấm, câu lưu ý cuối video, mức chặn — 13/12

**Xây dựng**
- [x] Kiểm câu cấm trong lời nói, phụ đề và chữ trên hình
- [x] Đối chiếu số liệu với kho đã xác minh (đúng giá trị, đúng ngày, không dùng số nội bộ)
- [x] Kiểm khớp kịch bản đã duyệt và cảnh quay gốc không bị đổi
- [x] Phiếu kiểm tra kèm từng video, hiện cạnh nút Duyệt (Đạt / Chưa đạt / Cần người xem)
- [x] Agent Dựng video gọi Agent Kiểm duyệt; chỉ Agent D hoặc Director nộp video
- [x] Bài kiểm tra tự động: 48 bài mới, toàn bộ 182 bài đạt

> Bảng phiếu và tài khoản Agent D đã tạo trên dữ liệu thật; cần **khởi động lại máy chủ** để chạy mã mới.

**Nghiệm thu chạy thật**
- [ ] Kiểm video thật đầu tiên trong 5 phút, Director đồng ý phiếu — ⏳ chờ cảnh quay thật
- [ ] Chạy thật 2 tuần không lọt câu cấm hoặc số sai

👉 **Việc tiếp theo:** khởi động lại máy chủ; khi Agent C dựng video thật đầu tiên, Agent D tự kiểm và Claude đo nghiệm thu.

### E. Agent Học hỏi — 14%

- [x] Đã có dữ liệu đầu vào: bản trước–sau mỗi lần sửa kịch bản (từ Agent B)
- [ ] ⏳ Tài liệu yêu cầu và ADR-0014 — dự thảo xong 13/12, chờ Director duyệt
- [ ] Kho quy tắc diễn đạt và quy tắc dựng (chỉ Director xác nhận)
- [ ] Gom các lần sửa giống nhau, đề xuất tối đa 5 quy tắc mỗi tuần
- [ ] Trang xem cặp trước–sau trên Bảng điều khiển
- [ ] Báo cáo hiệu quả tuần (lượt xem, tỷ lệ xem hết...)
- [ ] Chạy thật: có ít nhất 10 quy tắc được Director xác nhận

> Kiểm tra dữ liệu thật 13/12: mới có 1 lần "Cần sửa" và lần đó xảy ra trước khi có bảng lưu phiên bản, nên **chưa có cặp trước–sau nào dùng được**; 0 video, 0 phiếu kiểm tra.

👉 **Việc tiếp theo:** Director duyệt ADR-0014; rồi viết mã. Quy tắc đầu tiên dự kiến khoảng 10/01/2027; 10 quy tắc đã xác nhận khoảng cuối tháng 1 – đầu tháng 2/2027.

### Báo cáo tài chính 07:00 hằng ngày — 0%

- [ ] Thiết kế
- [ ] Xây dựng
- [ ] Chạy thật

👉 **Việc tiếp theo:** làm sau khi Agent A chạy ổn 2 tuần.

---

## 4. NHẬT KÝ (mới nhất ở trên)

| Ngày | Việc đã xong | Hạng mục |
|---|---|---|
| 2026-12-13 | Viết dự thảo tài liệu yêu cầu và ADR-0014 cho Agent Học hỏi; kiểm tra dữ liệu thật | E |
| 2026-12-13 | Agent Kiểm duyệt: kiểm kỹ thuật, khớp kịch bản, số liệu, câu cấm, cảnh gốc; phiếu cạnh nút Duyệt; chỉ Agent D hoặc Director nộp video (182 bài kiểm tra đạt) | D |
| 2026-12-13 | Director duyệt ADR-0013, chốt 35 câu cấm, 16 câu cần người xem, câu lưu ý cuối video | D |
| 2026-12-13 | Agent Dựng video: cắt ghép, làm sạch giọng, phụ đề theo kịch bản đã duyệt, chữ lớn, chép vào Hoàn thành sau duyệt (134 bài kiểm tra đạt) | C |
| 2026-12-13 | Director duyệt ADR-0012 và bộ tiêu chuẩn dựng bản 1; thêm làm sạch giọng | C |
| 2026-12-13 | Lập bảng theo dõi này và trang tiến độ | Chung |
| 2026-12-13 | Viết dự thảo PRD, ADR-0012, bộ tiêu chuẩn dựng bản 1 | C |
| 2026-12-12 | Lưu bản trước–sau, sổ tay biên tập, lệnh tự kiểm tra kịch bản (113 bài kiểm tra đạt) | B |
| 2026-12-12 | Bộ đọc ICO, Hải quan; lịch chạy tự động; nối kho số liệu cho lịch viết kịch bản | A |
| 2026-12-12 | Agent Dữ liệu thị trường phần lõi, bộ đọc MXV | A |
| 2026-12-11 | Telegram, duyệt kịch bản, kịch bản tuần, Bảng điều khiển tiếng Việt | 0 |
