# Thiết kế Phòng Marketing — TDC AI Enterprise

**Phiên bản:** 1.0
**Trạng thái:** **Đã chốt** (Director chốt cơ cấu 8 bộ phận, 5 Agent ngày 2026-12-13). Cả 5 Agent đã có mã, đang chạy thử và chờ nghiệm thu; tiến độ xem `TIEN-DO-AGENT.md`.
**Ngày:** 2026-12-12 (đề xuất) · 2026-12-13 (chốt)

> Cột "Hiện trạng" ở mục 3 là ảnh chụp ngày 2026-12-12, trước khi xây các Agent. Hiện trạng mới nhất nằm trong ADR-0010 đến ADR-0014 và bảng tiến độ.
**Quyết định đi kèm:** [ADR-0009](../../decisions/0009-marketing-department-structure.md)
**Nguồn ý tưởng:** Bản bàn giao "Đánh giá và tư vấn xây dựng phòng AI Agent Marketing TDC" (trao đổi giữa Human Director và ChatGPT), đối chiếu với hệ thống đang chạy.

> **Quy ước trong tài liệu:** ✅ đã triển khai · 🟡 có một phần · ❌ chưa có · ❓ chờ Director chốt.
> Mọi nội dung không có ✅ là **thiết kế dự kiến**, chưa phải chức năng đang chạy.

---

## 1. Mục tiêu

Xây dựng thương hiệu TDC về **hàng hóa phái sinh** trên mạng xã hội, trước mắt là **TikTok** và một phần **YouTube**.

**Phạm vi chủ đề (Director chốt 2026-12-12, giai đoạn đầu):** **chỉ cà phê và nhóm nguyên liệu công nghiệp.**
- Cà phê Arabica.
- Cà phê Robusta.
- Các mặt hàng khác trong nhóm nguyên liệu công nghiệp ❓ (cần chốt cụ thể những mặt hàng nào). Theo cách phân nhóm của Sở Giao dịch Hàng hóa Việt Nam (MXV), nhóm này có cả cà phê, cùng các mặt hàng như ca cao, đường, bông, cao su, dầu cọ. Cần kiểm tra lại danh mục hiện hành trên trang MXV trước khi chốt.

**Người xem chính (Director chốt 2026-12-12, giai đoạn đầu):** lãnh đạo, quản lý doanh nghiệp, giữ đúng như [ADR-0005](../../decisions/0005-automatic-content-planning.md). Chưa nhắm nhà đầu tư cá nhân.

**Mở rộng sau này (khi giai đoạn đầu chạy ổn):**
- Chủ đề: mở ra **cả 4 nhóm hàng hóa phái sinh** (nông sản, nguyên liệu công nghiệp, kim loại, năng lượng).
- Người xem: thêm **nhà đầu tư cá nhân**. Lúc đó cần chốt lại giọng văn, danh sách câu cấm và câu lưu ý riêng cho nhóm này, vì rủi ro "bị hiểu là khuyến nghị mua bán" cao hơn nhiều so với người xem là doanh nghiệp.
- "Ổn" nghĩa là gì sẽ do Director quyết. Gợi ý: quy trình 8 tuần ở mục 10 đạt tiêu chí nghiệm thu, và kho quy tắc phong cách đã đủ dùng.
- Thiết kế Agent A và kho dữ liệu phải **cho phép thêm mặt hàng mà không phải làm lại**: mỗi mặt hàng là một dòng cấu hình (tên, sàn, mã hợp đồng, nguồn số liệu), không viết riêng từng mặt hàng.

Hệ quả cho nội dung:
- Hàng hóa phái sinh được nói dưới góc **công cụ quản trị rủi ro giá** cho doanh nghiệp mua bán, sản xuất, xuất khẩu nguyên liệu (ví dụ: chốt giá đầu vào, phòng ngừa giá cà phê giảm trước khi giao hàng), không phải công cụ kiếm lời ngắn hạn.
- Nhóm "Kiến thức giao dịch" trong đề xuất của ChatGPT đổi thành **"Kiến thức phòng ngừa rủi ro"**: cách doanh nghiệp dùng hợp đồng tương lai, hợp đồng quyền chọn để giữ biên lợi nhuận. Không hướng dẫn mua bán để đầu cơ.
- Số liệu thị trường phải trả lời câu hỏi của người điều hành: "chuyện này ảnh hưởng chi phí, giá bán, dòng tiền của tôi thế nào?".
- Giọng văn giữ như ADR-0005: lời nói đời thường, ít học thuật, thuật ngữ nào dùng phải giải thích ngay bằng ví dụ.

