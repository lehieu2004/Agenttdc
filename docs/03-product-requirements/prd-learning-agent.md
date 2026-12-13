# PRD — Agent Học hỏi (Agent E)

**Phiên bản:** 0.1 (dự thảo)
**Trạng thái:** **Director duyệt toàn bộ thiết kế** (2026-12-13). Mã đã viết, đạt 11 tiêu chí đo bằng bài kiểm tra; chờ dữ liệu thật để nghiệm thu chạy thật (mục 10.2).
**Ngày:** 2026-12-13
**Quyết định đi kèm:** [ADR-0014](../../decisions/0014-learning-agent.md)
**Căn cứ:** [Thiết kế Phòng Marketing](../02-organization/marketing-department-design.md) mục 3, 5, 6, 7, 9, 10; ADR-0009, 0011, 0012, 0013
**Liên quan:** [Sổ tay biên tập](../06-content/so-tay-bien-tap.md) mục 15; [Bộ tiêu chuẩn dựng](../06-content/tieu-chuan-dung-tdc.md) mục 11–13; [PRD Agent D](prd-qc-agent.md) mục 6.2

> **Quy ước:** ✅ đã có trong hệ thống · 🟡 có một phần · ❌ chưa có · ❓ chờ Director chốt.
> Mọi thứ không có ✅ là **thiết kế dự kiến**.

---

## 1. Agent E làm gì, trong một câu

Mỗi tuần, Agent E đọc lại những gì Director đã sửa, đã chê, đã khen (qua số liệu xem), rồi **đề xuất** tối đa 5 quy tắc viết và quy tắc dựng, kèm ví dụ trước–sau lấy từ bản sửa thật. **Chỉ Director** biến một đề xuất thành quy tắc có hiệu lực. Agent B và Agent C đọc quy tắc đã xác nhận mỗi lần làm việc.

Agent E gồm 3 bộ phận chức năng (mục 3 tài liệu Phòng Marketing):

| # | Bộ phận | Trong Agent E làm gì | Đề xuất làm khi nào |
|---|---|---|---|
| 8 | Học hỏi và cải tiến | Gom lần sửa giống nhau → đề xuất quy tắc; dọn quy tắc hằng tháng | **Bản 1** (phần chính) |
| 7 | Phân tích hiệu quả | Nhận số liệu xem của từng video, so với tuần trước, tìm chủ đề và cách mở đầu hiệu quả | **Bản 1**, nhưng chỉ có số khi Director bắt đầu đăng video ❓ |
| 2 | Nghiên cứu truyền thông | Ghi chép cách làm của kênh khác (học phương pháp, không chép nội dung) | **Bản 1** (Director chốt 13/12) |

---

## 2. Hiện trạng dữ liệu (kiểm tra trên cơ sở dữ liệu thật, 2026-12-13)

| Nguồn học | Nơi lưu | Đã có thật? |
|---|---|---|
| Bản trước–sau khi Director bấm "Cần sửa" kịch bản | `script_reviews` + `script_versions`, ghép bằng `script_history.history()` | 🟡 Cách lưu có từ 12/12. Hiện có **4 quyết định** (3 Duyệt, **1 Cần sửa**) và **1 phiên bản** kịch bản. Lần "Cần sửa" duy nhất (12/12) xảy ra **trước** khi có bảng phiên bản, nên **chưa có cặp trước–sau nào dùng được** |
| Director sửa trên Google Sheet | `script_versions` (nguồn `DIRECTOR_SHEET`) | 🟡 Mã có, lịch sửa mỗi giờ chỉ bắt đầu gọi từ 14/12. **0 lần** |
| Bản nháp Director gửi và bản AI chuốt | `content_inputs` + trường `draft_input_ids` | 🟡 Mã có. **0 bản nháp** |
| Thông số dựng từng video, video duyệt ngay hay bị sửa | `video_edit_runs` + `approval_history` | 🟡 Mã có. **0 video** (chờ cảnh quay thật) |
| Phiếu kiểm tra của Agent D | `qc_reports` | 🟡 Mã có. **0 phiếu** |
| Số liệu xem TikTok / YouTube | — | ❌ Chưa có cách lấy, chưa có video nào được đăng từ hệ thống |
| Ghi chép kênh khác | `VIDEO/Video mẫu/` | ❌ Thư mục có, chưa có ghi chép |

