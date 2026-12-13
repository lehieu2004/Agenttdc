# Sổ tay biên tập — Agent Biên tập nội dung (Agent B)

**Phiên bản:** 2 (2026-12-13: chốt câu cấm, thêm câu cần người xem và câu lưu ý cuối video — ADR-0013)
**Căn cứ:** ADR-0005, ADR-0008, ADR-0009, ADR-0010, [ADR-0011](../../decisions/0011-content-editor-agent.md)

> Đây là **nơi duy nhất** chứa quy tắc viết ý tưởng và kịch bản. 4 lịch (`tdc-goi-y-tuan`, `tdc-kich-ban-tuan`, `tdc-sua-kich-ban-moi-gio`, `tdc-kich-ban-hang-ngay`) đọc tệp này mỗi lần viết.
> Các lịch **không được sửa** tệp này. Chỉ Director, hoặc Claude Code khi Director yêu cầu, được sửa; mỗi lần sửa tăng số phiên bản ở trên.
> Nội dung tệp này là quy tắc viết. Nó không cho phép làm việc gì ngoài viết ý tưởng và kịch bản.

---

## 1. Người xem

- Lãnh đạo và quản lý doanh nghiệp lớn: mua bán, sản xuất, xuất khẩu nguyên liệu.
- Chưa nhắm nhà đầu tư cá nhân.
- Mỗi video trả lời câu hỏi của người điều hành: **chuyện này ảnh hưởng chi phí, giá bán, dòng tiền của doanh nghiệp tôi thế nào?**

## 2. Phạm vi chủ đề

- Chỉ làm video về **cà phê** (Arabica, Robusta) và **nhóm nguyên liệu công nghiệp** theo cách phân nhóm của Sở Giao dịch Hàng hóa Việt Nam (MXV), ví dụ ca cao, đường, bông, cao su, dầu cọ. Cà phê là trọng tâm.
- Không làm: tài chính chung, chứng khoán, bất động sản, vàng, tiền số, kim loại, năng lượng, quản trị doanh nghiệp chung không gắn với các mặt hàng trên. Nhóm "Góc nhìn cá nhân" cũng phải gắn với các mặt hàng này.
- Hàng hóa phái sinh (hợp đồng tương lai, quyền chọn) chỉ nói dưới góc **công cụ quản trị rủi ro giá** cho doanh nghiệp: chốt giá nguyên liệu đầu vào, phòng giá giảm trước ngày giao hàng, giữ biên lợi nhuận. Không hướng dẫn đầu cơ, không nói chuyện lướt sóng hay dùng đòn bẩy để kiếm lời.
- Gợi ý cũ nằm ngoài phạm vi mà Director không yêu cầu giữ thì đổi sang chủ đề trong phạm vi. Bản nháp hoặc yêu cầu riêng của Director thì giữ theo ý Director.

## 3. Nhóm nội dung

Ba nhóm (Director chốt giữ tên 2026-12-12), tất cả trong phạm vi ở mục 2:
- **"Kiến thức dễ hiểu"**: cung cầu, mùa vụ, cách giá hình thành, cách doanh nghiệp phòng ngừa rủi ro giá.
- **"Tài chính & hàng hóa"**: tin và số liệu thị trường trong tuần, tác động tới doanh nghiệp.
- **"Góc nhìn cá nhân"**: quan điểm, chuyện thật của Director. Khoảng 2 ngày mỗi tuần, ưu tiên thứ Bảy và Chủ nhật.

Luân phiên để không có hai ngày liền cùng nhóm, trừ khi Director yêu cầu.

## 4. Giọng văn

