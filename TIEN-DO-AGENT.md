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
| 0 | Nền tảng chung (duyệt, đăng nhập, Bảng điều khiển, Telegram) | **69%** (9/13) | Đang chạy; Bảng điều khiển đã ra mạng tại admin.tdcagen.id.vn | Đăng nhập 2 lớp; giao việc bằng lời; Email/Zalo |
| A | Agent Dữ liệu thị trường | **75%** (12/16) | Đang chạy thật | Chạy thật 2 tuần để nghiệm thu; chờ ICO trả lời |
| B | Agent Biên tập nội dung | **53%** (9/17) | Mã xong, chuẩn bị chạy thật | **Thứ Hai 14/12: chuyển 4 lịch sang sổ tay** |
| C | Agent Dựng video | **93%** (14/15) | Mã xong, chờ cảnh quay thật | **Director quay, chép vào `Video gốc/1`, khởi động lại máy chủ** |
| D | Agent Kiểm duyệt | **82%** (9/11) | Mã xong, chờ video thật | **Khởi động lại máy chủ**; kiểm video thật đầu tiên khi Agent C dựng được |
| E | Agent Học hỏi | **63%** (10/16) | Mã xong, chờ dữ liệu thật | **Khởi động lại máy chủ**; báo cáo đầu tiên 21:00 CN 20/12 |
| — | Báo cáo tài chính 07:00 hằng ngày | **0%** (0/3) | Chưa bắt đầu | Làm sau khi Agent A ổn định |