**Hệ quả:** Agent E có thể **xây xong** ngay, nhưng **nghiệm thu thật cần vài tuần dữ liệu**. Với 7 kịch bản mỗi tuần, nếu Director sửa khoảng một nửa thì sau 4 tuần (khoảng 10/01/2027) mới có khoảng 14 lần sửa, vừa đủ để thấy những ý sửa lặp lại đầu tiên. Quy tắc dựng còn chậm hơn vì phụ thuộc video thật.

---

## 3. Ba kho của bộ nhớ phong cách

### 3.1 Kho phản hồi gốc — **dùng lại, không sao chép**

Kho phản hồi gốc **đã tồn tại**, rải ở các bảng chỉ thêm của Agent B, C, D: `script_versions`, `script_reviews`, `content_inputs`, `video_edit_runs`, `qc_reports`, `approval_history`. Agent E **chỉ đọc** các bảng này và **không bao giờ sửa, xóa** chúng.

Agent E thêm một bảng mới, cũng chỉ thêm:

**`feedback_points` — "ý sửa"**: mỗi cặp trước–sau được tách thành từng ý sửa nhỏ. Một lần "Cần sửa" có thể có 3 ý: "mở đầu nêu số trước", "bỏ từ 'thanh khoản'", "rút ngắn đoạn kết".

| Trường | Nội dung |
|---|---|
| `id`, `created_at` | |
| `source_kind` | `CAN_SUA` / `SUA_TREN_SHEET` / `CHUOT_BAN_NHAP` / `VIDEO_CAN_SUA` / `VIDEO_DUYET_NGAY` / `PHIEU_D` |
| `source_ref` | Mã nguồn gốc (mã quyết định, mã phiên bản, mã phiếu) và mã băm bản trước, bản sau |
| `content_key` | Kịch bản ngày nào hoặc video nào (để biết hai ý sửa có đến từ **hai** bài khác nhau không) |
| `kind` | `DIEN_DAT` (viết) hoặc `DUNG` (dựng) |
| `topic` | Nhóm ý: mở đầu, từ ngữ, giải thích thuật ngữ, số liệu, độ dài, kết, nhịp cắt, phụ đề, chữ lớn, âm thanh... (danh sách cố định trong mã) |
| `before_text`, `after_text` | Đoạn trích ngắn đúng chỗ bị sửa (không chép cả bài) |
| `director_note` | Ghi chú của Director nếu có |
| `one_off` | AI đánh dấu "yêu cầu riêng cho bài này" (ví dụ "sửa tên công ty khách") — **không bao giờ** dùng làm căn cứ quy tắc |
| `extracted_by` | Mô hình đã tách + phiên bản cách tách |

Tách ý sửa dùng Claude (đọc hai bản, liệt kê chỗ khác nhau theo nghĩa). Kết quả là **ghi chép của AI**, không phải lời Director, nên luôn giữ đường dẫn về bản gốc để Director kiểm lại.

### 3.2 Kho quy tắc diễn đạt và 3.3 Kho quy tắc dựng — **một bảng, hai loại**

**`style_rules`** — mỗi dòng là một quy tắc:

| Trường | Nội dung |
|---|---|
| `id`, `code` | Mã dễ đọc: `DD-001` (diễn đạt), `DG-001` (dựng) |
| `kind` | `DIEN_DAT` / `DUNG` |
| `text` | Nội dung quy tắc, **một câu làm được**. Ví dụ: "Câu mở đầu nêu con số trước, giải thích sau." |
| `example_before`, `example_after` | Ví dụ trước và sau, trích từ ý sửa thật |
| `evidence_ids` | Danh sách `feedback_points` làm căn cứ |
| `scope` | `LAU_DAI` (mọi video) hoặc `RIENG_LOAI` + tên loại (ví dụ nhóm "Tài chính & hàng hóa", hoặc video tin tức) |
| `status` | `DE_XUAT` → `DA_XAC_NHAN` hoặc `TU_CHOI`; `DA_XAC_NHAN` → `NGUNG_AP_DUNG` |
| `replaces_id` | Quy tắc này gộp hoặc thay quy tắc nào (dùng khi dọn hằng tháng) |
| `proposed_week` | Tuần đề xuất (để đếm tối đa 5) |
| `created_by_id`, `created_at` | |

