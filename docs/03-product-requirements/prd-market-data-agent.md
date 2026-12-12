# PRD — Agent Dữ liệu thị trường (Agent A)

**Phiên bản:** 0.1
**Trạng thái:** **Đã chốt** ngày 2026-12-12 (Director đồng ý toàn bộ đề xuất ở mục 9). Phần lõi đã triển khai, xem mục 11.
**Ngày:** 2026-12-12
**Quyết định đi kèm:** [ADR-0010](../../decisions/0010-market-data-agent.md)
**Liên quan:** [marketing-department-design.md](../02-organization/marketing-department-design.md) (mục 1, 5, 8, 9, 10), [ADR-0009](../../decisions/0009-marketing-department-structure.md), [organization-design.md](../02-organization/organization-design.md) (mục 4 Financial Intelligence Center), [data-architecture.md](../05-data-architecture/data-architecture.md)

> **Quy ước:** ✅ đã kiểm tra trên web ngày 2026-12-12 · ⚠️ kiểm tra được một phần · ❌ chưa kiểm tra được · ❓ chờ Director chốt.
> Mục 1–10 là thiết kế. Phần nào đã có mã nguồn ghi ở mục 11.

---

## 1. Agent A là gì

Agent A phụ trách **bộ phận 1 "Nghiên cứu thị trường hàng hóa"** của khối Marketing, và là **Agent đầu tiên của Financial Intelligence Center** (bộ phận dùng chung toàn hệ thống). Nó gộp vai trò của hai Agent dự kiến trong `organization-design.md` mục 4: *Commodity Intelligence Agent* (thu số liệu hàng hóa) và *News Verification Agent* (xác minh, chống trùng), nhưng chỉ cho phạm vi hàng hóa giai đoạn đầu.

Agent A làm 3 việc:
1. **Thu thập** số liệu từ danh sách nguồn đã được Director chốt.
2. **Xác minh và lưu** vào kho số liệu theo 3 tầng RAW → VERIFIED → APPROVED.
3. **Viết bản tin thị trường tuần** gửi Director (nội bộ).

Agent A **không** viết kịch bản, không viết nội dung đối ngoại, không tự duyệt. Agent Biên tập nội dung (Agent B) là bên dùng kho số liệu.

**Vì sao cần ngay:** hiện các lịch viết kịch bản trong ứng dụng Claude tự tìm số liệu trên web mỗi lần chạy. Không có chỗ lưu, không biết con số lấy từ đâu, ngày nào, đã ai kiểm tra chưa. Agent A thay việc đó bằng một kho có nguồn và ngày cho từng con số.

---

## 2. Phạm vi giai đoạn đầu

### 2.1 Mặt hàng