Mục tiêu dài hạn: sau 1–2 tháng, AI nắm được cách diễn đạt, cách nghĩ về nội dung và phong cách dựng video của Director. Director chủ yếu **định hướng và phê duyệt**, ít phải sửa lại bài của AI.

---

## 2. Nguyên tắc

1. **Director giữ quan điểm.** AI đề xuất ý tưởng và hoàn thiện kịch bản. Luận điểm, góc nhìn và chuyện thật là của Director. AI không tự đổi quan điểm và không bịa trải nghiệm.
2. **Tách "bộ phận chức năng" và "Agent thực thi".**
   - *Bộ phận chức năng* là một mảng việc cần có người (hoặc máy) chịu trách nhiệm, giống một phòng ban trên sơ đồ.
   - *Agent thực thi* là một chương trình AI cụ thể được giao chạy một hoặc nhiều mảng việc đó.
   - Có thể có 8 bộ phận chức năng nhưng chỉ cần 5 Agent. Chỉ tách thêm Agent khi khối lượng việc hoặc chất lượng đòi hỏi.
3. **Mọi sản phẩm đối ngoại phải qua Approval Engine trên Dashboard.** Kịch bản (tài liệu nội bộ) được duyệt trên Telegram hoặc web theo [ADR-0007](../../decisions/0007-script-approval-on-telegram.md). Video chỉ được duyệt trên Dashboard.
4. **Số liệu thật phải có nguồn và ngày.** Số liệu đưa vào kịch bản chỉ được lấy từ tầng *đã xác minh* (xem [data-architecture.md](../05-data-architecture/data-architecture.md)).
5. **Không khuyến nghị mua bán, không hứa lợi nhuận, không dự báo giá như một lời khẳng định.** Phân biệt rõ *dữ kiện* (điều đã xảy ra, có nguồn) và *nhận định* (cách hiểu của TDC).
6. **Học phương pháp, không sao chép nội dung** của các kênh khác.

---

## 3. Tám bộ phận chức năng

| # | Bộ phận | Nhiệm vụ chính | Đầu ra | Hiện trạng |
|---|---|---|---|---|
| 1 | **Nghiên cứu thị trường hàng hóa** | Theo dõi Arabica, Robusta: giá, cung cầu, tồn kho, mùa vụ, thời tiết, xuất khẩu. Thu thập và xác minh tin. | Bản tin thị trường tuần; kho số liệu đã xác minh | ❌ |
| 2 | **Nghiên cứu truyền thông** | Theo dõi kênh TikTok/YouTube cùng lĩnh vực. Phân tích câu mở đầu, cách kể chuyện, nhịp dựng, cách trình bày. | Bản ghi "cách làm hay" hằng tuần | ❌ (mới có thư mục `VIDEO/Video mẫu/`) |
| 3 | **Chiến lược và ý tưởng** | Kết hợp số liệu và nghiên cứu truyền thông để đề xuất, chấm điểm, xếp hạng ý tưởng; lập lịch nội dung. | Danh sách ý tưởng tuần | 🟡 7 gợi ý lúc 20:00 thứ Bảy ([ADR-0008](../../decisions/0008-weekly-script-workflow.md)), chưa có số liệu làm căn cứ |
| 4 | **Biên tập kịch bản** | Từ định hướng của Director viết thành kịch bản; chuốt ngôn ngữ; kiểm chứng số liệu; hoàn thiện mở đầu, kết thúc. | Kịch bản chờ duyệt | ✅ Chuốt bản nháp, chấm thang 100 điểm, duyệt Telegram/web. Còn thiếu khâu kiểm chứng số liệu |
| 5 | **Sản xuất và dựng video** | Dựng từ cảnh quay của Director: cắt, phụ đề, hình chèn, biểu đồ, âm thanh. | Video chờ duyệt | 🟡 Có quy trình dựng bằng FFmpeg; quy tắc video người thật đã chốt nhưng chưa triển khai ([ADR-0004](../../decisions/0004-real-person-video-editing.md)) |
| 6 | **Kiểm duyệt chất lượng** | Đúng số liệu, đúng định hướng đã duyệt, phụ đề khớp lời, hình và tiếng đạt chuẩn, không vi phạm quy tắc nội dung tài chính. | Phiếu kiểm tra kèm từng video | 🟡 Mới kiểm tra kỹ thuật (độ phân giải, thời lượng) |
| 7 | **Phân tích hiệu quả** | Thu lượt xem, thời gian xem, tỷ lệ xem hết, bình luận, chia sẻ, người theo dõi mới. Tìm chủ đề và cách mở đầu hiệu quả. | Báo cáo hiệu quả tuần | ❌ |
| 8 | **Học hỏi và cải tiến** | Rút ra quy tắc diễn đạt và quy tắc dựng từ bản sửa, phản hồi và số liệu hiệu quả; trình Director xác nhận. | Kho quy tắc phong cách | ❌ |