**`style_rule_events`** — lịch sử, **chỉ thêm**: mỗi lần đề xuất, xác nhận, từ chối, sửa câu chữ, ngừng áp dụng là một dòng (ai, lúc nào, trạng thái cũ → mới, câu chữ cũ → mới, lý do). Bảng `style_rules` chỉ được đổi qua một hàm duy nhất trong mã, và hàm đó luôn ghi kèm một dòng sự kiện.

**Quy tắc dựng đặc biệt:** Agent C là mã máy, không "đọc hiểu" câu chữ. Vì vậy một quy tắc dựng có thêm trường `standard_change` ghi rõ nếu nó đổi một con số trong bộ tiêu chuẩn (ví dụ "khoảng lặng tối đa 0,6 → 0,4 giây"). Xác nhận quy tắc **không tự đổi mã của Agent C**; nó tạo một việc "lên bản tiêu chuẩn mới" để Claude Code làm khi Director yêu cầu, như cách bộ tiêu chuẩn 1.1 ra đời. Quy tắc dựng không đổi con số (ví dụ "chữ lớn chỉ dùng cho con số") được ghi vào tiêu chuẩn mục 13 để Agent D đối chiếu và để Director đọc.

---

## 4. Cách học mỗi tuần

```text
Chủ nhật 21:00 (đề xuất ❓, sau đợt Agent B gửi 7 kịch bản lúc 18:00; KHÔNG đổi giờ lịch nào của Agent B)

1. Gom nguồn (mã, chỉ đọc)        history() của Agent B + video_edit_runs/qc_reports/approval_history
                                    trong 7 ngày qua, cái nào đã tách rồi thì bỏ qua
2. Tách ý sửa (Claude)              mỗi cặp → các ý sửa; đánh dấu "riêng cho bài này"
3. Ghi feedback_points (mã)         chỉ thêm
4. Gom ý giống nhau (Claude + mã)   Claude đề xuất nhóm; MÃ kiểm từng nhóm:
                                    ≥ 2 ý sửa, từ ≥ 2 kịch bản/video khác nhau, không ý nào "riêng cho bài này",
                                    chưa trùng quy tắc đang có
5. Viết đề xuất (Claude)            mỗi nhóm đạt → một câu quy tắc + ví dụ trước/sau thật + phạm vi
6. Ghi đề xuất (mã)                 trạng thái DE_XUAT; mã chặn quá 5 đề xuất mỗi tuần
7. Báo cáo tuần (mã)                trên Bảng điều khiển; Telegram gửi một tin báo kèm đường dẫn
```

Các điều "phải" ở bước 4 và 6 **nằm trong mã**, không nằm trong lời dặn Claude. Claude có đề xuất nhóm chỉ có một ví dụ thì mã vẫn bỏ.

Thêm một bước nhỏ khi có đề xuất mới: Agent E so câu chữ với các quy tắc đã xác nhận, nếu nghi mâu thuẫn thì ghi "có thể mâu thuẫn với DD-007" ngay trên thẻ đề xuất. Quy tắc mới hơn được ưu tiên (đã ghi ở sổ tay mục 15), nhưng Director là người quyết bỏ quy tắc cũ.

**Dọn hằng tháng** (Chủ nhật đầu tháng, chung lần chạy): Agent E đề xuất gộp quy tắc trùng, ngừng quy tắc không còn được dùng. Đây cũng chỉ là đề xuất; tính chung vào giới hạn 5 của tuần đó. Khi một loại quy tắc chạm 40 quy tắc đã xác nhận, báo cáo ghi rõ "kho sắp đầy, nên dọn".

---

