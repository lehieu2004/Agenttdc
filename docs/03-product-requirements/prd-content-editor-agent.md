# PRD — Agent Biên tập nội dung (Agent B)

**Phiên bản:** 0.1
**Trạng thái:** **Đã chốt 2026-12-12** (xem ADR-0011, mục "Đã chốt"). Đang triển khai.
**Ngày:** 2026-12-12
**Quyết định đi kèm:** [ADR-0011](../../decisions/0011-content-editor-agent.md)
**Liên quan:** [marketing-department-design.md](../02-organization/marketing-department-design.md) (mục 5, 6, 7), ADR-0005, ADR-0007, ADR-0008, ADR-0009, [ADR-0010 / Agent A](prd-market-data-agent.md)

> Quy ước: ✅ đã chạy · 🟡 có một phần · ❌ chưa có · ❓ chờ Director chốt.
> Mọi mục không có ✅ là **thiết kế dự kiến**.

---

## 1. Agent B là gì

Agent B phụ trách **bộ phận 3 (Chiến lược và ý tưởng)** và **bộ phận 4 (Biên tập kịch bản)** của Phòng Marketing. Hai việc dùng chung **một sổ tay** (người xem, giọng văn, phạm vi, barem), để ý tưởng và kịch bản không "hiểu" Director theo hai cách.

Agent B **không phải chương trình chạy 24/7**. Nó là 4 lịch trong ứng dụng Claude (theo ADR-0005, điểm 3) cộng với phần mã trong backend giữ dữ liệu và kiểm soát quyền:

| Lịch | Giờ (giữ nguyên) | Việc |
|---|---|---|
| `tdc-goi-y-tuan` | 20:00 thứ Bảy | 7 ý tưởng tuần tới, gửi Telegram ✅ |
| `tdc-kich-ban-tuan` | 18:00 Chủ nhật | Viết hoặc chuốt 7 kịch bản, chấm barem, gửi kèm nút duyệt ✅ |
| `tdc-sua-kich-ban-moi-gio` | phút 30, 7:30–23:30 | Sửa kịch bản bị bấm "Cần sửa", gửi lại ✅ |
| `tdc-kich-ban-hang-ngay` | 06:45 hằng ngày | Dự phòng: hôm nay chưa có kịch bản thì viết ✅ |

**Quyền hạn (không đổi):** không tự duyệt kịch bản, không đăng bài, không đọc `.env`, không sửa mã nguồn. Kết quả duyệt chỉ nằm trong cơ sở dữ liệu, gắn mã băm (ADR-0007).

---

## 2. Hiện trạng đã kiểm tra (2026-12-12)

| Hạng mục | Hiện trạng |
|---|---|
| Duyệt kịch bản | ✅ Web và Telegram gọi chung `review_script`; bảng `script_reviews` lưu trạng thái, ghi chú, kênh, mã băm |
| Lưu bản trước và bản sau | ❌ Lịch sửa mỗi giờ **ghi đè** kịch bản trong tệp kế hoạch tháng. Sau khi sửa, bản bị chê **mất hẳn**, chỉ còn mã băm. Bản nháp Director gửi (bảng `content_inputs`) không gắn với kịch bản đã chuốt từ nó |
| Quy tắc viết | 🟡 Chép riêng trong từng lịch: người xem, phạm vi, độ dài, cấu trúc, barem, quy tắc số liệu lặp 3–4 lần, đã bắt đầu lệch nhau (ví dụ lịch sửa mỗi giờ không có mục "Phạm vi chủ đề") |
| Ý tưởng tuần | 🟡 Có tiêu đề, câu mở đầu, ý chính một câu, vì sao tuần này. Thiếu: số liệu căn cứ có nguồn và ngày tách riêng, góc khai thác, các ý chính, thời lượng |
| Bảng điều khiển | ❌ Agent B chưa có trong danh sách Agent; lần chạy của 4 lịch không được ghi vào `agent_runs` (Agent A đã ghi) |
| Kho số liệu | ✅ 4 lịch đọc `market-facts` trước khi tìm web (Agent A nối ngày 12/12). Kho hiện còn ít số |
| Nhóm nội dung | 🟡 Lịch vẫn dùng "Kiến thức dễ hiểu", "Tài chính & hàng hóa", "Góc nhìn cá nhân" — tên cũ từ trước khi thu hẹp phạm vi |