```
Nền tảng   ██████████████░░░░░░  69%
Agent A    ███████████████░░░░░  75%
Agent B    ███████████░░░░░░░░░  53%
Agent C    ███████████████████░  93%
Agent D    ████████████████░░░░  82%
Agent E    █████████████░░░░░░░  63%
BC 07:00   ░░░░░░░░░░░░░░░░░░░░   0%
TỔNG       ██████████████░░░░░░  69%  (61/89 đầu việc)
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
- [x] Duyệt thiết kế Agent Học hỏi (ADR-0014) — 13/12: xác nhận quy tắc cả trên Telegram; YouTube tự lấy số liệu, TikTok tải tay; làm ngay phần học kênh khác; báo cáo 21:00 Chủ nhật
- [ ] ⏳ Kết nối YouTube cho Agent Học hỏi (khi bắt đầu đăng YouTube): tạo ứng dụng trên Google Cloud rồi chạy lệnh kết nối một lần
- [x] Chốt cơ cấu phòng Marketing (ADR-0009): giữ 8 bộ phận, 5 Agent — 13/12
- [ ] ⏳ Đăng ký khóa USDA (nếu vẫn muốn dùng nguồn này)
- [ ] ⏳ Lưu lại văn bản/email MXV đồng ý cho dùng số liệu làm căn cứ

---

## 3. CHI TIẾT TỪNG HẠNG MỤC

### 0. Nền tảng chung — 69%

- [x] Tài liệu nền tảng: hiến chương, sơ đồ tổ chức, kiến trúc, dữ liệu, quy chế duyệt
- [x] Cơ sở dữ liệu và kho lưu tệp chạy bằng Docker
- [x] Approval Engine: 7 trạng thái, niêm phong tệp, chặn Agent tự duyệt
- [x] Đăng nhập thật, phân quyền, ghi nhật ký khi bị từ chối
- [x] Bảng điều khiển tiếng Việt (kế hoạch, duyệt, xem nhật ký Agent)
- [x] Telegram: thông báo, duyệt kịch bản, kịch bản cả tuần
- [x] Kế hoạch nội dung tự động hằng ngày
- [x] Đưa Bảng điều khiển ra mạng: https://admin.tdcagen.id.vn qua Cloudflare Tunnel, có HTTPS; Văn phòng ảo tại `/van-phong` (ADR-0015; chạy trên máy Director, chỉ khi máy bật)
- [x] Màn hình điều khiển Agent (trang "Agent"): lịch, chạy ngay, tạm dừng, bật lại Agent A và E; nhật ký từng Agent; B, C, D chỉ xem hoặc dẫn sang trang giao việc (ADR-0016)
- [ ] Thông báo qua Email — **0%**
- [ ] Thông báo qua Zalo — **0%**
- [ ] Bảo mật trước khi đưa lên mạng: nhật ký không sửa được ở cơ sở dữ liệu, đăng nhập 2 lớp (HTTPS đã có qua Cloudflare) — **0%**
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

### E. Agent Học hỏi — 63%

**Thiết kế**
- [x] Dữ liệu đầu vào: bản trước–sau mỗi lần sửa kịch bản (từ Agent B)
- [x] Tài liệu yêu cầu và ADR-0014 — Director duyệt 13/12

**Xây dựng**
- [x] Kho quy tắc diễn đạt và quy tắc dựng — chỉ Director xác nhận, chặn ngay trong mã
- [x] Gom lần sửa giống nhau, đề xuất tối đa 5 quy tắc mỗi tuần (căn cứ ≥ 2 lần sửa ở ≥ 2 bài)
- [x] Quy tắc đã xác nhận tự ghi vào sổ tay biên tập mục 15 và tiêu chuẩn dựng mục 13
- [x] Nút Xác nhận / Từ chối trên Telegram
- [x] Trang **Học hỏi** trên Bảng điều khiển: báo cáo, quy tắc, cặp trước–sau, số liệu xem, kênh khác
- [x] Báo cáo tuần 21:00 Chủ nhật (lịch Windows đã đặt, lần đầu 20/12); số liệu TikTok (tệp) và YouTube
- [x] Ghi chép cách làm của kênh khác (từ video mẫu và đường dẫn Director gửi)
- [x] 36 bài kiểm tra tự động; toàn bộ bài kiểm tra của dự án đạt
- [ ] **Khởi động lại máy chủ** để trang Học hỏi và nút Telegram dùng mã mới
- [ ] ⏳ Kết nối YouTube (Director làm một lần, khi bắt đầu đăng YouTube)

**Nghiệm thu chạy thật (cần dữ liệu nhiều tuần)**
- [ ] Báo cáo chạy đúng giờ 4 Chủ nhật liên tiếp (từ 20/12)
- [ ] Quy tắc đề xuất đầu tiên; Director xác nhận ít nhất một nửa — dự kiến khoảng 10/01/2027
- [ ] Có ít nhất 10 quy tắc được Director xác nhận — dự kiến cuối tháng 1 – đầu tháng 2/2027
- [ ] Tỷ lệ duyệt ngay lần đầu và mức sửa tốt hơn mốc tuần 14–20/12 — khoảng tháng 2/2027

> Dữ liệu thật 13/12: chưa có cặp trước–sau nào dùng được (lần "Cần sửa" duy nhất xảy ra trước khi có bảng lưu phiên bản). Báo cáo các tuần đầu sẽ ghi "chưa đủ dữ liệu" — đó là bình thường.

👉 **Việc tiếp theo:** khởi động lại máy chủ; 21:00 Chủ nhật 20/12 có báo cáo đầu tiên. Bắt đầu đăng video thì chép tệp số liệu TikTok (dạng CSV) vào `VIDEO/So lieu/TikTok`; muốn AI học cách làm của kênh khác thì thả video mẫu vào `VIDEO/Video mẫu` (mỗi kênh một thư mục con).

### Báo cáo tài chính 07:00 hằng ngày — 0%

- [ ] Thiết kế
- [ ] Xây dựng
- [ ] Chạy thật

👉 **Việc tiếp theo:** làm sau khi Agent A chạy ổn 2 tuần.

---

## 4. NHẬT KÝ (mới nhất ở trên)

| Ngày | Việc đã xong | Hạng mục |
|---|---|---|
| 2026-12-13 | Director chốt ADR-0009: Phòng Marketing giữ 8 bộ phận chức năng, 5 Agent; tài liệu thiết kế Phòng Marketing lên bản 1.0 | 0 |
| 2026-12-13 | Màn hình điều khiển Agent: xem lịch, chạy ngay, tạm dừng, bật lại Agent A và E; nhật ký từng Agent; chỉ Director và quản trị kỹ thuật (ADR-0016, 13 bài kiểm tra) | 0 |
| 2026-12-13 | Bảng điều khiển ra mạng tại https://admin.tdcagen.id.vn (Cloudflare Tunnel, HTTPS); Văn phòng ảo 3D tại `/van-phong`; nâng Next.js bản vá bảo mật (ADR-0015) | 0 |
| 2026-12-13 | Agent Học hỏi: kho quy tắc chỉ Director xác nhận, đề xuất tối đa 5 quy tắc mỗi tuần, nút Telegram, trang Học hỏi, số liệu TikTok/YouTube, ghi chép kênh khác, lịch 21:00 Chủ nhật | E |
| 2026-12-13 | Director duyệt thiết kế Agent Học hỏi (ADR-0014) | E |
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