## 5. Agent B và Agent C đọc quy tắc thế nào

- **Agent B (4 lịch viết kịch bản):** các lịch **đã** đọc sổ tay biên tập và nhắc mục "Quy tắc đã xác nhận" theo tên. Khi Director xác nhận, ngừng hoặc sửa câu chữ một quy tắc diễn đạt, **mã** viết lại mục 15 của sổ tay từ bảng `style_rules` (chỉ phần giữa hai dấu mốc cố định, phần khác của sổ tay không đụng) và tăng số phiên bản nhỏ của sổ tay. Như vậy **không phải sửa lịch nào, không đổi giờ chạy nào**.
  - Thêm lệnh chỉ đọc `style-rules` để các lịch hoặc người xem in danh sách quy tắc đang có hiệu lực.
  - `script_versions` đã ghi mã băm sổ tay (`handbook_sha256`), nên biết được kịch bản nào viết **sau** khi có quy tắc — dùng để đo quy tắc có hiệu quả không.
- **Agent C:** như mục 3.3. Quy tắc dựng đã xác nhận được ghi vào tiêu chuẩn dựng mục 13 (cũng bằng mã, giữa hai dấu mốc).
- **Agent D:** không đổi ở bản 1. Agent E đọc phiếu của D để báo Director khi D "báo quá tay" (mục Cần người xem mà Director vẫn duyệt ngay) hoặc "bỏ sót" (phiếu Đạt mà Director vẫn bấm Cần sửa). Chỉ Director sửa danh sách câu và ngưỡng.

---

## 6. Phân tích hiệu quả (bộ phận 7)

### 6.1 Hai loại thước đo

**Đo ngay được (từ hệ thống, không cần mạng xã hội)** — đây là thước đo chính của mục tiêu "Director bớt phải sửa":
- Tỷ lệ kịch bản được duyệt ngay lần đầu.
- Số lần "Cần sửa" trung bình mỗi kịch bản; số lần sửa trên Sheet.
- Mức sửa: phần trăm số chữ Director thay đổi giữa bản AI và bản Director (đo bằng mã).
- Với video: tỷ lệ duyệt ngay, số lần Cần sửa.
- Mốc so sánh: tuần đầu chạy thật (14–20/12). Đây cũng là tiêu chí "có số đo mốc" của Agent B.

Ghi chú: thời gian Director bỏ ra mỗi tuần (mục 9 tài liệu Phòng Marketing) **không đo chính xác được** bằng máy; dùng "mức sửa" và "số lần sửa" thay thế. Nếu Director muốn, có thể tự ghi số phút mỗi tuần vào một ô trên Bảng điều khiển.

**Số liệu xem trên TikTok / YouTube** — chỉ có khi video đã đăng:
- Lượt xem, thời gian xem trung bình, tỷ lệ xem hết, thích, bình luận, chia sẻ, người theo dõi mới.
- Bảng **`video_metrics`**, chỉ thêm: mỗi lần nhập là một bản chụp (nền tảng, đường dẫn bài đăng, ngày đăng, nối với kịch bản/video nào, ngày đo, các con số, nguồn nhập).
- Báo cáo so theo nhóm nội dung, theo kiểu câu mở đầu, theo thời lượng. Khi số video còn ít (dưới khoảng 20), báo cáo chỉ liệt kê, **không kết luận** "kiểu nào hiệu quả hơn".

### 6.2 Cách lấy số liệu xem ❓

| Cách | TikTok | YouTube | Điều khoản | Đề xuất |
|---|---|---|---|---|
| **A. Director tải tệp số liệu từ trang quản lý kênh** (TikTok Studio, YouTube Studio) mỗi tuần, thả vào thư mục `VIDEO/So lieu/`; mã đọc tệp | Được | Được | Dùng chính chức năng của nền tảng, an toàn | **Director chốt cho TikTok** (13/12) |
| **B. Cổng lấy dữ liệu chính thức của nền tảng** (YouTube Analytics; TikTok cho tài khoản doanh nghiệp) | Cần tài khoản doanh nghiệp và TikTok xét duyệt ứng dụng; số liệu có thể ít hơn trang quản lý | Director đăng nhập Google một lần để cho phép **chỉ đọc** số liệu kênh mình | Được phép, nhưng phải đăng ký và giữ khóa an toàn | **Director chốt cho YouTube** (13/12); kiểm điều khoản và quyền chỉ đọc khi làm |
| C. Chương trình tự đọc trang TikTok/YouTube | — | — | **Trái điều khoản**, dễ bị khóa | **Không làm** |