### Nhận xét về mô hình 8 bộ phận

**Hợp lý:**
- Tách nghiên cứu thị trường (bộ phận 1) khỏi nghiên cứu truyền thông (bộ phận 2) là đúng, vì hai việc này cần kỹ năng khác nhau.
- Có bộ phận học hỏi (bộ phận 8) là điểm mấu chốt. Thiếu bộ phận này, AI sẽ mắc lại đúng những lỗi đã được sửa.

**Chồng chéo:**
- Bộ phận 3 và 4 cùng dùng một hiểu biết về giọng văn và người xem. Nếu tách thành hai Agent, chúng dễ "hiểu" Director theo hai cách khác nhau. Nên để một Agent làm cả hai việc.
- Bộ phận 2, 7 và 8 đều là **học**: học từ kênh khác, học từ số liệu của mình, học từ Director. Cả ba cùng đổ về một kho quy tắc, nên một Agent là đủ ở giai đoạn đầu.
- Bộ phận 1 trùng với **Financial Intelligence Center** đã có trong [organization-design.md](organization-design.md). Không lập phòng mới; dùng chung, chỉ thu hẹp trước về cà phê.

**Còn thiếu trong đề xuất của ChatGPT:**
- **Phát hành.** Sơ đồ có bước "Phát hành" nhưng không ai phụ trách. Hiện Director tự đăng. Cần ghi rõ: ai đăng, ai viết tiêu đề và mô tả, ai gắn thẻ, đăng giờ nào.
- **Quản lý tư liệu.** Cảnh quay gốc, hình ảnh, biểu đồ, nhạc nền cần nơi lưu và quyền sử dụng rõ ràng (nhạc và hình phải có giấy phép).
- **Tuân thủ nội dung tài chính.** Giao dịch hàng hóa phái sinh tại Việt Nam qua Sở Giao dịch Hàng hóa Việt Nam (MXV) có quy định riêng. Cần một danh sách "câu không được nói" và câu lưu ý chuẩn ở cuối video. Việc này gắn vào bộ phận 6 nhưng nội dung danh sách phải do Director (hoặc người hiểu luật) chốt.
- **Bình luận và tin nhắn.** Ai trả lời bình luận, có được trả lời câu hỏi kiểu "có nên mua không"? Thuộc phòng CRM & Community, chưa làm ở giai đoạn này nhưng cần quy tắc trước khi kênh lớn.
- **Người xem cụ thể.** Đề xuất chưa nói rõ người xem là ai. Director đã chốt: lãnh đạo doanh nghiệp (xem mục 1).

---

## 4. Ghép vào cơ cấu 9 phòng ban hiện có

Phòng Marketing **không phải phòng ban thứ 10**. Đây là một **khối** do AI CMO phụ trách, gồm các phòng đã có trên sơ đồ:

| Bộ phận chức năng | Thuộc phòng ban trong [organization-design.md](organization-design.md) |
|---|---|
| 1. Nghiên cứu thị trường | Financial Intelligence (dùng chung toàn hệ thống) |
| 2. Nghiên cứu truyền thông | Strategy & Research |
| 3. Chiến lược và ý tưởng | Strategy & Research |
| 4. Biên tập kịch bản | Content & Creative |
| 5. Sản xuất và dựng video | Media Production |
| 6. Kiểm duyệt chất lượng | Brand & Quality (giám sát bởi AI Controller) |
| 7. Phân tích hiệu quả | Data & Analytics |
| 8. Học hỏi và cải tiến | Data & Analytics |
| *(chưa có)* Phát hành | Social Media |
| *(chưa có)* Bình luận, khách hàng | CRM & Community |

AI CMO chưa cần là một Agent riêng. Ở giai đoạn này, **Director đóng vai CMO**; tài liệu này và kho quy tắc phong cách đóng vai "chiến lược nội dung".

---

## 5. Năm Agent thực thi

| Agent | Bộ phận phụ trách | Việc làm | Quyền hạn | Từ Agent hiện có |
|---|---|---|---|---|
| **A. Dữ liệu thị trường** | 1 | Thu thập từ nguồn đã chốt, ghi nguồn và giờ, xác minh, chống trùng, đưa lên tầng *đã xác minh*. Viết bản tin thị trường tuần. | Chỉ đọc nguồn công khai hoặc nguồn có quyền truy cập. Không viết nội dung đối ngoại. | Mới. Là Agent đầu tiên của Financial Intelligence Center |
| **B. Biên tập nội dung** | 3, 4 | Đề xuất ý tưởng có căn cứ số liệu; viết hoặc chuốt kịch bản; tự chấm điểm; đối chiếu mọi con số với kho đã xác minh. | Không tự duyệt kịch bản. | Mở rộng từ `media_strategist` và các lịch `tdc-goi-y-tuan`, `tdc-kich-ban-tuan`, `tdc-sua-kich-ban-moi-gio` |
| **C. Dựng video** | 5 | Dựng theo bộ tiêu chuẩn dựng TDC và kho quy tắc dựng. | Không ghi đè cảnh quay gốc. Không tự đưa video vào `Hoàn thành/`. | `media_producer` |
| **D. Kiểm duyệt** | 6 | Kiểm tra kỹ thuật, nội dung, số liệu, tuân thủ; ghi phiếu kiểm tra. | Chỉ chuyển trạng thái sang *đang kiểm tra*; không thay Director duyệt. | Mở rộng từ `ai_controller_qc` |
| **E. Học hỏi** | 2, 7, 8 | Mỗi tuần: tổng hợp bản sửa và phản hồi, số liệu hiệu quả, ghi chép từ kênh khác; đề xuất quy tắc mới. | **Chỉ đề xuất** quy tắc. Không tự xác nhận quy tắc. | Mới |

Khi nào tách thêm Agent:
- Tách **bộ phận 2** ra khỏi E khi việc theo dõi kênh khác cần chạy hằng ngày.
- Tách **ý tưởng (3)** khỏi **kịch bản (4)** chỉ khi chất lượng ý tưởng là điểm nghẽn rõ ràng.

---

## 6. Quy trình một tuần

Lịch dưới đây **giữ theo hệ thống đang chạy** ([ADR-0008](../../decisions/0008-weekly-script-workflow.md)). ChatGPT đề xuất gửi 8–10 ý tưởng vào thứ Hai ❓; nếu Director muốn đổi thì sửa ADR-0008.

```text
Thứ Hai → thứ Sáu   Agent A cập nhật số liệu; Agent E ghi chép kênh khác
                    Director quay, Agent C dựng, Agent D kiểm tra, Director duyệt video trên Dashboard
                    Director đăng video (thủ công)
Thứ Sáu             Agent A gửi bản tin thị trường tuần               [MỚI]
Thứ Bảy 20:00       Agent B gửi 7 ý tưởng, mỗi ý tưởng kèm số liệu căn cứ   [có, sẽ bổ sung căn cứ]
Trước CN 18:00      Director chọn ý tưởng, gửi định hướng hoặc bản nháp     [có]
Chủ nhật 18:00      Agent B viết hoặc chuốt 7 kịch bản, gửi nút duyệt       [có]
Chủ nhật tối        Agent E gửi: báo cáo hiệu quả + quy tắc mới đề xuất     [MỚI]
                    Director xác nhận / từ chối từng quy tắc
```