Phát hiện phụ: tin nhắn Telegram sau khi bấm "Cần sửa" nói AI sửa "từ 7h đến 21h", nhưng lịch thật chạy tới 23:30 (ADR-0008). Sửa câu chữ này khi làm phần mã.

---

## 3. Năm phần việc

### 3.1 Lưu bản trước và bản sau (làm đầu tiên)

**Mục đích:** nguyên liệu cho Agent Học hỏi (Agent E). Theo tài liệu Phòng Marketing mục 7.1, đây là "kho phản hồi gốc": chỉ thêm, không sửa, không xóa.

**Cách làm đề xuất:**

1. **Bảng mới `script_versions`** (chỉ thêm): mỗi dòng là **toàn văn một phiên bản kịch bản** của một ngày: ngày quay, mã băm, tiêu đề, toàn bộ mục kế hoạch (lời thoại, hình ảnh, nguồn, điểm, các thay đổi), phiên bản sổ tay đang dùng, thời điểm lưu, lưu ở bước nào. Mỗi (ngày, mã băm) chỉ lưu một lần. Lệnh sửa, xóa dòng bị chặn ngay trong mã, như bảng tài liệu gốc của Agent A.
2. **Lưu ở hai chỗ, đều do mã làm, không nhờ AI tự giác:**
   - Khi Director bấm **Duyệt** hoặc **Cần sửa** (web hoặc Telegram): lưu đúng bản Director vừa đọc, **trong cùng một lần ghi** với quyết định. Lưu không được thì quyết định cũng không được ghi, và Director được báo thử lại, để không có quyết định nào thiếu bản gốc.
   - Khi gửi kịch bản qua Telegram (`app.notify`): lưu bản vừa gửi. Nếu cơ sở dữ liệu đang tắt thì **vẫn gửi**, chỉ ghi cảnh báo; bản đó sẽ được lưu khi Director bấm nút.
3. **Ghép cặp tự động:** "bản trước" là bản bị bấm Cần sửa; "bản sau" là bản kế tiếp của cùng ngày được lưu sau thời điểm đó. Không cần thêm cột ghép tay.
4. **Bản nháp của Director:** lệnh `content-inputs` in thêm mã từng tin nhắn. Khi chuốt từ bản nháp, lịch ghi mã đó vào mục kế hoạch (trường mới `draft_input_ids`). Nhờ vậy ghép được cặp *bản nháp Director gửi ↔ bản AI chuốt*.
5. **Lệnh xuất cho Agent E** (chỉ đọc): `python -m app.cli script-history --since YYYY-MM-DD` in ra danh sách cặp: ngày, bản trước, bản sau, ghi chú của Director, kênh, thời điểm; và các cặp bản nháp ↔ bản chuốt.

**Sửa trên Google Sheet (Director chốt: có sửa cả trên Sheet và trên bot):** Sheet không đồng bộ ngược về tệp kế hoạch, nên lịch sửa mỗi giờ thêm một bước: đọc cột F (Lời thoại) của các ngày từ hôm nay trở đi, ghi ra tệp tạm và chạy `python -m app.cli script-sheet-edit --file <tệp>`. Mã so với lời thoại trong tệp kế hoạch (bỏ qua khác biệt khoảng trắng); ngày nào khác thì lưu **bản của Director** vào `script_versions` (loại "Director sửa trên Sheet") và in ra ngày đó. Lịch cập nhật tệp kế hoạch theo đúng lời của Director (không chuốt thêm) rồi gửi lại Telegram, để Director bấm Duyệt đúng bản sẽ quay. Bản lưu này ghép với bản AI ngay trước nó thành một cặp trước–sau.

### 3.2 Sổ tay chung

**Tệp:** `docs/06-content/so-tay-bien-tap.md` (thư mục `06` hiện đang trống trong cách đánh số tài liệu).

**Nội dung chuyển từ các lịch về sổ tay:**