Danh mục nhóm **"Nguyên liệu công nghiệp"** trên trang MXV ([mxv.com.vn/vi/san-pham/nlcn](https://mxv.com.vn/vi/san-pham/nlcn), ✅ đọc ngày 2026-12-12) gồm 9 mặt hàng:

| Mặt hàng | Mã MXV | Sàn liên thông | Loại | Độ lớn hợp đồng | Giai đoạn đầu |
|---|---|---|---|---|---|
| Cà phê Arabica | KCE | ICE US | Kỳ hạn + quyền chọn | 37.500 pound | **Trọng tâm** |
| Cà phê Robusta | LRC | ICE EU | Kỳ hạn | 10 tấn | **Trọng tâm** |
| Ca cao | CCE | ICE US | Kỳ hạn | 10 tấn | ❓ |
| Đường 11 (đường thô) | SBE | ICE US | Kỳ hạn + quyền chọn | 112.000 pound | ❓ |
| Đường trắng | QW | ICE EU | Kỳ hạn | 50 tấn | ❓ |
| Bông | CTE | ICE US | Kỳ hạn | 50.000 pound | ❓ |
| Cao su RSS3 | TRU | OSE (Osaka) | Kỳ hạn | 5 tấn | ❓ |
| Cao su TSR20 | ZFT | SGX (Singapore) | Kỳ hạn | 5 tấn | ❓ |
| Dầu cọ thô | MPO | Bursa Malaysia | Kỳ hạn | 25 tấn | ❓ |

Ghi chú khi kiểm tra:
- Trang MXV không ghi rõ đây là danh sách đầy đủ. Bảng giá trang chủ có thêm "Quặng sắt 62% Fe" (SGX) nhưng trang nhóm nguyên liệu công nghiệp không liệt kê, nên chưa rõ thuộc nhóm nào.
- Giá trên trang vào ngày kiểm tra vẫn ghi "phiên 01/12/2026", trong khi trang dữ liệu ghi phiên gần nhất 12/12/2026. Cần kiểm tra lại độ cập nhật trước khi dùng làm nguồn tự động.

**Đề xuất mặt hàng đi cùng cà phê (Director chốt, ❓):**
- **Cao su (RSS3, TSR20)** là ứng viên số 1: Việt Nam xuất khẩu nhiều, Hải quan có số liệu theo kỳ, người xem là doanh nghiệp trong nước thấy liên quan ngay.
- **Đường** hoặc **ca cao** là ứng viên số 2: cùng sàn ICE với cà phê, nên cách lấy giá giống cà phê, gần như không thêm việc.
- Đề nghị giai đoạn đầu **không quá 2 mặt hàng ngoài cà phê**, để kịp kiểm tra chất lượng số liệu.

### 2.2 Mỗi mặt hàng là một dòng cấu hình

Không viết code riêng cho từng mặt hàng. Mỗi mặt hàng là một dòng trong bảng `commodities`, nạp từ tệp cấu hình có quản lý phiên bản `backend/app/market/config/commodities.json`:

| Trường | Ví dụ (Robusta) | Ý nghĩa |
|---|---|---|
| `code` | `ROBUSTA` | Mã nội bộ, không đổi |
| `name_vi` | Cà phê Robusta | Tên hiển thị |
| `group` | `INDUSTRIAL_MATERIALS` | Nhóm theo MXV: `AGRICULTURE`, `INDUSTRIAL_MATERIALS`, `METALS`, `ENERGY` (4 nhóm phái sinh) |
| `exchange` | `ICE_EU` | Sàn gốc |
| `exchange_symbol` | `RC` | Mã hợp đồng ở sàn gốc ❌ (chưa kiểm tra trên trang ICE, cần xác nhận) |
| `mxv_symbol` | `LRC` | Mã tại MXV ✅ |
| `unit`, `currency` | `tấn`, `USD` | Đơn vị giá |
| `sources` | `[MXV_PRICE, ICO, USDA_FAS, VN_CUSTOMS]` | Nguồn dùng cho mặt hàng này |
| `metrics` | `[settlement_price, export_volume, production_estimate, ...]` | Loại số liệu theo dõi |
| `is_active` | `true` | Bật/tắt theo dõi |

Mở rộng ra 4 nhóm phái sinh = thêm dòng và bật `is_active`. Nếu mặt hàng mới cần một nguồn chưa có (ví dụ EIA cho năng lượng) thì chỉ viết thêm **bộ đọc nguồn**, không sửa phần lưu trữ, xác minh hay bản tin.

---

## 3. Nguồn số liệu

### 3.1 Danh sách nguồn ban đầu (kiểm tra trên web ngày 2026-12-12)

| Nguồn | Lấy gì | Cách lấy | Tần suất | Điều khoản và giới hạn | Mức kiểm tra |
|---|---|---|---|---|---|
| **MXV** (Sở Giao dịch Hàng hóa Việt Nam) | Giá thanh toán cuối phiên của 9 mặt hàng; MXV-Index; khối lượng, vị thế mở; bản tin thị trường hằng ngày | Trang dữ liệu [mxv.com.vn/vi/du-lieu-giao-dich](https://mxv.com.vn/vi/du-lieu-giao-dich) có bảng lịch sử 260 phiên và **nút tải CSV**; bảng giá trên trang chủ | Mỗi phiên | **Không tìm thấy trang điều khoản sử dụng hay quy định tái sử dụng dữ liệu.** Chân trang chỉ ghi bản quyền MXV. Giá MXV là giá của sàn ICE/OSE/SGX/Bursa được liên thông, nên quyền đăng lại giá trong video có thể vẫn phụ thuộc giấy phép của sàn gốc. ✅ **2026-12-12: Director xác nhận MXV đồng ý cho dùng toàn bộ số liệu**, cả nội bộ lẫn trong video, ghi nguồn "MXV". | ✅ |
| **ICO** (Tổ chức Cà phê Quốc tế) | Giá chỉ báo tổng hợp I-CIP hằng ngày; Báo cáo thị trường cà phê hằng tháng | I-CIP: tệp PDF trên ico.org, cập nhật mỗi ngày trước 10:00 giờ GMT. Báo cáo tháng: PDF miễn phí ([trang thông tin thị trường công khai](https://ico.org/resources/public-market-information/)) | Ngày (giá), tháng (báo cáo) | Báo cáo tháng ICO ghi là miễn phí. Bản Excel và chuỗi giá ngày đầy đủ là **gói trả phí** (gói giá ngày £1.300/năm theo [bảng giá ICO](https://ico.org/shop/)). **Không tìm thấy trang điều khoản tái sử dụng** (đường dẫn điều khoản trả về lỗi 404). Đề xuất: chỉ trích con số kèm dẫn nguồn, không đăng lại nguyên tệp. | ⚠️ |
| **USDA FAS** (Bộ Nông nghiệp Mỹ) | Báo cáo "Coffee: World Markets and Trade" (sản lượng, tiêu thụ, tồn kho, xuất khẩu theo nước); cơ sở dữ liệu PSD | Báo cáo PDF hai kỳ mỗi năm (tháng 6 và tháng 12). Dữ liệu PSD có giao diện lập trình (API) cấp khóa qua api.data.gov, gửi khóa trong phần đầu yêu cầu | 2 kỳ/năm (cà phê); PSD cập nhật theo kỳ báo cáo | Tài liệu của chính phủ Mỹ nói chung không có bản quyền tại Mỹ, nhưng **chưa đọc được điều khoản riêng của PSD** (trang apps.fas.usda.gov không truy cập được từ công cụ kiểm tra). Khóa API là bí mật, phải để trong `.env`. | ⚠️ |
| **CONAB** (Brazil) | Ước tính vụ cà phê Brazil (Arabica, Conilon) | Bản tin PDF tiếng Bồ Đào Nha; có trang **chuỗi số liệu lịch sử** cho cà phê | 4 kỳ mỗi vụ: vụ 2026 công bố 05/02, 21/05, 24/09/2026 và 07/01/2027 | Nội dung trang gov.br/conab theo giấy phép **CC BY-ND 3.0** (ghi công, không làm tác phẩm phái sinh). Trích con số có dẫn nguồn được; không chỉnh sửa rồi đăng lại biểu đồ hay bảng của CONAB. | ✅ |
| **Hải quan Việt Nam** | Xuất khẩu cà phê, cao su… theo lượng và trị giá | Tệp PDF sơ bộ theo **kỳ nửa tháng** (biểu 013.K/BCB-TC) trên files.customs.gov.vn, ví dụ [kỳ 1 tháng 2/2026](https://files.customs.gov.vn/CustomsCMS/TONG_CUC/2026/2/24/2026-t2k1-1x(vn-sb).pdf); số liệu tháng | 2 kỳ/tháng + tháng | Trang chủ customs.gov.vn dựng bằng JavaScript, công cụ không đọc được mục thống kê và điều khoản. Số liệu thống kê nhà nước công bố công khai; dẫn nguồn "Cục Hải quan". Đường dẫn tệp có quy luật theo ngày, nhưng **chưa xác nhận** có trang danh mục ổn định để tự động dò. | ⚠️ |
| **Cục Thống kê** (Bộ Tài chính) | Báo cáo kinh tế – xã hội tháng; số liệu xuất nhập khẩu các tháng | Bài và bảng trên nso.gov.vn, mục [Xuất nhập khẩu](https://www.nso.gov.vn/xuat-nhap-khau) | Tháng (họp báo khoảng đầu tháng sau) | Không đọc được trực tiếp (lỗi phân giải tên miền từ công cụ kiểm tra). Phần lớn trùng với số liệu Hải quan. | ❌ |
| **ICE Futures** | Giá Arabica (ICE US) và Robusta (ICE EU) tại sàn gốc | Gói báo cáo cuối ngày dạng CSV **bán theo thuê bao** trên [ICE Report Center](https://www.ice.com/report-center); phải ký thỏa thuận sử dụng dữ liệu | Ngày | **Không thấy gói miễn phí.** Giá thời gian thực và giá trễ đều cần giấy phép; đăng giá công khai (web, mạng xã hội, truyền hình) cần ICE Data chấp thuận. Phí cụ thể nằm trong các tệp PDF chưa đọc được. **Không lấy tự động từ trang ICE hay từ trang thứ ba (Yahoo…).** | ⚠️ |
| **Reuters, Bloomberg** | Tin tức thị trường | Không lấy tự động | — | Bloomberg cấm rõ việc dùng chương trình tự động thu thập, cấm dựng cơ sở dữ liệu từ nội dung và cấm phát hành lại ([điều khoản Bloomberg](https://www.bloomberg.com/notices/tos/), ✅). Điều khoản Reuters **không đọc được** (trang từ chối công cụ); trang của Thomson Reuters cho thấy giấy phép chỉ dùng cá nhân. Chỉ dùng khi Director hoặc người trong nhóm tự đọc và gửi đường dẫn: Agent tóm tắt bằng lời mình, dẫn nguồn, không chép nguyên văn, không lưu toàn văn. | ⚠️ |

### 3.2 Đề xuất 4 nguồn làm trước

| # | Nguồn | Vì sao | Điều kiện trước khi bật |
|---|---|---|---|
| 1 | **ICO** | Miễn phí, chuyên về cà phê, có giá chỉ báo hằng ngày và báo cáo tháng | Gửi email hỏi ICO về quyền trích dẫn con số trong video (giá chỉ báo là của ICO, không phải của sàn) |
| 2 | **USDA FAS** | Bức tranh cung cầu thế giới, dữ liệu có cấu trúc qua API, dùng lại được cho mặt hàng khác (đường, bông, ca cao…) khi mở rộng | Director tự đăng ký khóa API và tự điền vào `.env` |
| 3 | **Hải quan Việt Nam** | Số liệu xuất khẩu Việt Nam, sát người xem là doanh nghiệp trong nước; có cả cao su | Kiểm tra trên trình duyệt xem có trang danh mục tệp ổn định không |
| 4 | **MXV** | Nguồn giá duy nhất bằng tiếng Việt, phủ cả 9 mặt hàng, có tệp CSV | ✅ MXV đã đồng ý (2026-12-12). Còn lại: Director chạy lệnh mở nguồn `DUOC_DANG_CONG_KHAI`; kiểm tra độ cập nhật của trang |

Để sau: **CONAB** (đợt 2, bản tin tiếp theo 07/01/2027), **Cục Thống kê** (trùng Hải quan). Không làm: **ICE trực tiếp** (cần mua giấy phép), **Reuters/Bloomberg tự động**.

**Vấn đề lớn nhất cần Director quyết:** giá hợp đồng tương lai nói trong video lấy từ đâu. Có 3 cách:
- (a) Chỉ dùng giá chỉ báo ICO (miễn phí, nhưng là giá tổng hợp, không phải giá hợp đồng cụ thể).
- (b) Dùng giá MXV công bố, sau khi MXV xác nhận bằng văn bản là được phép.
- (c) Mua giấy phép đăng giá của ICE (có phí hằng năm, chưa xác định được mức phí).

---

## 4. Cách lưu và xác minh

### 4.1 Bảng dữ liệu đề xuất

Tên bảng khớp với nhóm "Financial Intelligence" trong `data-architecture.md` (`sources`, `news_items`, `report_citations`), có thêm tiền tố để không đụng bảng khác.

| Bảng | Chứa gì | Ghi chú |
|---|---|---|
| `commodities` | Cấu hình mặt hàng (mục 2.2) | Nạp từ tệp cấu hình |
| `market_sources` | Cấu hình nguồn: mã, tên, tên miền được phép, cách lấy, tần suất, **trạng thái điều khoản** (`CHUA_KIEM_TRA` / `DUOC_DUNG_NOI_BO` / `DUOC_DANG_CONG_KHAI` / `CAM`), ghi chú điều khoản, ngày kiểm tra | Chỉ Director đổi được trạng thái điều khoản |
| `market_raw_items` | Mỗi lần lấy một tài liệu: nguồn, đường dẫn, **thời gian công bố**, **thời gian thu thập**, mã băm SHA-256 nội dung, vị trí tệp gốc trong RustFS | **Chỉ thêm, không sửa, không xóa** (như `approval_history`) |
| `market_facts` | Một con số hoặc một sự kiện: mặt hàng, loại số liệu, giá trị, đơn vị, kỳ số liệu, **thời gian sự kiện**, nguồn, liên kết tới `market_raw_items`, trích đoạn gốc chứa con số, **trạng thái** | Chỉ chứa **dữ kiện** |
| `market_fact_events` | Lịch sử đổi trạng thái của từng dữ kiện: từ, sang, lý do, quy tắc nào hoặc ai đổi | Chỉ thêm |
| `market_insights` | **Nhận định** của Agent: nội dung, các dữ kiện làm căn cứ | Tách bảng riêng với dữ kiện |
| `market_bulletins` | Bản tin tuần: tuần, nội dung, danh sách dữ kiện trích dẫn | Gửi duyệt qua Approval Engine (mục 5) |

Ba mốc thời gian bắt buộc cho mỗi mục, đúng yêu cầu của Financial Intelligence Center:
- **Thời gian công bố** (`published_at`): nguồn đăng lúc nào.
- **Thời gian sự kiện** (`event_at` hoặc kỳ số liệu `period`): số liệu nói về lúc nào (ví dụ "xuất khẩu kỳ 1 tháng 11/2026", "vụ 2026/27").
- **Thời gian thu thập** (`collected_at`): hệ thống lấy về lúc nào.

Tất cả lưu theo giờ quốc tế (UTC), hiển thị theo giờ `Asia/Ho_Chi_Minh`.

### 4.2 Trạng thái của một dữ kiện

```text
RAW ──(qua đủ quy tắc)──> VERIFIED ──(nằm trong bản tin Director duyệt)──> APPROVED
 │                           │
 ├─> CONFLICT (lệch nguồn khác, chờ người xem)
 ├─> REJECTED (sai quy tắc)
 └─────────────────────────> SUPERSEDED (nguồn ra số mới cho cùng kỳ)
```

- Agent B **chỉ được trích** dữ kiện `VERIFIED` hoặc `APPROVED`.
- Không ai, kể cả Agent A, sửa giá trị của một dữ kiện đã lưu. Muốn sửa thì tạo dữ kiện mới và đánh dấu cái cũ `SUPERSEDED`.

### 4.3 Quy tắc xác minh (chạy bằng mã nguồn, không phải lời dặn trong câu lệnh)

Một dữ kiện chỉ lên `VERIFIED` khi đạt **tất cả**:
1. **Đúng nguồn:** đường dẫn thuộc tên miền nằm trong danh sách được phép của nguồn đó, và nguồn có trạng thái điều khoản khác `CAM` và `CHUA_KIEM_TRA`.
2. **Có trong tài liệu gốc:** trích đoạn chứa con số phải xuất hiện nguyên văn trong tệp gốc đã lưu. Nếu con số do AI đọc ra từ PDF, máy so lại với văn bản gốc. Không khớp thì giữ `RAW`.
3. **Hợp lý:** đúng đơn vị đã cấu hình; không lệch quá ngưỡng so với số liệu kỳ trước (ví dụ giá thanh toán đổi quá 15% trong một phiên thì giữ `RAW` chờ xem). Ngưỡng nằm trong cấu hình từng mặt hàng.
4. **Nguồn chính thức hay nguồn thứ cấp:**
   - Nguồn gốc của số liệu (ICO, USDA, CONAB, Hải quan, sàn qua MXV): đạt 1–3 là đủ.
   - Nguồn thứ cấp (báo chí nhắc lại số liệu): cần **khớp với nguồn gốc** hoặc **ít nhất 2 nguồn độc lập** cùng con số.
5. **Lệch nhau:** hai nguồn khác số cho cùng mặt hàng, cùng kỳ → cả hai sang `CONFLICT`, không trích được cho tới khi có người xem. Bản tin tuần liệt kê các mục `CONFLICT`.

### 4.4 Chống trùng

- **Số liệu:** khóa duy nhất = (nguồn, mặt hàng, loại số liệu, kỳ số liệu, lần công bố). Chạy lại cùng một ngày không tạo thêm dòng.
- **Tài liệu:** cùng mã băm nội dung thì không lưu lại.
- **Số liệu được điều chỉnh** (USDA, CONAB hay sửa ước tính kỳ trước): cùng khóa nhưng lần công bố mới hơn → bản cũ `SUPERSEDED`, giữ lịch sử để bản tin nói được "USDA hạ dự báo từ X xuống Y".
- **Tin cũ đăng lại:** nếu thời gian sự kiện cũ hơn thời gian công bố quá 7 ngày, đánh dấu "tin cũ", không đưa vào mục "tuần này có gì mới".

### 4.5 Tách dữ kiện và nhận định

- **Dữ kiện** (`market_facts`): điều đã xảy ra hoặc đã được nguồn công bố, có nguồn và ngày. Ví dụ: "Theo Hải quan, kỳ 1 tháng 11/2026 Việt Nam xuất khẩu X tấn cà phê."
- **Nhận định** (`market_insights`): cách TDC hiểu dữ kiện. Luôn ghi nhãn "Nhận định", luôn trỏ về các dữ kiện làm căn cứ, **không bao giờ có trạng thái VERIFIED**. Chỉ thành APPROVED khi nằm trong bản tin Director duyệt.
- Không có "dự báo giá" dưới dạng khẳng định. Dự báo của tổ chức (USDA, CONAB) được ghi là dữ kiện "USDA dự báo…", kèm nguồn.

---

## 5. Đầu ra

### 5.1 Kho số liệu đã xác minh cho Agent B

- Agent B đọc qua lệnh dòng lệnh, giống cách đang đọc `content-inputs` (ADR-0008). Ví dụ dự kiến:
  `python -m app.cli market-facts --commodity ROBUSTA --since 2026-12-01`
- Mỗi dòng trả về có: mã dữ kiện, con số, đơn vị, kỳ, nguồn, đường dẫn, ngày công bố, trạng thái, **câu dẫn nguồn soạn sẵn** (ví dụ "theo Cục Hải quan, số liệu sơ bộ kỳ 1 tháng 11/2026").
- Mỗi con số trong kịch bản ghi kèm mã dữ kiện, để Agent D (kiểm duyệt) đối chiếu được.
- Nguồn có trạng thái điều khoản chỉ `DUOC_DUNG_NOI_BO` thì lệnh trả về có cảnh báo "không đưa vào video".

### 5.2 Bản tin thị trường tuần

- **Khi nào:** thứ Sáu (giờ cụ thể ❓, đề xuất 17:00), trước lịch gợi ý ý tưởng 20:00 thứ Bảy để Agent B kịp dùng.
- **Gửi đâu:** Telegram (tin ngắn + đường dẫn) và Dashboard (bản đầy đủ). Dashboard là nơi duy nhất để duyệt.
- **Người đọc:** Director, với góc nhìn của lãnh đạo doanh nghiệp. Mỗi mục trả lời "chuyện này ảnh hưởng chi phí, giá bán, dòng tiền của doanh nghiệp thế nào".
- **Bố cục dự kiến:**
  1. Ba điều đáng chú ý nhất tuần (mỗi điều 2–3 câu).
  2. Giá: thay đổi trong tuần của từng mặt hàng đang theo dõi (chỉ từ nguồn được phép).
  3. Cung cầu: số liệu mới công bố trong tuần (USDA, CONAB, ICO, Hải quan).
  4. Lịch tuần tới: báo cáo nào sắp ra (ví dụ CONAB 07/01/2027).
  5. Góc quản trị rủi ro: doanh nghiệp mua hoặc bán nguyên liệu có thể cân nhắc gì (nói về **công cụ phòng ngừa**, không nói nên mua hay bán).
  6. Mục chưa thống nhất giữa các nguồn (`CONFLICT`).
  7. Gợi ý 3–5 chủ đề video có số liệu làm căn cứ (để Agent B tham khảo).
- **Phần dữ kiện và phần nhận định tách riêng, có nhãn.** Mọi con số có mã dữ kiện và nguồn.
- **Không có câu khuyến nghị mua bán.** Máy kiểm tra danh sách cụm từ cấm (ví dụ "nên mua", "nên bán", "chắc chắn tăng") trước khi gửi; danh sách do Director chốt (điểm mở số 9 của ADR-0009).
- Bản tin là **tài liệu nội bộ**. Được gửi vào Approval Engine với phạm vi `internal_market_bulletin`. Director duyệt thì các nhận định trong bản tin lên tầng APPROVED. Không duyệt thì bản tin vẫn đọc được, nhưng nhận định không thành tri thức chính thức.

---

## 6. Quyền hạn

| Được làm | Không được làm |
|---|---|
| Đọc các tên miền trong danh sách nguồn đã chốt | Truy cập tên miền ngoài danh sách (mã nguồn chặn) |
| Thêm `market_raw_items`, `market_facts` ở trạng thái RAW | Sửa hoặc xóa dữ liệu đã lưu |
| Chuyển RAW → VERIFIED / CONFLICT / REJECTED **chỉ qua bộ quy tắc trong mã nguồn** | Tự tay đặt VERIFIED cho một dữ kiện |
| Viết bản tin tuần, nộp vào Approval Engine (`IN_REVIEW`) | Tự duyệt, đổi `approval_status`, đăng hay gửi ra ngoài |
| Gửi Telegram cho Director qua bot sẵn có | Viết nội dung đối ngoại (kịch bản, bài đăng, tiêu đề video) |
| | Đổi trạng thái điều khoản của nguồn |
| | Đọc tệp `.env` hay bất kỳ tệp bí mật nào |
| | Vượt tường phí, đăng nhập thay người dùng, lấy tự động từ Reuters/Bloomberg/ICE |

Cách bảo đảm bằng kỹ thuật (không chỉ dặn trong câu lệnh):
- Tạo vai trò mới `market_data_agent` trong RBAC. Kiểm tra quyền ở tầng dịch vụ, từ chối thì ghi `audit_logs`, như Approval Engine hiện nay.
- Agent `market_data_agent` có `can_approve = false`. Bộ test tấn công (như `test_approval_bypass.py`) phải chứng minh Agent không duyệt được bản tin của chính mình.
- Bộ lấy dữ liệu chỉ gọi tên miền có trong `market_sources`; test chứng minh tên miền lạ bị từ chối.
- Khóa API (ví dụ USDA) do tiến trình backend nạp từ biến môi trường. Agent không nhận khóa qua câu lệnh, không ghi khóa vào nhật ký. Nếu có phần chạy trong ứng dụng Claude, thêm luật chặn đọc `.env` trong cấu hình quyền của phiên đó.
- Lấy dữ liệu nhẹ nhàng: tôn trọng `robots.txt`, giới hạn số lần gọi, ghi rõ tên chương trình chung chung (không chứa thông tin cá nhân).

---

## 7. Chạy ở đâu

| Cách | Ưu | Nhược |
|---|---|---|
| **(1) Trong backend** (Python, lịch chạy cố định, gọi Claude API khi cần đọc PDF hay viết bản tin) | Quy tắc xác minh, chống trùng, phân quyền nằm trong mã và **có test**; lưu thẳng vào PostgreSQL với ràng buộc; chạy cùng nền tảng đã có; đúng tinh thần CLAUDE.md (Claude API là phần suy luận khi chạy, Claude Code chỉ để phát triển) | Phải viết bộ đọc cho từng nguồn và sửa khi trang nguồn đổi giao diện; cần chỗ đặt lịch (Windows Task Scheduler hôm nay, n8n sau này); máy phải bật |
| **(2) Lịch trong ứng dụng Claude** (như các lịch kịch bản của Agent B hiện nay) | Làm nhanh, đọc được PDF và trang khó mà không cần viết bộ đọc | Mỗi lần chạy có thể làm khác nhau; khó chứng minh con số không bị đọc sai; quy tắc chỉ là lời dặn, không ép được bằng kỹ thuật; khó test; ứng dụng phải mở |
| **(3) Kết hợp** | Phần cần đúng tuyệt đối ở backend, phần cần viết hay dùng AI | Hai nơi cần trông |

**Đề xuất: (3) kết hợp, nghiêng về backend.**
- **Backend:** lấy dữ liệu, lưu tệp gốc, đọc số liệu, chạy quy tắc xác minh, chống trùng, cung cấp lệnh `market-facts` cho Agent B. Khi phải đọc PDF khó, backend gọi Claude API để đề xuất con số, nhưng con số chỉ lên VERIFIED sau khi máy so khớp với văn bản gốc (quy tắc 4.3.2).
- **Bản tin tuần:** backend soạn bằng Claude API từ các dữ kiện VERIFIED, kiểm tra cụm từ cấm, nộp Approval Engine, gửi Telegram. (Có thể chạy tạm bằng lịch trong ứng dụng Claude gọi lệnh backend, nếu Director muốn đồng bộ với các lịch hiện có; khi đó lịch chỉ gọi lệnh, không tự tìm số liệu.)
- **Lịch chạy:** dùng lệnh `python -m app.cli market-collect` đặt trong Windows Task Scheduler (vì n8n chưa dựng). Đề xuất: nguồn giá mỗi ngày làm việc lúc 07:30; nguồn báo cáo (ICO, USDA, Hải quan, CONAB) dò mỗi ngày một lần, chỉ lưu khi có tệp mới.

---

## 8. Tiêu chí nghiệm thu

### 8.1 Khi giao code (kiểm tra bằng test tự động)
1. Mọi dòng `market_facts` có đủ nguồn, đường dẫn, thời gian công bố, kỳ số liệu, thời gian thu thập, trạng thái: ràng buộc `NOT NULL` trong cơ sở dữ liệu, có test thử chèn thiếu trường thì bị từ chối.
2. Thêm một mặt hàng mới (ví dụ ca cao) chỉ bằng một dòng cấu hình, **không sửa mã**: có test nạp cấu hình mới và chạy thu thập thử bằng dữ liệu mẫu.
3. Chạy thu thập 2 lần liên tiếp trên cùng dữ liệu mẫu: lần 2 tạo **0** dòng mới.
4. Dữ liệu mẫu có số liệu điều chỉnh: bản cũ thành `SUPERSEDED`, bản mới `VERIFIED`, lịch sử còn đủ.
5. Hai nguồn lệch nhau trong dữ liệu mẫu: cả hai thành `CONFLICT`, lệnh `market-facts` không trả về.
6. Con số không có nguyên văn trong tài liệu gốc: giữ `RAW`.
7. Vai trò `market_data_agent` không duyệt được, không đổi được `approval_status`, không sửa được dữ kiện đã lưu, không gọi được tên miền ngoài danh sách: test tấn công đều bị chặn và có dòng `audit_logs`.
8. Không có khóa API hay mật khẩu trong mã nguồn (kiểm tra bằng tìm kiếm trong kho mã).
9. Toàn bộ test cũ vẫn đạt.

### 8.2 Khi chạy thật (đo trong 2 tuần liên tiếp, Director xem kết quả)
10. Với mỗi nguồn đã bật: **≥ 95%** số lần công bố được thu về trong vòng 24 giờ (Hải quan: 2 ngày làm việc).
11. Mỗi tuần Director hoặc Agent D lấy ngẫu nhiên **20 dữ kiện VERIFIED** đối chiếu tài liệu gốc: **0** sai về con số, đơn vị hoặc kỳ.
12. Bản tin tuần gửi đúng thứ Sáu trước giờ đã chốt, 2 tuần liên tiếp; 100% con số trong bản tin có mã dữ kiện và nguồn; dữ kiện và nhận định nằm ở hai phần riêng; 0 cụm từ cấm.
13. Theo lộ trình tuần 3–4 của marketing-department-design.md mục 10: 100% con số trong kịch bản của Agent B truy được về một dữ kiện VERIFIED.

---

## 9. Điểm chờ Director chốt

| # | Câu hỏi | Đề xuất |
|---|---|---|
| 1 | Ngoài cà phê, làm mặt hàng nguyên liệu công nghiệp nào trước? | ✅ **Chốt 2026-12-12: tạm thời chỉ cà phê.** Mặt hàng khác bật khi Director thông báo |
| 2 | Chọn những nguồn nào làm trước? | ICO, USDA FAS, Hải quan, MXV (mục 3.2) |
| 3 | Agent A chạy ở đâu? | Kết hợp, nghiêng về backend (mục 7) |
| 4 | Giá hợp đồng nói trong video lấy từ đâu? | ✅ **Chốt 2026-12-12: dùng giá MXV công bố, ghi nguồn "MXV"** (MXV đã đồng ý cho dùng toàn bộ số liệu) |
| 5 | Bản tin tuần gửi mấy giờ thứ Sáu, có cần đi qua Approval Engine không? | 17:00; có, phạm vi `internal_market_bulletin` |
| 6 | Ai liên hệ MXV, ICO để hỏi điều khoản; TDC có quan hệ thành viên với MXV không (ảnh hưởng quyền dùng dữ liệu)? | Director hoặc người được giao; Agent A soạn sẵn thư hỏi |
| 7 | Ai đăng ký khóa API USDA (api.data.gov)? | Director tự đăng ký và tự điền vào `.env` |

## 10. Những gì chưa kiểm tra được

Các mục sau cần kiểm tra bằng trình duyệt hoặc hỏi trực tiếp, trước khi bật nguồn tương ứng:
- ~~Điều khoản sử dụng dữ liệu của **MXV**~~: MXV đã đồng ý (2026-12-12). Nên lưu văn bản hoặc email đồng ý làm căn cứ.
- Điều khoản tái sử dụng của **ICO**.
- Điều khoản và cách dùng API **PSD** của USDA (trang không truy cập được từ công cụ kiểm tra).
- Mục thống kê và điều khoản của **customs.gov.vn**; trang **nso.gov.vn**.
- Mức phí và quy định đăng giá công khai của **ICE** (các tệp PDF chính sách không đọc được); mã hợp đồng gốc của Arabica và Robusta trên trang ICE.
- Điều khoản sử dụng của **Reuters**.

## 11. Hiện trạng triển khai (2026-12-12)

| Hạng mục | Trạng thái |
|---|---|
| Bảng dữ liệu, ràng buộc chỉ thêm, chống trùng | ✅ `backend/app/market/models.py` |
| Cấu hình mặt hàng và nguồn | ✅ `backend/app/market/config/` (JSON). **Tạm thời chỉ bật cà phê** (Director chốt 2026-12-12); 31 dòng cấu hình đủ 4 nhóm phái sinh (thêm 20 mặt hàng nông sản, kim loại, năng lượng theo yêu cầu Director), tất cả trừ cà phê đang tắt. Đồng, nhôm chọn hợp đồng LME; lúa mì chọn SRW; các hợp đồng khác của MXV ghi ở `mxv_alternatives`. Năng lượng chưa có mã MXV vì MXV chưa niêm yết nhóm này trên trang |
| Quy tắc xác minh 4.3, chống trùng 4.4 | ✅ `verification.py` |
| Chỉ đọc tên miền được phép, tôn trọng robots.txt | ✅ `fetcher.py`. MXV cấm `/api/` trong robots.txt nên chỉ đọc trang công khai |
| Bộ đọc giá MXV | ✅ `readers/mxv.py`, đã chạy thử trên trang thật: đọc được Arabica, Robusta, TSR20. **Cao su RSS3 không có giá thanh toán trên bảng chạy chữ của trang**, cần tìm trang khác |
| ICO | ✅ `readers/ico.py`: đọc tự động tệp PDF giá chỉ báo I-CIP của tháng (giá tổng hợp và 4 nhóm), đã chạy thử trên tệp thật. Nguồn vẫn khóa chờ ICO trả lời |
| Hải quan | ✅ `readers/customs.py`: dò tệp PDF sơ bộ theo kỳ nửa tháng và theo tháng bằng quy luật tên tệp (trang Hải quan không có danh mục đọc được bằng máy), đọc lượng và trị giá xuất khẩu cà phê. Chạy thử 2026-12-12: tìm đúng 3 tệp tháng 11/2026 với 21 lần hỏi. Nguồn vẫn khóa chờ Director mở |
| USDA | ❌ Không tự động được từ máy này: fas.usda.gov trả lỗi 403 cho chương trình, apps.fas.usda.gov không phân giải được tên miền (2026-12-12). Không tìm cách vượt chặn |
| Đọc PDF | ✅ Đã cài `pypdf` 7.3.1 vào môi trường backend và thêm vào `requirements.txt` |
| Lệnh cho Agent B | ✅ `python -m app.cli market-facts` (chỉ đọc). Cả 4 lịch viết kịch bản đã được nối để đọc kho trước khi tìm trên web (2026-12-12); số lấy từ web phải ghi "chưa qua kho" |
| Bản tin tuần, nộp Approval Engine, Telegram | ✅ `bulletin.py`, lệnh `market-bulletin`. Không có khóa Claude API thì bản tin chỉ có phần dữ kiện |
| Đổi trạng thái điều khoản nguồn | ✅ chỉ Director, lệnh `market-source-terms` hỏi mật khẩu Director |
| Đặt lịch chạy | ✅ 3 tác vụ trong Windows Task Scheduler, thư mục `TDC`: thu thập 07:30 và 17:30 thứ Hai–Sáu (`backend/scripts/market-collect.cmd`); thu thập rồi soạn bản tin 17:00 thứ Sáu (`market-bulletin.cmd`). Nhật ký ở `backend/logs/`. Tác vụ chỉ chạy khi máy bật và người dùng đã đăng nhập |
| Giao diện Dashboard cho kho số liệu | ❌ Bản tin duyệt được ở Approval Center sẵn có; chưa có trang riêng |
| Cơ sở dữ liệu thật | ✅ Đã chạy `python -m app.db.seed` (2026-12-12); nguồn MXV đã được Director mở `DUOC_DANG_CONG_KHAI` |
| Tiêu chí 8.1 | ✅ 33 bài kiểm tra trong `backend/tests/test_market.py`; toàn bộ 88 bài kiểm tra của backend đạt |
| Tiêu chí 8.2 | ❌ Chỉ đo được sau khi bật nguồn và chạy thật 2 tuần |