Danh sách cột chính xác của tệp tải về và quyền của cổng chính thức sẽ được **kiểm tra lại trên trang của nền tảng khi bắt tay làm**, không dựa vào trí nhớ.

---

## 7. Nghiên cứu truyền thông (bộ phận 2) ❓

**Director chốt làm ngay trong bản 1** (13/12). Vẫn không tự động theo dõi kênh khác (dễ vi phạm điều khoản nền tảng). Bản 1 gồm:
- Bảng **`channel_notes`** (chỉ thêm): kênh, đường dẫn, ngày xem, phần học (câu mở đầu / cách kể / nhịp dựng / cách trình bày), **nhận xét bằng lời của mình**. Mã chặn trích dẫn dài (quá 15 chữ liền) để giữ nguyên tắc "học phương pháp, không chép nội dung".
- Nguồn: Director gửi đường dẫn hoặc thả video vào `VIDEO/Video mẫu/`; Agent E xem và ghi chép. Không tự đi tìm kênh.
- Ghi chép chỉ là **gợi ý** trong báo cáo tuần, không tự thành căn cứ quy tắc (quy tắc chỉ rút từ lần sửa của chính Director).

Tách bộ phận 2 thành Agent riêng khi Director muốn theo dõi kênh khác hằng ngày (mục 5 tài liệu Phòng Marketing).

---

## 8. Báo cáo tuần (Chủ nhật tối)

Trên Bảng điều khiển, trang mới **"Học hỏi"**:
1. **Tuần này Director đã sửa gì:** số kịch bản, tỷ lệ duyệt ngay, mức sửa; so với tuần trước và với mốc.
2. **Quy tắc đề xuất (tối đa 5):** mỗi thẻ có câu quy tắc, ví dụ trước–sau, căn cứ (bấm để xem cặp trước–sau gốc), phạm vi, cảnh báo mâu thuẫn nếu có. Ba nút: **Xác nhận**, **Từ chối**, **Sửa câu chữ rồi xác nhận**. Có ô ghi lý do (không bắt buộc).
3. **Quy tắc đang có hiệu lực** (có nút **Ngừng áp dụng**) và lịch sử.
4. **Cặp trước–sau** của mọi lần sửa (việc ADR-0011 để lại cho Agent E).
5. **Hiệu quả video** (khi có số liệu).
6. **Agent D** báo quá tay / bỏ sót (khi có video).
7. Khi chưa đủ dữ liệu: ghi thẳng "Tuần này chưa có ý sửa nào lặp lại từ 2 lần, chưa đề xuất quy tắc."

**Telegram** (Director chốt 13/12): tin báo "Báo cáo học hỏi tuần đã có" kèm đường dẫn, và mỗi quy tắc đề xuất có nút **Xác nhận** / **Từ chối**. Nút chỉ nhận từ đúng tài khoản Telegram của Director và đi qua cùng hàm quyết định với Bảng điều khiển (một hệ thống quyết định, hai nơi bấm), như ADR-0007 với kịch bản. Sửa câu chữ, ngừng áp dụng và xem căn cứ đầy đủ làm trên Bảng điều khiển.

Quy tắc không phải sản phẩm đối ngoại, nên **không đi qua Approval Engine**; nhưng dùng **cùng kiểu kiểm soát**: chỉ vai trò Director đổi được trạng thái, chặn trong mã, ghi nhật ký, có bài kiểm tra tấn công.

---

## 9. Phân quyền