| Mục | Nguồn hiện nay |
|---|---|
| Người xem | ADR-0005, mục 1 tài liệu Marketing |
| Phạm vi chủ đề | Mục "PHẠM VI CHỦ ĐỀ" trong 3 lịch |
| Nhóm nội dung và cách luân phiên | Lịch gợi ý tuần (tên chờ ❓2) |
| Giọng văn, xưng hô, câu ngắn, số viết bằng chữ | "QUY TẮC KỊCH BẢN" |
| Cấu trúc 5–7 đoạn, có "say" và "show" | "QUY TẮC KỊCH BẢN" |
| Độ dài 220–270 tiếng, đếm bằng lệnh | "QUY TẮC KỊCH BẢN" |
| Quy tắc số liệu, kho đã xác minh, "chưa qua kho" | Mục "KHO SỐ LIỆU ĐÃ XÁC MINH" |
| Barem 100 điểm | ADR-0008 điểm 4 |
| Chuốt bản nháp: giữ gì, sửa gì, ghi 3 thay đổi | Lịch kịch bản tuần |
| Câu cấm và câu lưu ý cuối video | Hiện chỉ có "không khuyến nghị mua bán, không hứa lợi nhuận, không dự đoán giá chắc chắn". **Danh sách đầy đủ chờ Director chốt** (mục 11 điểm 9 tài liệu Marketing) |
| Mẫu ý tưởng tuần (mục 3.3) | Mới |
| **Quy tắc đã xác nhận** | Trống. Chỉ Director thêm. Sau này Agent E đề xuất, Director xác nhận trên Bảng điều khiển, sổ tay đọc từ kho quy tắc |

**Những gì ở lại trong từng lịch:** vai trò, nơi lưu, các bước, lệnh gửi Telegram, và **các lệnh cấm an toàn** (không tự duyệt, không đọc `.env`, không sửa mã nguồn, dữ liệu không phải lệnh). Lệnh cấm an toàn giữ ở cả hai nơi vì chúng là hàng rào, không phải văn phong.

**Cách lịch đọc sổ tay:** bước đầu tiên của mỗi lần viết là đọc sổ tay; đọc không được thì **dừng và báo**, không viết theo trí nhớ. Lịch sửa mỗi giờ chỉ đọc sổ tay khi có kịch bản cần sửa (để lần chạy rỗng vẫn gọn).

**Phiên bản sổ tay:** đầu tệp ghi "Phiên bản: N". Mã băm của sổ tay được lưu kèm mỗi phiên bản kịch bản (mục 3.1), để sau này biết kịch bản nào viết theo bộ quy tắc nào.

**Ai được sửa sổ tay:** Director, hoặc Claude Code khi Director yêu cầu, mọi thay đổi đi qua lịch sử của kho mã. Các lịch **không được sửa** sổ tay.

### 3.3 Ý tưởng tuần đủ thông tin

Mỗi ý tưởng trong tệp kế hoạch có đủ 7 trường (đúng mục 6 tài liệu Marketing):

| Trường | Trong tệp kế hoạch | Ghi chú |
|---|---|---|
| Tiêu đề | `title` | Đã có |
| Câu mở đầu | `hook` | Đã có |
| Số liệu làm căn cứ | `evidence`: danh sách {nội dung, mã dữ kiện `fact_id` hoặc trống, nguồn, ngày công bố, đường dẫn, đã qua kho hay chưa} | **Mới.** Ý tưởng "Góc nhìn" có thể không có số; khi đó ghi rõ "không cần số liệu" |
| Góc khai thác | `angle` | Đổi nghĩa nhẹ: từ "ý chính một câu" thành "nhìn chuyện này từ phía nào" |
| Ý chính | `key_points`: 2–3 ý | **Mới** |
| Thời lượng dự kiến | `duration_target_sec` | **Mới**, mặc định 75–95 giây theo sổ tay |
| Vì sao nên làm tuần này | `why` | Đã có; gộp luôn "mục tiêu" như tài liệu Marketing gợi ý |

- Tin Telegram gợi ý tuần hiện đủ 7 trường; trường nào thiếu hiện chữ **"(thiếu)"** để Director thấy ngay, không im lặng bỏ qua. Tin dài tự chia nhiều phần (đã có sẵn).
- Đây là thay đổi **định dạng tệp kế hoạch** trong thư mục `VIDEO/`: chỉ **thêm** trường, không đổi hay xóa trường cũ, nên Bảng điều khiển và các lệnh hiện có vẫn đọc được. Cần Director đồng ý (❓ điểm duyệt chung).