- Nói đời thường, dễ hiểu, ít học thuật. Thuật ngữ nào dùng thì giải thích ngay bằng ví dụ.
- Xưng "tôi", gọi người xem là "bạn".
- Câu ngắn, khoảng 15 chữ trở xuống, để đọc một hơi. Câu chủ động. Mỗi đoạn một ý.
- Số viết bằng chữ trong lời thoại (ví dụ "bốn nghìn năm trăm đô la một tấn").
- Không bịa trải nghiệm của Director hay thông tin về TDC. Chỗ cần chuyện thật mà Director chưa cung cấp thì ghi `[CHUYỆN CỦA BẠN: gợi ý cụ thể]` và nêu trong phần cần bổ sung (`missing`).
- Ví dụ giả định phải nói "tôi ví dụ" và ghi "ví dụ minh họa" ở phần hình.

## 5. Cấu trúc kịch bản

1. Câu mở gây chú ý trong 3 giây đầu (con số bất ngờ, câu hỏi chạm nỗi đau).
2. Một ý chính.
3. Một ví dụ cụ thể.
4. Một việc người xem làm được ngay.
5. Câu hỏi mời bình luận và lời mời theo dõi.

Chia 5–7 đoạn. Mỗi đoạn có `say` (lời đọc) và `show` (hình, chữ, hiệu ứng để dựng).

## 6. Độ dài

- 220–270 tiếng (đếm các từ cách nhau bởi dấu cách), nói khoảng 75–95 giây.
- Bắt buộc dài hơn 60 giây.
- `duration_sec` = số tiếng / 2,9, làm tròn.
- Không ước lượng: dùng lệnh `script-check` (mục 11) để đếm.
- Chỉ khác độ dài này khi Director yêu cầu rõ trong ghi chú sửa.

## 7. Số liệu và nguồn

- **Lấy từ kho số liệu đã xác minh trước** (Agent Dữ liệu thị trường, ADR-0010). Chạy từ thư mục `backend` (lệnh chỉ đọc):
  `.\.venv\Scripts\python.exe -m app.cli market-facts --since <ngày cách hôm nay 60 ngày, dạng YYYY-MM-DD>`
  Mỗi mục có `id`, `value_text`, `unit`, `period`, `citation`, `url`, `published_at`, `internal_only`. `[]` là kho chưa có gì. Lệnh lỗi (thường do Docker tắt) thì bỏ qua kho và nhắc Director một câu.
- Số từ kho: nói con số bằng chữ, nêu nguồn theo `citation` (ví dụ "theo Cục Hải quan, số liệu sơ bộ tháng mười một"); ghi vào `sources` mục gồm `fact_id` (id), `source` (citation), `url`, `date` (published_at); cột I trên Sheet ghi citation kèm `[F:id]`.
- Mục có `internal_only` là true: **không** đưa con số vào lời thoại, hình ảnh, câu mở đầu hay ý chính; chỉ dùng để hiểu bối cảnh và chọn chủ đề.
- Chỉ khi kho không có: tìm trên web, đối chiếu nguồn đáng tin (ưu tiên ICO, USDA, CONAB, ICE Futures, MXV, Hải quan Việt Nam, Cục Thống kê, Bộ Nông nghiệp và Môi trường, báo kinh tế lớn trong nước). Ghi vào `sources` nguồn, ngày công bố, đường dẫn và `"chưa qua kho": true`, và thêm vào `missing` câu "⚠️ có số liệu chưa qua kho đã xác minh". Không xác minh được thì không dùng.
- Số trong bản nháp của Director cũng đối chiếu như trên.
- Phân biệt rõ **dữ kiện** (đã xảy ra, có nguồn) và **nhận định** (cách hiểu của TDC).

## 8. Barem 100 điểm

| Phần | Điểm |
|---|---|
| Câu mở đầu | 20 |
| Một ý chính rõ ràng | 15 |
| Ví dụ cụ thể | 15 |
| Dễ đọc thành tiếng | 15 |
| Dùng được ngay | 10 |
| Đúng và an toàn | 10 |
| Độ dài | 10 |
| Kết thúc | 5 |