Mỗi ý tưởng gửi Director gồm: tiêu đề, câu mở đầu, **số liệu làm căn cứ (có nguồn và ngày)**, góc khai thác, ý chính, thời lượng dự kiến, vì sao nên làm tuần này. ChatGPT đề xuất thêm "mục tiêu" cho từng ý tưởng; có thể gộp vào "vì sao nên làm".

---

## 7. Bộ nhớ phong cách

Đây là phần quyết định AI có "hiểu" Director sau 1–2 tháng hay không.

### 7.1 Ba kho

| Kho | Chứa gì | Ghi chú |
|---|---|---|
| **Phản hồi gốc** | Mỗi lần Director sửa hoặc bấm "Cần sửa": bản trước, bản sau, ghi chú, ngày, video nào. | Chỉ thêm, không sửa, không xóa. **Hiện bảng `script_reviews` chỉ lưu ghi chú và mã băm**, chưa lưu bản trước và bản sau, nên cần bổ sung. |
| **Quy tắc diễn đạt** | Quy tắc rút ra về giọng văn, cách mở đầu, cách giải thích, từ nên và không nên dùng. | Mỗi quy tắc phải được Director xác nhận mới có hiệu lực. |
| **Quy tắc dựng** | Quy tắc về phụ đề, nhịp cắt, hình chèn, biểu đồ, âm thanh, chuyển cảnh. | Như trên. |

### 7.2 Một quy tắc gồm những gì

- **Nội dung quy tắc**, viết thành một câu làm được. Ví dụ: "Câu mở đầu nêu con số trước, giải thích sau."
- **Ví dụ trước và sau** lấy từ bản sửa thật.
- **Căn cứ:** những lần sửa nào dẫn tới quy tắc này.
- **Phạm vi:** *lâu dài* (áp cho mọi video) hay *riêng một loại* (ví dụ chỉ video tin tức). Yêu cầu riêng cho một video **không bao giờ** thành quy tắc.
- **Trạng thái:** `ĐỀ XUẤT` → `ĐÃ XÁC NHẬN` hoặc `TỪ CHỐI`; sau này có thể `NGỪNG ÁP DỤNG`.

### 7.3 Cách học

1. Agent E đọc các lần sửa trong tuần và **gom những lần sửa giống nhau**. Một ý sửa xuất hiện từ 2 lần trở lên mới đủ để đề xuất thành quy tắc.
2. Agent E gửi Director tối đa **5 quy tắc mỗi tuần**, kèm ví dụ trước và sau. Director bấm *Xác nhận*, *Từ chối* hoặc *Sửa lại câu chữ*.
3. Chỉ Director đổi được trạng thái quy tắc. Ràng buộc này phải nằm trong mã nguồn và phân quyền, như Approval Engine, chứ không chỉ dặn trong câu lệnh cho AI.
4. Agent B và C đọc **quy tắc đã xác nhận** mỗi lần làm việc. Nếu hai quy tắc mâu thuẫn, quy tắc mới hơn được ưu tiên và Agent E báo để Director dọn.
5. Mỗi tháng Agent E đề xuất gộp hoặc bỏ các quy tắc trùng, không còn đúng. Kho quy tắc nên gọn, khoảng dưới 40 quy tắc mỗi loại, để AI đọc được hết mỗi lần làm việc.

### 7.4 Học phong cách dựng

Học dựng khó hơn học viết, vì phải đo được thì mới học được:
- **Nếu hệ thống tự dựng (FFmpeg):** có thể đo độ dài trung bình mỗi cảnh, số lần chèn hình mỗi phút, cỡ và vị trí phụ đề, âm lượng nhạc nền. So sánh video được duyệt ngay với video bị yêu cầu sửa để tìm khác biệt.
- **Nếu Director dựng bằng phần mềm khác (CapCut, Premiere...) ❓:** AI chỉ học được từ thành phẩm và ghi chú, trừ khi phần mềm xuất được tệp dự án. Cần chốt phần mềm trước khi thiết kế phần này.
- Bước đầu tiên dù chọn cách nào: **viết bộ tiêu chuẩn dựng TDC** thành văn bản (font, cỡ chữ, màu, vị trí phụ đề, logo, nhạc, khung biểu đồ). Quy tắc học được sau này là phần bổ sung cho bộ tiêu chuẩn này.