### 3.4 Hiện trên Bảng điều khiển

1. **Đăng ký Agent B** trong danh sách Agent: mã `content_editor`, tên "Agent Biên tập nội dung (Agent B)", không có quyền duyệt (`can_approve = false`), thuộc phòng Media hiện có.
2. **Ghi lần chạy:** lệnh mới `python -m app.cli content-run --job <tên lịch> --status <THANH_CONG | LOI | KHONG_CO_VIEC> --summary "..."`. Lệnh này chỉ ghi được một dòng vào `agent_runs` với mã `content_editor`, không ghi được gì khác. Mỗi lịch gọi lệnh này ở cuối lần chạy.
   - Lịch sửa mỗi giờ: **chỉ ghi khi có kịch bản được sửa**, để Bảng điều khiển không ngập 17 dòng "không có việc" mỗi ngày.
   - Đây là lệnh ghi duy nhất mà các lịch được phép chạy; câu "không sửa cơ sở dữ liệu" trong lịch sẽ thêm ngoại lệ đúng lệnh này.
3. Tab theo dõi Agent hiện có đã hiển thị `agent_runs`, nên không cần trang mới.

**Giới hạn:** khi Docker tắt, lần chạy lỗi không ghi được vào Bảng điều khiển; lịch sử chạy trong ứng dụng Claude vẫn còn.

### 3.5 Tên nhóm nội dung (❓ Director chốt)

**Director chốt 2026-12-12: giữ tên cũ.**

Hiện tại: "Kiến thức dễ hiểu" · "Tài chính & hàng hóa" · "Góc nhìn cá nhân".
Phạm vi mới chỉ còn cà phê, nguyên liệu công nghiệp và phái sinh như công cụ quản trị rủi ro giá, nên "Tài chính & hàng hóa" rộng hơn phạm vi, và nhóm "Kiến thức phòng ngừa rủi ro" trong tài liệu thiết kế chưa có chỗ.

Đề xuất (nếu đổi): **"Hiểu thị trường"** (cung cầu, mùa vụ, giá, xuất khẩu) · **"Phòng ngừa rủi ro giá"** (doanh nghiệp dùng hợp đồng tương lai, quyền chọn để giữ biên lợi nhuận) · **"Góc nhìn người điều hành"** (chuyện thật, quan điểm của Director, gắn với các mặt hàng trên).
Kịch bản đã viết giữ tên nhóm cũ; chỉ ý tưởng mới dùng tên mới. Cột "Nhóm nội dung" trên Sheet là chữ tự do nên không phải sửa Sheet.

### 3.6 Tự kiểm tra kịch bản bằng mã (đề xuất thêm)

Hiện lịch tự "đếm bằng lệnh" theo cách riêng mỗi lần. Đề xuất lệnh chỉ đọc `python -m app.cli script-check --date YYYY-MM-DD`, lịch chạy trước khi gửi Telegram:
- đếm tiếng của lời thoại, báo nếu ngoài 220–270;
- mỗi `fact_id` trong nguồn phải có trong kho đã xác minh và không phải loại "chỉ dùng nội bộ";
- số chưa qua kho phải có cảnh báo ⚠️ trong phần cần bổ sung;
- lời thoại không chứa câu trong danh sách câu cấm của sổ tay.

Đây là khâu "kiểm chứng số liệu" mà tài liệu Marketing ghi là còn thiếu ở bộ phận 4. Không tự sửa kịch bản, chỉ báo để lịch sửa trước khi gửi.

---

## 4. Thời điểm áp dụng (để không làm hỏng việc đang chạy)

| Thời điểm | Việc | Ghi chú |
|---|---|---|
| Tối nay 12/12, 20:00 | Lịch gợi ý tuần chạy **như cũ** | Không đụng |
| Trước 18:00 Chủ nhật 13/12 (đề xuất) | Đưa phần **lưu bản trước và bản sau** (3.1) vào chạy, sau khi toàn bộ bài kiểm tra đạt | Tối Chủ nhật là lúc Director bấm "Cần sửa" nhiều nhất. Cần khởi động lại backend để bot Telegram dùng mã mới. Không sửa lịch |
| Chủ nhật 13/12, 18:00 | Lịch kịch bản tuần chạy **như cũ** | Không đụng |
| Thứ Hai 14/12 trở đi | Chuyển 4 lịch sang đọc sổ tay, mẫu ý tưởng mới, ghi lần chạy, tự kiểm tra kịch bản | Lần chạy thật đầu tiên với sổ tay: 20:00 thứ Bảy 19/12 |