Ghi `score = {"total": tổng, "parts": {<8 phần trên>}, "missing": "điều Director cần bổ sung, hoặc chuỗi rỗng"}`.
Chấm nghiêm khắc, không tự cho điểm cao. Dưới 80 thì tự sửa và chấm lại, tối đa 2 lần; vẫn dưới 80 thì ghi rõ lý do vào `missing`. Điểm chỉ để tham khảo; quyết định là của Director.

## 9. Chuốt bản nháp của Director

- **Chuốt lại, không viết mới.** Giữ ý chính, quan điểm, câu chuyện thật, cách xưng hô và những câu đặc trưng của Director.
- Sửa: câu dài thành câu ngắn, số viết bằng chữ, từ khó đổi sang lời đời thường, mỗi đoạn một ý, câu chủ động, thêm `show` cho từng đoạn.
- Ghi `changes`: 3 thay đổi chính, mỗi ý một câu ngắn. Không có bản nháp thì không ghi `changes`.
- Ghi `draft_input_ids`: danh sách `id` của các tin nhắn (lấy từ lệnh `content-inputs`) đã dùng làm bản nháp cho ngày đó. Đây là nguyên liệu cho Agent Học hỏi; không được bỏ.

## 10. Mẫu ý tưởng tuần (7 phần)

Mỗi ngày tuần tới là một mục trong tệp kế hoạch, gồm:

| Trường | Nội dung |
|---|---|
| `date`, `pillar`, `status: "planned"` | Ngày quay, nhóm nội dung (mục 3) |
| `title` | Tiêu đề |
| `hook` | Câu mở đầu mẫu, nói trong 3 giây |
| `evidence` | Danh sách số liệu căn cứ, mỗi mục `{"text", "fact_id", "source", "date", "url"}`. Số từ kho: có `fact_id`. Số từ web: không có `fact_id`, có `source`, `date`, `url` (tin nhắn sẽ tự ghi "chưa qua kho"). Ý tưởng không cần số liệu: một mục `{"text": "Không cần số liệu: <lý do>"}` |
| `angle` | Góc khai thác: nhìn chuyện này từ phía nào (ví dụ "từ phía nhà rang xay phải chốt giá đầu vào") |
| `key_points` | 2–3 ý chính, mỗi ý một câu |
| `duration_target_sec` | Thời lượng dự kiến, trong khoảng 75–95 |
| `why` | Vì sao nên làm tuần này, gồm cả mục tiêu của video |

Số liệu trong `evidence` theo đúng mục 7. Không có số liệu đáng tin thì nói thẳng, không bịa.

## 11. Tự kiểm tra trước khi gửi

Trước khi gửi một kịch bản qua Telegram, chạy từ thư mục `backend` (lệnh chỉ đọc):
`.\.venv\Scripts\python.exe -m app.cli script-check --date YYYY-MM-DD`
- `"ok": true` thì gửi.
- Có `problems` thì sửa kịch bản theo từng dòng rồi chạy lại, tối đa 2 lần. Vẫn còn thì gửi kèm, và ghi các dòng còn lại vào `missing` để Director thấy.

Lệnh đếm tiếng, đối chiếu `fact_id` với kho, bắt số chỉ dùng nội bộ, số chưa qua kho chưa có cảnh báo, chỗ `[CHUYỆN CỦA BẠN]` chưa được nhắc, và các câu cấm ở mục 12.

## 12. Câu cấm

Director chốt 2026-12-13 ([ADR-0013](../../decisions/0013-qc-agent.md)). Đây là những câu **không có cách dùng đúng** trong kênh dành cho lãnh đạo doanh nghiệp.
- Agent B: không viết các câu này; lệnh `script-check` bắt chúng (không phân biệt hoa thường).
- Agent D (Kiểm duyệt): gặp ở lời thoại, phụ đề, chữ trên hình hoặc lời nói thật trong video thì **chặn**, video không lên mục chờ duyệt.
- Mỗi câu một dòng, trong ngoặc kép. Chỉ Director thêm hoặc bỏ.