| Ai | Được | Không được |
|---|---|---|
| Agent E (vai trò mới `LEARNING_AGENT`, tài khoản `learning_agent`) | Đọc các bảng phản hồi gốc; ghi `feedback_points`, `channel_notes`; tạo quy tắc ở trạng thái **Đề xuất** (tối đa 5 mỗi tuần, đủ căn cứ); ghi lần chạy của mình | Xác nhận, từ chối, ngừng, sửa câu chữ quy tắc; sửa hay xóa bất kỳ dòng nào đã ghi; sửa sổ tay, tiêu chuẩn dựng, danh sách câu cấm; gửi nội dung ra ngoài; duyệt bất cứ thứ gì |
| Director | Mọi quyết định về quy tắc; nhập số liệu xem | — |
| Quản trị kỹ thuật, Agent A–D | Đọc quy tắc đã xác nhận | Đổi trạng thái quy tắc (kể cả quản trị kỹ thuật) |

Cách chặn, giống Approval Engine và bảng phiếu của Agent D:
- Hàm duy nhất đổi trạng thái quy tắc kiểm vai trò người gọi là Director; sai vai trò → từ chối và ghi `audit_logs`.
- `feedback_points`, `style_rule_events`, `video_metrics`, `channel_notes` chặn sửa, xóa ngay trong mã (như `script_versions`).
- `style_rules` chặn mọi thay đổi không đi qua hàm trên (kiểm trong mã: dòng đổi trạng thái phải có dòng sự kiện tương ứng do Director tạo).
- Đường `/api/learning/...`: Agent E chỉ có đường ghi đề xuất; đường quyết định chỉ mở cho Director.

---

## 10. Tiêu chí nghiệm thu (đo được)

### 10.1 Nghiệm thu bản xây dựng — đo ngay bằng bài kiểm tra tự động

| # | Tiêu chí | Cách đo |
|---|---|---|
| 1 | Agent E, quản trị kỹ thuật, Agent A–D thử xác nhận / từ chối / ngừng / sửa câu chữ quy tắc → **100% bị chặn** và có dòng nhật ký | Bài kiểm tra tấn công |
| 2 | Sửa hoặc xóa `feedback_points`, `style_rule_events`, `video_metrics`, `channel_notes` → bị chặn; Agent E không ghi được gì vào các bảng phản hồi gốc của B, C, D | Bài kiểm tra |
| 3 | Đề xuất có căn cứ từ **1** kịch bản (dù nhiều ý sửa) → bị từ chối; từ **2** kịch bản khác nhau → nhận; căn cứ có ý "riêng cho bài này" → bị từ chối | Bài kiểm tra |
| 4 | Đề xuất thứ 6 trong cùng tuần → bị từ chối | Bài kiểm tra |
| 5 | Bộ dữ liệu giả gồm 12 cặp trước–sau, trong đó có 3 kiểu sửa lặp lại và 4 yêu cầu riêng một bài → hệ thống đề xuất **đúng 3** quy tắc, **0** quy tắc từ yêu cầu riêng (Claude được thay bằng câu trả lời mẫu để bài kiểm tra ổn định) | Bài kiểm tra |
| 6 | Director xác nhận → quy tắc hiện trong sổ tay mục 15 (hoặc tiêu chuẩn mục 13) với đủ câu, ví dụ, phạm vi, ngày; ngừng áp dụng → biến mất khỏi mục đó; phần còn lại của sổ tay **không đổi một ký tự** | Bài kiểm tra so mã băm |
| 7 | Nhập tệp số liệu xem: dòng đúng được lưu, dòng trùng bỏ qua, dòng lỗi được liệt kê bằng tiếng Việt | Bài kiểm tra với tệp mẫu |
| 8 | Nút Xác nhận / Từ chối trên Telegram: từ tài khoản Telegram khác Director → bị bỏ qua, không đổi gì (như nút duyệt kịch bản); từ Director → đổi trạng thái đúng một lần, ghi kênh `telegram`; bấm lại lần hai không đổi gì | Bài kiểm tra |
| 9 | Ghi chép kênh khác có trích dẫn dài hơn 15 chữ liền → bị chặn | Bài kiểm tra |
| 10 | Trang "Học hỏi" hiện đủ 7 phần ở mục 8; nút quyết định chỉ hiện với Director | Xem tận mắt + bài kiểm tra đường `/api` |
| 11 | Toàn bộ bài kiểm tra của dự án đạt | Chạy bộ kiểm tra |