---

## 8. Nguồn dữ liệu thị trường ban đầu

| Nguồn | Dùng cho | Lưu ý |
|---|---|---|
| ICO (Tổ chức Cà phê Quốc tế) | Báo cáo thị trường hằng tháng, giá chỉ báo | Công khai |
| USDA FAS | Báo cáo cung cầu cà phê thế giới (2 kỳ mỗi năm) | Công khai |
| CONAB (Brazil) | Ước tính vụ mùa Brazil | Công khai, tiếng Bồ Đào Nha |
| Hải quan Việt Nam, Cục Thống kê | Xuất khẩu cà phê Việt Nam | Công khai |
| ICE Futures | Giá Arabica (New York) và Robusta (London) | **Giá thời gian thực cần giấy phép.** Dùng giá đóng cửa có độ trễ hoặc qua nguồn được phép trích. Cần kiểm tra điều khoản trước khi dùng |
| MXV | Giá và quy định giao dịch tại Việt Nam | Công khai |
| Reuters, Bloomberg | Tin tức | **Phần lớn cần trả phí.** Chỉ tóm tắt bằng lời của mình và dẫn nguồn, không chép nguyên văn |

Mỗi nguồn phải được kiểm tra khả năng truy cập và điều khoản sử dụng trước khi đưa vào danh sách chính thức, theo yêu cầu của Financial Intelligence Center.

> Thiết kế chi tiết Agent A và kết quả kiểm tra điều khoản từng nguồn: [prd-market-data-agent.md](../03-product-requirements/prd-market-data-agent.md), [ADR-0010](../../decisions/0010-market-data-agent.md).

---

## 9. Khả năng tự động hóa trong 1–2 tháng

Đánh giá thực tế, không phải cam kết:

| Khâu | Mức tự động sau 2 tháng | Vì sao |
|---|---|---|
| Thu thập số liệu từ nguồn có cấu trúc (bảng, báo cáo định kỳ) | **Cao** | Nguồn ổn định, kiểm tra được |
| Xác minh tin tức | **Trung bình** | Đối chiếu nhiều nguồn được, nhưng tin trái chiều vẫn cần người đọc |
| Đề xuất ý tưởng | **Cao**, Director vẫn chọn | Đã chạy; thêm số liệu làm căn cứ là được |
| Viết kịch bản | **Trung bình đến cao** | Phụ thuộc vào kho quy tắc. Mục tiêu hợp lý: Director chỉ sửa nhẹ khoảng một nửa số kịch bản |
| Dựng video từ cảnh quay người thật | **Trung bình** | Cắt bỏ đoạn hỏng, chọn hình chèn hợp ý vẫn khó; cần bộ tiêu chuẩn dựng trước |
| Kiểm duyệt kỹ thuật | **Cao** | Đo được |
| Kiểm duyệt nội dung và tuân thủ | **Trung bình** | AI phát hiện được câu vi phạm danh sách cấm; câu "lấp lửng" vẫn cần Director |
| Phát hành | **Không tự động** ở giai đoạn này | Theo [ADR-0002](../../decisions/0002-media-department-pilot-scope.md) |
| Thu số liệu hiệu quả | **Thấp đến trung bình** | Phụ thuộc quyền truy cập API TikTok/YouTube. Có thể phải xuất tay hằng tuần |
| Học phong cách | **Trung bình** | Cần đủ số lần sửa. Với 7 kịch bản mỗi tuần, sau 4 tuần có khoảng 28 kịch bản, đủ để rút những quy tắc đầu tiên |

Thước đo đề xuất: **số phút Director phải bỏ ra mỗi tuần** cho khâu kịch bản và khâu dựng, cùng **tỷ lệ kịch bản được duyệt ngay lần đầu**. Đo từ tuần 1 để có mốc so sánh.

---

## 10. Lộ trình 8 tuần (đề xuất)