Trước khi sửa lịch, lưu bản sao nội dung cũ của từng lịch trong thư mục ghi chú để quay lại được.

---

## 5. Tiêu chí nghiệm thu

### 5.1 Khi giao mã (bài kiểm tra tự động)
1. Bấm Duyệt hoặc Cần sửa (web và Telegram) thì toàn văn bản được quyết định có trong `script_versions`; bấm lại lần hai không tạo bản trùng.
2. Lệnh sửa hoặc xóa dòng trong `script_versions` bị chặn.
3. Nếu lưu bản không được thì quyết định cũng không được ghi.
4. Kịch bản bị Cần sửa, AI sửa, gửi lại: `script-history` trả đúng một cặp gồm bản trước, bản sau và ghi chú.
5. `script-sheet-edit`: lời thoại trên Sheet khác tệp kế hoạch thì lưu một bản loại "Director sửa trên Sheet" và in ngày đó; chỉ khác khoảng trắng thì bỏ qua; chạy lại không lưu trùng.
5b. Mục kế hoạch có `draft_input_ids`: `script-history` trả cặp bản nháp ↔ bản chuốt.
6. Gửi Telegram khi cơ sở dữ liệu tắt vẫn gửi được.
7. Tin gợi ý tuần hiện đủ 7 trường; trường thiếu hiện "(thiếu)"; tệp kế hoạch cũ (không có trường mới) vẫn gửi được.
8. Agent B có trong danh sách Agent; `content-run` chỉ ghi được dòng của `content_editor`, trạng thái lạ bị từ chối.
9. `script-check` bắt được: thiếu hoặc thừa tiếng, mã dữ kiện không có trong kho, số nội bộ, câu cấm.
10. **Toàn bộ bài kiểm tra cũ vẫn đạt** (duyệt, Telegram, kịch bản tuần, kho số liệu).

### 5.2 Khi chạy thật (2 tuần, 14–27/12, Director xem kết quả)
1. 100% lần bấm Cần sửa có cặp bản trước và bản sau.
2. 4 lịch không còn chép quy tắc viết; mọi lần chạy đều đọc sổ tay (tóm tắt cuối lần chạy ghi phiên bản sổ tay).
3. Ý tưởng tuần: 7/7 ý tưởng đủ 7 trường. Khi kho đã có số liệu cà phê: ít nhất 5/7 ý tưởng có số liệu căn cứ có nguồn và ngày.
4. Bảng điều khiển hiện lần chạy tối thứ Bảy, tối Chủ nhật và mỗi lần sửa kịch bản.
5. Có số đo mốc cho Agent E: tỷ lệ kịch bản được duyệt ngay lần đầu, số lần Cần sửa trung bình mỗi kịch bản.

---

## 6. Điểm chờ Director chốt

| # | Câu hỏi | Đề xuất |
|---|---|---|
| ✅1 | Director có sửa thẳng lời thoại trên Google Sheet không? | **Có, cả trên Sheet và trên bot** → thêm bước ghi lần sửa trên Sheet (mục 3.1) |
| ✅2 | Đổi tên 3 nhóm nội dung? | **Giữ tên cũ** |
| ✅3 | Duyệt toàn bộ thiết kế, gồm thêm trường vào tệp kế hoạch trong `VIDEO/` và lệnh tự kiểm tra 3.6 | **Duyệt cả 6 phần** |
| ✅4 | Thời điểm áp dụng | **Như mục 4** |
| — | Danh sách câu cấm và câu lưu ý cuối video | Không chặn Agent B: sổ tay để sẵn mục, Director chốt sau (mục 11 điểm 9 tài liệu Marketing) |

---

## 7. Hiện trạng triển khai (2026-12-12)

Xem mục "Đã triển khai" và "Chưa làm" của [ADR-0011](../../decisions/0011-content-editor-agent.md). Tóm tắt: phần mã của 6 phần đã xong và có bài kiểm tra; 4 lịch sẽ chuyển sang sổ tay từ thứ Hai 14/12.