Đạt 11 tiêu chí này = **"Agent Học hỏi đã xây xong"**.

### 10.2 Nghiệm thu chạy thật — cần dữ liệu nhiều tuần

| # | Tiêu chí | Khi nào đo được |
|---|---|---|
| 12 | Báo cáo tuần chạy đúng giờ 4 Chủ nhật liên tiếp, kể cả tuần không đủ dữ liệu (khi đó ghi rõ "chưa đủ") | Từ Chủ nhật đầu tiên sau khi bật, khoảng 4 tuần |
| 13 | 100% ý sửa trong báo cáo bấm về được đúng cặp trước–sau gốc; Director kiểm ngẫu nhiên 10 ý sửa, ít nhất 8 ý tóm đúng điều mình đã sửa | Sau khi có ≥ 10 ý sửa (dự kiến khoảng tuần 2–4) |
| 14 | Có đề xuất quy tắc đầu tiên dựa trên lần sửa thật; ít nhất **một nửa** số đề xuất được Director xác nhận (nguyên văn hoặc sửa câu chữ) — nếu thấp hơn, Agent E đang đề xuất "rác" | Khoảng 4 tuần sau khi Agent B chạy thật (~10/01/2027) |
| 15 | Có **ít nhất 10 quy tắc** đã được Director xác nhận (mục 10 tài liệu Phòng Marketing, tuần 5–6) | Khoảng 6–8 tuần (~cuối tháng 1 – đầu tháng 2/2027) |
| 16 | Trong 4 tuần sau khi một quy tắc được xác nhận, kiểu sửa mà nó nhắm tới xuất hiện ít hơn 4 tuần trước đó | Từ tuần thứ 4 sau quy tắc đầu tiên |
| 17 | Tỷ lệ kịch bản duyệt ngay lần đầu và mức sửa **tốt hơn mốc** tuần 14–20/12 | Tuần 7–8 (~tháng 2/2027) |
| 18 | Quy tắc dựng: đề xuất đầu tiên dựa trên ≥ 2 video thật bị Cần sửa | Sau khi Agent C có video thật, không đoán trước được |
| 19 | Số liệu xem: 2 tuần nhập liên tiếp không lỗi | Sau khi Director bắt đầu đăng video |

Các con số 4 tuần, 6–8 tuần là **ước tính** dựa trên 7 kịch bản mỗi tuần và Director sửa khoảng một nửa; nếu Director ít sửa thì chậm hơn (và đó là tin tốt: AI đã viết gần đúng ý).

---

## 11. Thay đổi ở chỗ khác (chỗ nối)

| Chỗ | Thay đổi | Ảnh hưởng |
|---|---|---|
| `backend/app/db/models.py` | Thêm vai trò `LEARNING_AGENT`; thêm 5 bảng mới (mục 3, 6, 7) | Chỉ thêm, không đổi bảng cũ |
| `backend/app/db/seed.py` | Tài khoản `learning_agent`, Agent `learning_agent` "Agent Học hỏi (Agent E)", không quyền duyệt | Chỉ thêm |
| `backend/app/learning/` (mới) | Gom nguồn, tách ý sửa, gom nhóm, đề xuất, quyết định, ghi sổ tay, báo cáo, nhập số liệu | Mới |
| `backend/app/api/routes/learning.py` (mới), `main.py` | Đường `/api/learning/...` | Thêm một dòng nối |
| `backend/app/cli.py` | Lệnh `learning-run`, `style-rules` (chỉ đọc), `metrics-import` | Chỉ thêm |
| `docs/06-content/so-tay-bien-tap.md` mục 15, `tieu-chuan-dung-tdc.md` mục 13 | Thêm hai dấu mốc; phần giữa do mã viết khi Director quyết định | Các lịch của Agent B **không phải sửa** |
| `frontend/` | Trang "Học hỏi" | Thêm |
| Windows Task Scheduler (thư mục `TDC`) | Một tác vụ mới Chủ nhật 21:00 ❓ | **Không đổi** giờ lịch nào của Agent A, B |
| Agent B, C, D | **Không sửa mã** | — |