| Tuần | Việc | Kết quả nghiệm thu |
|---|---|---|
| 1–2 | Director gửi 15–30 video mẫu (cả tốt và chưa đạt) cùng kịch bản nếu có. Viết bộ tiêu chuẩn dựng TDC. Bắt đầu lưu bản trước và sau của mỗi lần sửa. Chốt danh sách nguồn dữ liệu và danh sách câu cấm. | Có bộ tiêu chuẩn dựng bản 1; mỗi lần sửa đều có bản trước và sau |
| 3–4 | Agent A chạy với 3–4 nguồn đầu tiên. Ý tưởng tuần có số liệu căn cứ. Đo mốc thời gian Director bỏ ra. | Mọi con số trong kịch bản có nguồn từ kho đã xác minh |
| 5–6 | Agent E đề xuất những quy tắc đầu tiên. Agent D kiểm tra nội dung theo danh sách câu cấm. | Có ít nhất 10 quy tắc đã được Director xác nhận |
| 7–8 | Chạy gần tự động. So sánh với mốc tuần 3–4. Thu số liệu hiệu quả, dù xuất tay. | Tỷ lệ duyệt ngay lần đầu và thời gian Director bỏ ra cải thiện so với mốc |

Con số 15–30 video mẫu là mục tiêu thử nghiệm, **không bảo đảm** AI hiểu hết phong cách.

---

## 11. Điểm chờ Director chốt

| # | Câu hỏi | Hiện trạng trong dự án | Đề xuất của ChatGPT |
|---|---|---|---|
| 1 | ~~Người xem chính là ai?~~ | ✅ **Đã chốt 2026-12-12: lãnh đạo, quản lý doanh nghiệp.** Phái sinh nói dưới góc quản trị rủi ro giá (mục 1) | Chưa nói |
| 2 | ~~Chủ đề: chỉ cà phê và nguyên liệu công nghiệp, hay rộng như hiện nay?~~ | ✅ **Đã chốt 2026-12-12: chỉ cà phê và nguyên liệu công nghiệp.** Sau mở rộng ra 4 nhóm phái sinh (mục 1) | 5 nhóm nội dung: Kiến thức thị trường / Tin tức / Cung cầu / Kiến thức giao dịch (đã đổi thành phòng ngừa rủi ro) / Góc nhìn |
| 3 | ~~Ngoài cà phê, nhóm nguyên liệu công nghiệp làm những mặt hàng nào trước?~~ | ✅ **Đã chốt 2026-12-12 (ADR-0010): tạm thời chỉ cà phê.** Mặt hàng khác có trong cấu hình nhưng tắt | Chưa nói cụ thể |
| 4 | ~~Ngày và số ý tưởng mỗi tuần~~ | ✅ Giữ 7 gợi ý, 20:00 thứ Bảy (ADR-0008, ADR-0011) | 8–10 ý tưởng, thứ Hai |
| 5 | ~~Số video mỗi tuần~~ | ✅ 7 (1 mỗi ngày) | Chưa chốt |
| 6 | ~~Phần mềm dựng~~ | ✅ **Đã chốt 2026-12-13 (ADR-0012): hệ thống tự dựng**, Director quay điện thoại nhiều đoạn | Chưa chốt |
| 7 | Có video và kịch bản mẫu chưa, ở đâu? | Thư mục `VIDEO/Video mẫu/` | 15–30 video |
| 8 | Phong cách thương hiệu (giọng, hình ảnh, màu) | Lời nói đời thường, ít học thuật | Chưa chốt |
| 9 | ~~Ai viết danh sách câu cấm và câu lưu ý cuối video?~~ | ✅ **Director chốt 2026-12-13 (ADR-0013):** 35 câu cấm, 16 câu cần người xem, câu lưu ý chữ ở 4 giây cuối | Chưa nói |
| 10 | ~~Giữ 8 bộ phận và 5 Agent như mục 3 và 5, hay tinh gọn hơn nữa?~~ | ✅ **Đã chốt 2026-12-13: giữ 8 bộ phận, 5 Agent** (ADR-0009) | 8 bộ phận |

Khi Director chốt từng điểm, cập nhật ADR-0009 và các ADR liên quan (0005, 0008).