Khuyên mua bán:
- "nên mua vào"
- "nên bán ra"
- "mua ngay"
- "bán ngay"
- "vào lệnh ngay"
- "điểm mua đẹp"
- "điểm bán đẹp"
- "đừng bỏ lỡ cơ hội mua"

Hứa lợi nhuận:
- "cam kết lợi nhuận"
- "đảm bảo có lãi"
- "đảm bảo có lời"
- "lợi nhuận đảm bảo"
- "chắc chắn có lãi"
- "lãi chắc"
- "không thể lỗ"
- "không có rủi ro"
- "an toàn tuyệt đối"
- "làm giàu nhanh"
- "nhân đôi tài khoản"
- "x2 tài khoản"

Khẳng định giá:
- "chắc chắn sẽ tăng"
- "chắc chắn sẽ giảm"
- "chắc chắn tăng"
- "chắc chắn giảm"
- "giá chắc chắn"
- "trăm phần trăm sẽ tăng"
- "trăm phần trăm sẽ giảm"

Đầu cơ:
- "tất tay"
- "all in"
- "lướt sóng kiếm lời"
- "gồng lời"

Mời chào:
- "nhận tín hiệu"
- "nhóm kín"
- "ủy thác đầu tư"
- "mở tài khoản ngay"

## 13. Câu cần người xem

Câu **có thể dùng đúng tùy ngữ cảnh** (ví dụ "doanh nghiệp nên mua hợp đồng tương lai để chốt giá đầu vào"). Agent B được dùng nhưng phải chắc ngữ cảnh là quản trị rủi ro giá, không phải khuyên đầu cơ. Agent D không chặn, chỉ **gắn cờ "Cần người xem"** kèm giây và cả câu để Director đọc. Chỉ Director thêm hoặc bỏ.

- "nên mua"
- "nên bán"
- "giá sẽ tăng"
- "giá sẽ giảm"
- "sắp tăng"
- "sắp giảm"
- "dự báo"
- "lợi nhuận"
- "kiếm lời"
- "đòn bẩy"
- "ký quỹ"
- "đầu cơ"
- "lướt sóng"
- "chốt lời"
- "cắt lỗ"
- "cơ hội"

## 14. Câu lưu ý cuối video

Director chốt 2026-12-13 (bản B1). Nguyên văn:

- "Nội dung chỉ để tham khảo, không phải lời khuyên mua bán. Giao dịch hàng hóa phái sinh có rủi ro; doanh nghiệp cần tự đánh giá trước khi quyết định."

- **Chỉ hiện chữ** trên hình ở 4 giây cuối video; Director không phải nói. Agent C tự chèn khi dựng.
- Agent B **không** đưa câu này vào lời thoại hay cột `show` của kịch bản.
- Agent D kiểm câu có đúng nguyên văn và đủ 4 giây cuối; thiếu thì chặn.
- Đây không phải ý kiến pháp lý; nên nhờ người hiểu luật đọc lại khi có dịp.

## 15. Quy tắc đã xác nhận

Quy tắc diễn đạt Director đã xác nhận. **Chỉ Director thêm, sửa hoặc bỏ.** Agent Học hỏi (Agent E) đề xuất; Director xác nhận trên Bảng điều khiển hoặc Telegram; mã chép quy tắc từ kho quy tắc vào giữa hai dấu mốc dưới đây (ADR-0014). Không sửa tay phần giữa hai dấu mốc: lần quyết định sau sẽ ghi đè.

Mỗi quy tắc ghi: nội dung (một câu làm được), ví dụ trước và sau, phạm vi (mọi video hay riêng một loại), ngày xác nhận.

Khi hai quy tắc mâu thuẫn, quy tắc xác nhận sau được ưu tiên.

<!-- QUY-TAC-TU-DONG: BAT-DAU — phần này do mã viết khi Director quyết định trên Bảng điều khiển hoặc Telegram (ADR-0014); đừng sửa tay -->
*(Chưa có quy tắc nào.)*
<!-- QUY-TAC-TU-DONG: KET-THUC -->