---

## 12. Rủi ro

| Rủi ro | Cách giảm |
|---|---|
| Quá ít dữ liệu, Agent E im lặng nhiều tuần | Báo cáo vẫn chạy, nói rõ "chưa đủ"; Director thấy được số ý sửa đang tích lũy |
| Claude tách ý sửa sai, quy tắc lệch ý Director | Mọi đề xuất kèm ví dụ thật và đường dẫn bản gốc; Director quyết; tiêu chí 13 đo độ đúng |
| Quy tắc chồng chất, mâu thuẫn, AI đọc không hết | Tối đa 5 mỗi tuần; dọn hằng tháng; báo khi gần 40 quy tắc mỗi loại |
| Biến một yêu cầu riêng thành quy tắc chung | Mã đòi căn cứ từ ≥ 2 bài khác nhau, loại ý "riêng cho bài này" |
| Kết luận "kiểu này hiệu quả" khi mới vài video | Dưới khoảng 20 video chỉ liệt kê, không kết luận |
| Vi phạm điều khoản nền tảng khi lấy số liệu | Chỉ tải tệp thủ công hoặc cổng chính thức; không tự đọc trang |
| Viết lại sổ tay làm hỏng phần khác | Chỉ viết giữa hai dấu mốc; bài kiểm tra so mã băm phần còn lại |

---

## 13. Điểm chờ Director chốt

| # | Câu hỏi | Đề xuất |
|---|---|---|
| 1 | Xác nhận quy tắc ở đâu? | Chỉ trên Bảng điều khiển; Telegram chỉ báo kèm đường dẫn |
| 2 | Lấy số liệu xem TikTok/YouTube thế nào? | Director tải tệp từ trang quản lý kênh mỗi tuần (cách A); YouTube qua cổng chính thức làm sau |
| 3 | Làm bộ phận 2 "Nghiên cứu truyền thông" ngay hay để sau? | Để sau; bản 1 chỉ chuẩn bị chỗ ghi chép |
| 4 | Giờ báo cáo tuần | Chủ nhật 21:00 (sau đợt 7 kịch bản lúc 18:00) |
| 5 | Quy tắc đã xác nhận do mã tự ghi vào sổ tay mục 15 và tiêu chuẩn mục 13 | Đồng ý — để không phải sửa các lịch của Agent B |

### Director đã chốt (2026-12-13)

| # | Câu hỏi | Trả lời |
|---|---|---|
| 1 | Nơi xác nhận quy tắc | **Cả Telegram.** Tin báo tuần trên Telegram có nút **Xác nhận** / **Từ chối** cho từng quy tắc, giống cách duyệt kịch bản (ADR-0007): nút chỉ nhận từ đúng tài khoản Telegram của Director, đi qua cùng hàm quyết định trong mã, ghi kênh `telegram`. "Sửa câu chữ" và "Ngừng áp dụng" vẫn làm trên Bảng điều khiển. Bảng điều khiển vẫn là nơi lưu và xem đầy đủ |
| 2 | Số liệu xem | **YouTube lấy tự động qua cổng chính thức** (Director đăng nhập Google một lần, chỉ cho phép đọc số liệu kênh; khóa cất ngoài mã nguồn); **TikTok tải tệp tay** từ trang quản lý kênh mỗi tuần |
| 3 | Bộ phận 2 "Nghiên cứu truyền thông" | **Làm ngay** trong bản 1: bảng ghi chép, Agent E xem video mẫu và đường dẫn Director gửi rồi ghi chép bằng lời của mình; vẫn không tự đi theo dõi kênh khác, không chép nội dung |
| 4 | Giờ báo cáo | **21:00 Chủ nhật** |
| 5 | Mã tự ghi quy tắc vào sổ tay mục 15 và tiêu chuẩn mục 13 | **Đồng ý** (Director duyệt toàn bộ thiết kế 13/12) |
