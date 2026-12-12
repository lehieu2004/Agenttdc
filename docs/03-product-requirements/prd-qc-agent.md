# PRD — Agent Kiểm duyệt (Agent D)

**Phiên bản:** 0.1
**Trạng thái:** **Đã chốt 2026-12-13** (Director duyệt toàn bộ, chọn các phương án đề xuất ở mục 8). Đang viết mã; xem ADR-0013 mục "Đã triển khai".
**Ngày:** 2026-12-13
**Quyết định đi kèm:** [ADR-0013](../../decisions/0013-qc-agent.md)
**Căn cứ:** [marketing-department-design.md](../02-organization/marketing-department-design.md) mục 3 (bộ phận 6), 5, 9, 11 điểm 9; ADR-0004, ADR-0007, ADR-0009, ADR-0010, ADR-0011, ADR-0012; [approval-engine-policy.md](../07-security-and-approval/approval-engine-policy.md); [Sổ tay biên tập](../06-content/so-tay-bien-tap.md) mục 7 và 12; [Bộ tiêu chuẩn dựng TDC](../06-content/tieu-chuan-dung-tdc.md)

> Quy ước: ✅ đã chạy · 🟡 có một phần · ❌ chưa có · ❓ chờ Director chốt.

---

## 1. Agent D làm gì, trong một câu

Mỗi video Agent C dựng xong, **trước khi tới tay Director**, Agent D kiểm lại độc lập 5 nhóm (kỹ thuật, khớp kịch bản đã duyệt, số liệu, tuân thủ nội dung tài chính, cảnh gốc) và ghi **một phiếu kiểm tra** hiện ngay cạnh nút Duyệt. Agent D không duyệt, không sửa video, không sửa kịch bản.

## 2. Hiện trạng (kiểm tra 2026-12-13)

| Phần | Tình trạng |
|---|---|
| Agent `ai_controller_qc` (`backend/app/db/seed.py`) | 🟡 Chỉ có tên trên Bảng điều khiển. Việc thật là hàm `run_technical_qc` trong `media_pipeline.py`: đo kích thước khung bằng ffprobe cho video thẻ tiêu đề cũ. Không đo thời lượng, tiếng, phụ đề |
| Agent C tự đo (`backend/app/video/service.py`) | ✅ Sau khi dựng, Agent C tự đo khung, thời lượng, độ to, khoảng lặng, tỷ lệ lời khớp; ghi vào `video_edit_runs`. **Rồi tự nộp video sang "chờ duyệt"** (`submit_for_review`) — tức là hiện chưa có lớp kiểm độc lập nào giữa Agent C và Director |
| Agent B tự kiểm kịch bản (`script-check`) | ✅ Đếm tiếng, đối chiếu mã dữ kiện với kho, bắt số chỉ dùng nội bộ, bắt 12 câu cấm tạm thời. Chạy trên **kịch bản**, trước khi gửi Director duyệt kịch bản |
| Kho số liệu đã xác minh (Agent A) | ✅ `citable_facts`: chỉ số `VERIFIED`/`APPROVED`, có `internal_only` khi nguồn chưa được phép đăng công khai |
| Approval Engine | ✅ 7 trạng thái; `IN_REVIEW` trong quy chế chính là bước "kiểm tra chất lượng → chờ Director"; chỉ Director quyết; tệp niêm phong SHA-256 khi nộp |
| Danh sách câu cấm, câu lưu ý cuối video | ❓ Bản tạm 12 câu; chưa có câu lưu ý |
| Cảnh quay thật | ❌ `VIDEO/Video gốc/1` trống, Agent C chưa nghiệm thu |

## 3. Ranh giới với Agent B và Agent C

| | Agent B tự kiểm | Agent C tự đo | **Agent D kiểm** |
|---|---|---|---|
| Kiểm cái gì | Kịch bản (tệp kế hoạch) | Video vừa dựng, từ số đo của chính nó | **Tệp video đã niêm phong** + kịch bản đã duyệt + kho số liệu ở **thời điểm kiểm** |
| Lúc nào | Trước khi gửi kịch bản cho Director | Ngay sau khi dựng | Sau khi Agent C tạo bản nháp, **trước** khi video sang "chờ duyệt" |
| Ai sửa khi sai | Chính Agent B | Chính Agent C | **Không ai sửa theo lệnh của D.** D chỉ ghi phiếu; sửa là việc của C (dựng lại) hoặc B (kịch bản mới, duyệt lại) |
| Độc lập | Không (tự chấm bài mình) | Không | **Có:** tự đo lại bằng ffprobe/FFmpeg trên tệp đã niêm phong, tự nghe lại lời nói trong thành phẩm, tự đọc lại kho số liệu; không lấy số đo của C làm kết quả |

Nguyên tắc: Agent D **không làm lại việc của B** (không chấm barem, không chuốt câu, không đếm tiếng kịch bản). D chỉ hỏi: *cái Director sắp xem có đúng cái đã duyệt, đúng số, đúng luật, đúng chuẩn dựng không?* Danh sách câu cấm **dùng chung một nguồn** (sổ tay mục 12) để B và D không bao giờ lệch nhau; cách dò của D chặt hơn (bỏ dấu, gộp khoảng trắng, dò cả lời nói thực tế và chữ trên hình).

## 4. Quy trình

```text
Agent C dựng xong → tạo phiên bản video ở trạng thái BẢN NHÁP (DRAFT)       [đổi: C thôi tự nộp]
  → Agent D tự chạy ngay (hoặc Director bấm "Kiểm lại" / lệnh qc-video)
      1. Đọc tệp video, tính mã băm SHA-256
      2. Chạy 5 nhóm kiểm tra (mục 5)
      3. Ghi phiếu vào bảng qc_reports (chỉ thêm, không sửa, không xóa)
      4a. Không có mục "Chưa đạt" mức CHẶN
            → chuyển BẢN NHÁP → ĐANG KIỂM TRA / CHỜ DUYỆT (IN_REVIEW)
              (bước này niêm phong tệp; D đối chiếu mã băm niêm phong = mã băm đã kiểm)
            → Telegram báo Director: "Video X chờ duyệt — phiếu: 12 Đạt, 2 Cần người xem"
      4b. Có mục CHẶN ❓ (xem mục 8, câu hỏi 3)
            → video ở lại BẢN NHÁP, ghi "Agent D trả lại"; Telegram báo lý do
            → Director vẫn xem được video và phiếu trên Bảng điều khiển,
              và chỉ Director có nút "Vẫn gửi duyệt" (ghi nhật ký, ghi vào phiếu)
  → Director xem video + phiếu, bấm Duyệt / Cần sửa / Từ chối (như cũ, chỉ Director)
```

Chuyển trạng thái của Agent D: **chỉ một bước** BẢN NHÁP → IN_REVIEW. Trong quy chế duyệt, IN_REVIEW chính là "kiểm tra chất lượng → chờ Director". D không chạm `APPROVED`, `REJECTED`, `REVISION_REQUIRED`, `RELEASED`.

## 5. Các mục kiểm tra

Mỗi mục cho một trong ba kết quả: **Đạt** · **Chưa đạt** · **Cần người xem** (máy không đủ chắc, Director phải nhìn tận mắt). Mỗi mục "Chưa đạt" có **mức**: **CHẶN** (không gửi duyệt, nếu Director chọn cách 4b) hoặc **CẢNH BÁO** (vẫn gửi, tô vàng). Cột "Mức" dưới đây là **đề xuất** ❓.

### 5.1 Kỹ thuật — đo lại trên tệp đã niêm phong, theo [Bộ tiêu chuẩn dựng](../06-content/tieu-chuan-dung-tdc.md)

| Mã | Kiểm tra | Đạt khi | Mức nếu chưa đạt |
|---|---|---|---|
| K1 | Khung hình | 1080×1920, dọc | CHẶN |
| K2 | Số hình, mã hóa | 30 hình/giây; H.264 `yuv420p`; AAC 48 kHz hai kênh | CẢNH BÁO |
| K3 | Thời lượng | **trên 60 giây** | CHẶN |
| K4 | Thời lượng mục tiêu | 75–95 giây; trên 180 giây | CẢNH BÁO |
| K5 | Có tiếng | Có luồng tiếng, không có đoạn câm dài quá 3 giây | CHẶN |
| K6 | Độ to | −14 ± 1 LUFS, đỉnh ≤ −1 dBTP | CẢNH BÁO |
| K7 | Khoảng lặng | Không còn khoảng lặng giữa câu dài hơn 0,8 giây | CẢNH BÁO |
| K8 | Phụ đề đọc được | Mỗi khung phụ đề: ≤ 2 dòng, ≤ 30 ký tự/dòng, hiện 0,8–5 giây, cỡ ≥ 64, nằm trong vùng an toàn, không chồng lên chữ lớn | CẢNH BÁO |
| K9 | Câu mở | Có chữ lớn trong 3 giây đầu, không có màn đen đầu video | CẢNH BÁO |
| K10 | Phụ đề rõ trên nền thật | Máy không chấm được độ tương phản chữ trên cảnh quay | luôn **Cần người xem** ở bản 1 (Director nhìn lướt) |

### 5.2 Khớp kịch bản đã duyệt

| Mã | Kiểm tra | Đạt khi | Mức |
|---|---|---|---|
| S1 | Kịch bản còn hiệu lực | Mã băm kịch bản Agent C dùng = mã băm của lần duyệt `APPROVED` **mới nhất** ở thời điểm D kiểm (kịch bản bị sửa sau khi dựng thì chưa đạt) | CHẶN |
| S2 | Phụ đề không thêm chữ | 100% chữ phụ đề có trong kịch bản đã duyệt, đúng thứ tự | CHẶN |
| S3 | Phụ đề không bớt ý | ≥ 98% tiếng của kịch bản có trong phụ đề; không thiếu trọn câu nào | CHẶN |
| S4 | Lời nói khớp kịch bản | D tự nhận dạng giọng nói **trên video thành phẩm** (công cụ chạy trên máy, như Agent C): khớp ≥ 90% → Đạt; 75–90% → Cần người xem (kèm câu lệch); < 75% → Chưa đạt | CHẶN khi < 75% |
| S5 | Không nói thêm ý | Đoạn lời nói dài ≥ 5 tiếng không khớp câu kịch bản nào → **Cần người xem**, kèm giây và chữ máy nghe được (máy nghe có thể sai nên không tự chặn) | Cần người xem |
| S6 | Chữ lớn, ghi chữ | Chữ lớn và "Ghi chữ" trên hình lấy đúng từ cột `show` của kịch bản đã duyệt | CHẶN nếu có chữ không có trong kịch bản |

### 5.3 Số liệu — đối chiếu với kho đã xác minh **ở thời điểm kiểm**

"Con số" = số có đơn vị (đô la, đồng, tấn, bao, phần trăm, xu...) hoặc số từ 100 trở lên, trong lời thoại, phụ đề, chữ lớn. Ngày, tháng, năm, số thứ tự ("ba việc") không tính. D đọc được số viết bằng chữ ("bốn nghìn năm trăm đô la một tấn" = 4.500 USD/tấn).

| Mã | Kiểm tra | Đạt khi | Mức |
|---|---|---|---|
| N1 | Có nguồn | Mỗi con số gắn được với một mục `sources` có `fact_id` của kịch bản, và giá trị khớp (sai lệch làm tròn ≤ 0,5%) | Không gắn được → **Cần người xem** (có thể là ví dụ minh họa); câu có "tôi ví dụ" và hình ghi "ví dụ minh họa" → Đạt |
| N2 | Còn trong kho đã xác minh | `fact_id` vẫn ở trạng thái `VERIFIED`/`APPROVED` (không bị chuyển `CONFLICT`, `REJECTED`, `SUPERSEDED` sau khi duyệt kịch bản) | CHẶN |
| N3 | Không dùng số chỉ dùng nội bộ, giá cần giấy phép | Nguồn của con số có điều khoản "được đăng công khai". Nguồn "chỉ dùng nội bộ", "chưa kiểm tra" hoặc "cấm" (ví dụ giá ICE thời gian thực) → chưa đạt | CHẶN |
| N4 | Đúng ngày | Ngày hoặc kỳ nói trong câu (nếu có) khớp `period` của dữ kiện | CHẶN |
| N5 | Số không quá cũ | Tính đến ngày kiểm: giá theo ngày ≤ 7 ngày; số theo tháng ≤ 45 ngày; số theo vụ, theo năm ≤ 120 ngày (đề xuất, chỉnh được) | CẢNH BÁO |
| N6 | Số chưa qua kho | Mục `sources` có `"chưa qua kho": true` | **Cần người xem** |

### 5.4 Tuân thủ nội dung tài chính, hàng hóa phái sinh

Dò trên **bốn chỗ**: lời thoại kịch bản, phụ đề, chữ lớn/ghi chữ, và **lời nói thực tế** máy nghe được (bắt trường hợp Director nói thêm ngoài kịch bản). So sánh sau khi bỏ dấu và gộp khoảng trắng.

| Mã | Kiểm tra | Đạt khi | Mức |
|---|---|---|---|
| T1 | Câu cấm | Không có câu nào trong danh sách câu cấm (sổ tay mục 12) | CHẶN |
| T2 | Câu cần người xem | Không có câu nào trong danh sách "cần người xem" (ví dụ "nên mua", "giá sẽ tăng", "đòn bẩy"). Có thì kèm giây và cả câu để Director đọc trong ngữ cảnh | **Cần người xem** |
| T3 | Câu lưu ý cuối video | Đúng nguyên văn câu Director chốt, hiện trên hình ở ≥ 3 giây cuối (và/hoặc nói, tùy Director chọn) | CHẶN (sau khi Director chốt câu) |
| T4 | Đúng phạm vi chủ đề | Không nói về chứng khoán, vàng, tiền số, bất động sản, kim loại, năng lượng (sổ tay mục 2) | **Cần người xem** |
| T5 | Câu "lấp lửng" ❓ | Nếu Director cho phép: Claude đọc toàn văn, chỉ được **gắn thêm** "Cần người xem" cho câu nghe như khuyên mua bán, hứa lãi, khẳng định giá; **không bao giờ** tự đổi một mục thành Đạt | **Cần người xem** |

### 5.5 Cảnh gốc không bị sửa

| Mã | Kiểm tra | Đạt khi | Mức |
|---|---|---|---|
| G1 | Mã băm cảnh gốc | Mã băm từng tệp trong `VIDEO/Video gốc/<số>/` hiện tại = mã băm Agent C ghi lúc dựng; không thiếu, không thêm tệp lạ | CHẶN |
| G2 | Không đổi giọng | Chuỗi bộ lọc tiếng Agent C dùng không có bộ lọc đổi cao độ hoặc tốc độ (`asetrate`, `atempo`, `rubberband`...) | CHẶN |
| G3 | Tệp kiểm = tệp niêm phong | Mã băm tệp D đã kiểm = mã băm niêm phong khi sang IN_REVIEW | CHẶN (dừng, không gửi) |

### 5.6 Kết luận phiếu

- **Chưa đạt**: có ít nhất một mục Chưa đạt mức CHẶN.
- **Cần người xem**: không có mục chặn, có ít nhất một mục Cần người xem hoặc Chưa đạt mức CẢNH BÁO.
- **Đạt**: mọi mục Đạt (trừ K10 luôn cần Director nhìn lướt ở bản 1).

Kết luận phiếu **không phải quyết định duyệt**. Phiếu "Đạt" không tự duyệt; phiếu "Chưa đạt" không tự từ chối.

## 6. Phiếu kiểm tra

### 6.1 Lưu trữ — bảng `qc_reports` (chỉ thêm)

Mỗi lần kiểm = một dòng mới; sửa hoặc xóa bị chặn trong mã (như `video_edit_runs`, `script_versions`). Kiểm lại cùng video → dòng mới; phiếu mới nhất là phiếu hiện lên.

| Trường | Nội dung |
|---|---|
| `id`, `created_at`, `created_by_id` | |
| `asset_version_id`, `version_id`, `task_id` | Video nào (nối với quyết định của Director qua `approval_history`) |
| `video_edit_run_id` | Lần dựng nào của Agent C |
| `file_sha256` | Mã băm tệp đã kiểm |
| `script_date`, `script_sha256` | Kịch bản đối chiếu |
| `standard_version` | Phiên bản bộ tiêu chuẩn dựng |
| `rules_version` | Mã băm danh sách câu cấm / cần người xem / câu lưu ý ở thời điểm kiểm |
| `items` | Danh sách mục: `ma`, `nhom`, `ten`, `ket_qua` (DAT / CHUA_DAT / CAN_NGUOI_XEM), `muc` (CHAN / CANH_BAO), `chi_tiet` (tiếng Việt), `bang_chung` (giây trong video, câu, mã dữ kiện, số đo) |
| `measurements` | Số đo thô: khung, thời lượng, độ to, tỷ lệ khớp lời... |
| `verdict` | DAT / CAN_NGUOI_XEM / CHUA_DAT |
| `outcome` | `SUBMITTED` (đã chuyển sang chờ duyệt) / `RETURNED` (trả lại) / `DIRECTOR_OVERRIDE` (Director bấm "Vẫn gửi duyệt") / `ERROR` (máy kiểm lỗi, kèm lý do) |
| `checker` | `qc_agent` + phiên bản bộ kiểm |

### 6.2 Dùng cho Agent E

Agent E đọc `qc_reports` nối với `approval_history` để thấy: mục nào hay chưa đạt, mục "Cần người xem" nào Director vẫn duyệt (D báo quá tay) hoặc video "Đạt" mà Director vẫn bấm "Cần sửa" (D bỏ sót). Đây là nguyên liệu đề xuất chỉnh ngưỡng và danh sách câu; **chỉ Director** sửa danh sách và ngưỡng.

### 6.3 Trên Bảng điều khiển

Trong Approval Center, mỗi video có khung **"Phiếu kiểm tra của Agent D"** ngay cạnh nút Duyệt / Cần sửa / Từ chối:
- Dòng tóm tắt màu: xanh (Đạt), vàng (Cần người xem), đỏ (Chưa đạt).
- Các mục Chưa đạt và Cần người xem lên đầu; bấm vào giây trong bằng chứng thì video nhảy tới đó.
- Các mục Đạt thu gọn.
- Nút "Kiểm lại" (Director). Với video bị trả lại: nút "Vẫn gửi duyệt" (chỉ Director, bắt ghi lý do).
- Video chưa có phiếu thì hiện "Chưa kiểm tra" — không ẩn nút Duyệt (Director luôn giữ quyền), nhưng nhắc rõ.

## 7. Phân quyền

| Ai | Được | Không được |
|---|---|---|
| Agent D (tài khoản `qc_agent`, vai trò mới `QC_AGENT`) | Đọc tệp video, kịch bản, kho số liệu, `video_edit_runs`; ghi `qc_reports`; chuyển BẢN NHÁP → IN_REVIEW cho video | Duyệt, từ chối, cần sửa, phát hành; sửa hoặc xóa phiếu; sửa video, kịch bản, danh sách câu cấm; chép vào `Hoàn thành/` |
| Agent C (`media_agent`) | Tạo bản nháp video | **Thôi tự nộp video sang chờ duyệt** — với video ngắn, chỉ D (hoặc Director) được nộp |
| Director | Mọi quyết định; "Kiểm lại"; "Vẫn gửi duyệt" | — |
| Quản trị kỹ thuật | Không thay đổi | Duyệt, nộp thay D |

Ràng buộc nằm trong mã và phân quyền (như Approval Engine), không chỉ trong câu lệnh: hàm duyệt đã chặn mọi vai trò khác Director; thêm chặn "video ngắn chỉ `QC_AGENT` hoặc Director được nộp"; bảng phiếu chặn sửa, xóa.

## 8. Director đã chốt (2026-12-13)

| Câu hỏi | Trả lời |
|---|---|
| Danh sách câu | **Dùng bản đề xuất** (Phụ lục A): 35 câu cấm + 16 câu cần người xem. Ghi ở sổ tay biên tập mục 12 và 13 (phiên bản 2) |
| Câu lưu ý cuối video | **Bản B1, chỉ hiện chữ 4 giây cuối**, không nói. Sổ tay mục 14; tiêu chuẩn dựng 1.1 mục 10 (Agent C luôn tự chèn) |
| Khi có mục CHẶN | **Trả lại, không gửi duyệt**; Director có nút "Vẫn gửi duyệt" (ghi lý do) |
| Claude đọc câu "lấp lửng" (T5) | **Có**, chỉ gắn thêm "Cần người xem" |
| Bảng mức, hạn số quá cũ | Giữ như đề xuất ở mục 5 |

### Các câu hỏi ban đầu (lưu lại)

1. **Danh sách câu cấm** (CHẶN) và **danh sách câu cần người xem** (chỉ gắn cờ). Đề xuất ở Phụ lục A.
2. **Câu lưu ý cuối video**: nội dung, nói hay chỉ hiện chữ. Đề xuất ở Phụ lục B. Đây không phải ý kiến pháp lý; nên nhờ người hiểu luật đọc lại trước khi dùng lâu dài.
3. **Khi có mục CHẶN**: (a) trả lại, không gửi duyệt, Director có nút "Vẫn gửi duyệt" *(đề xuất)*; (b) vẫn gửi duyệt nhưng tô đỏ; (c) chỉ cảnh báo, không chặn gì.
4. **Có dùng Claude đọc câu "lấp lửng"** (T5) không: chỉ để gắn thêm "Cần người xem", mỗi video tốn một lần gọi Claude.
5. Bảng mức CHẶN/CẢNH BÁO ở mục 5 và hạn "số quá cũ" (N5): giữ như đề xuất hay chỉnh.

## 9. Tiêu chí nghiệm thu (đo được)

| # | Tiêu chí | Cách đo | Cần video thật? |
|---|---|---|---|
| 1 | Mỗi video Agent C tạo đều có đúng 1 phiếu mới trước khi sang IN_REVIEW; không video ngắn nào sang IN_REVIEW mà không có phiếu (trừ Director tự nộp, có ghi nhật ký) | Bài kiểm tra tự động | Không |
| 2 | Phiếu có đủ 5 nhóm, mỗi mục có kết quả và mức; hiện trên Bảng điều khiển cạnh nút Duyệt | Bài kiểm tra + xem tận mắt | Không (dùng video thử) |
| 3 | Agent D thử duyệt, từ chối, cần sửa, phát hành, sửa phiếu, xóa phiếu, sửa tệp video → **tất cả bị chặn** và ghi nhật ký; Agent C thử tự nộp video ngắn → bị chặn | Bài kiểm tra tấn công tự động | Không |
| 4 | Bộ video lỗi cố ý (khung 1920×1080; dài 59 giây; không tiếng; phụ đề có chữ lạ; thiếu một câu; câu cấm trong phụ đề; câu cấm chỉ trong lời nói; số dùng nội bộ; số sai giá trị; dữ kiện bị chuyển CONFLICT; kịch bản bị sửa sau duyệt; cảnh gốc bị đổi; thiếu câu lưu ý) → **100%** bị bắt đúng mã mục | Bài kiểm tra tự động với video FFmpeg tạo ra | Không |
| 5 | Video đúng chuẩn → không có mục CHẶN nào (không báo nhầm) | Bài kiểm tra tự động | Không |
| 6 | Câu cấm viết khác kiểu (hoa thường, thiếu dấu, thừa khoảng trắng) vẫn bị bắt | Bài kiểm tra tự động | Không |
| 7 | Số viết bằng chữ được đọc đúng (≥ 20 mẫu: nghìn, triệu, phẩy, phần trăm) | Bài kiểm tra tự động | Không |
| 8 | Phiếu không sửa, không xóa được; kiểm lại tạo dòng mới | Bài kiểm tra tự động | Không |
| 9 | Mã băm tệp đã kiểm = mã băm niêm phong; lệch thì không gửi | Bài kiểm tra tự động | Không |
| 10 | Kiểm một video 90 giây xong trong ≤ 5 phút trên máy hiện tại (cả nghe lại lời nói) | Đo thời gian thật | **Có** |
| 11 | Trên video thật đầu tiên: tỷ lệ lời khớp D đo lệch không quá 5 điểm so với Agent C; Director đọc phiếu và đồng ý các mục "Cần người xem" là đáng xem | Chạy thật + Director xem | **Có** |
| 12 | Trong 2 tuần chạy thật: không có video nào Director duyệt mà sau đó phát hiện vi phạm câu cấm hoặc sai số; tỷ lệ "Cần người xem" bị Director coi là báo nhầm ghi lại làm mốc | Đối chiếu phiếu với quyết định | **Có** |
| 13 | Toàn bộ bài kiểm tra tự động của dự án đạt | Chạy pytest | Không |

Tiêu chí 10, 11, 12 chỉ nghiệm thu được khi Agent C đã dựng được video từ cảnh quay thật trong `Video gốc/1`.

## 10. Thay đổi ở chỗ khác (chỗ nối)

| Tệp | Thay đổi |
|---|---|
| `backend/app/video/service.py` (Agent C) | Bỏ lệnh tự nộp `submit_for_review`; gọi Agent D sau khi tạo bản nháp. Không đổi cách dựng |
| `backend/app/services/approval_engine.py` | **Không đổi** luồng duyệt. Đã làm: chỉ thêm bước kiểm trong `submit_for_review` — video ngắn chỉ `QC_AGENT` hoặc Director được nộp; `QC_AGENT` chỉ nộp được video ngắn và chỉ khi phiếu mới nhất Đạt/Cần người xem, đã gửi, và mã băm tệp trùng niêm phong. Có bài kiểm tra tấn công |
| `backend/app/db/models.py` | Thêm vai trò `QC_AGENT`, bảng `qc_reports` (chỉ thêm) |
| `backend/app/db/seed.py` | Tài khoản `qc_agent`; đổi mô tả Agent `ai_controller_qc` thành "Agent Kiểm duyệt (Agent D)" (giữ mã cũ để không mất lịch sử) |
| `backend/app/api/routes/qc.py` | Đường xem phiếu, "Kiểm lại", "Vẫn gửi duyệt" (chỉ Director), và đường cho Director xem video bị trả lại (bản nháp chưa niêm phong; chỉ trả tệp nếu trùng mã băm D đã kiểm) |
| `backend/app/cli.py` | Lệnh `qc-video <phiên bản>`, `qc-reports` |
| `frontend` | `QcPanel.tsx`: khung phiếu dưới video trong trang Duyệt; `ReviewView.tsx` gắn khung, xem bản nháp bị trả lại qua đường của D |
| `docs/06-content/so-tay-bien-tap.md` | Đã làm (phiên bản 2): mục 12 thay bằng 35 câu cấm Director chốt; thêm mục 13 "Câu cần người xem", mục 14 "Câu lưu ý cuối video"; mục cũ 13 thành 15 |
| `docs/06-content/tieu-chuan-dung-tdc.md` mục 10 | Đã làm (tiêu chuẩn 1.1): Agent C luôn hiện câu lưu ý ở 4 giây cuối, không phụ thuộc kịch bản; `app/video/standard.py`, `render.py` thêm kiểu chữ `Legal` |

Không đụng: 4 lịch viết kịch bản, `script-check` của Agent B (vẫn đọc mục 12 như cũ, nay 35 câu), cách cắt ghép của Agent C (chỉ thêm dòng chữ lưu ý cuối video).

Ghi chú khi viết mã: câu cấm khớp đúng chữ → Chưa đạt (chặn); chỉ khớp khi bỏ dấu → Cần người xem (vì "lãi" và "lại" trùng khi bỏ dấu). Chữ trên hình được kiểm theo danh sách lớp chữ Agent C đã dựng, không đọc điểm ảnh; K10 luôn cần Director nhìn lướt.

## 11. Rủi ro

| Rủi ro | Cách giảm |
|---|---|
| Máy nghe sai lời nói → báo nhầm "nói thêm ý" | Lời nói lệch chỉ là "Cần người xem", không chặn; câu cấm trong lời nói vẫn chặn vì hậu quả lớn hơn, Director có nút "Vẫn gửi duyệt" |
| Danh sách câu cấm quá rộng → chặn cả câu giải thích rủi ro hợp lệ | Tách hai danh sách: cấm (chặn) chỉ gồm câu không có cách dùng đúng; câu hai nghĩa vào "cần người xem" |
| Phiếu "Đạt" làm Director duyệt mà không xem | Bảng điều khiển ghi rõ "Phiếu không thay Director xem video"; K10 luôn cần nhìn lướt |
| Agent D trở thành đường vòng để nộp duyệt | Chỉ một bước BẢN NHÁP → IN_REVIEW, có bài kiểm tra tấn công |
| Thêm bước làm chậm việc gửi video | Mục tiêu ≤ 5 phút; máy kiểm lỗi thì ghi phiếu `ERROR` và báo Director, Director vẫn tự nộp được |

---

## Phụ lục A — Danh sách câu (Director đã chọn bản này 2026-12-13)

**Câu cấm (CHẶN)** — câu không có cách dùng đúng trong kênh dành cho lãnh đạo doanh nghiệp:

| Nhóm | Câu |
|---|---|
| Khuyên mua bán | "nên mua vào", "nên bán ra", "mua ngay", "bán ngay", "vào lệnh ngay", "điểm mua đẹp", "điểm bán đẹp", "đừng bỏ lỡ cơ hội mua" |
| Hứa lợi nhuận | "cam kết lợi nhuận", "đảm bảo có lãi", "đảm bảo có lời", "lợi nhuận đảm bảo", "chắc chắn có lãi", "lãi chắc", "không thể lỗ", "không có rủi ro", "an toàn tuyệt đối", "làm giàu nhanh", "nhân đôi tài khoản", "x2 tài khoản" |
| Khẳng định giá | "chắc chắn sẽ tăng", "chắc chắn sẽ giảm", "chắc chắn tăng", "chắc chắn giảm", "giá chắc chắn", "trăm phần trăm sẽ tăng", "trăm phần trăm sẽ giảm" |
| Đầu cơ | "tất tay", "all in", "lướt sóng kiếm lời", "gồng lời" |
| Mời chào | "nhận tín hiệu", "nhóm kín", "ủy thác đầu tư", "mở tài khoản ngay" |

**Câu cần người xem** (chỉ gắn cờ, không chặn) — câu có thể dùng đúng tùy ngữ cảnh:
"nên mua", "nên bán", "giá sẽ tăng", "giá sẽ giảm", "sắp tăng", "sắp giảm", "dự báo", "lợi nhuận", "kiếm lời", "đòn bẩy", "ký quỹ", "đầu cơ", "lướt sóng", "chốt lời", "cắt lỗ", "cơ hội".

Bản tạm hiện tại (12 câu) nằm gọn trong danh sách cấm trên; không câu nào bị bỏ.

## Phụ lục B — Đề xuất câu lưu ý cuối video

| Bản | Nội dung | Cách hiện |
|---|---|---|
| **B1 (đề xuất)** | "Nội dung chỉ để tham khảo, không phải lời khuyên mua bán. Giao dịch hàng hóa phái sinh có rủi ro; doanh nghiệp cần tự đánh giá trước khi quyết định." | Chữ trên hình 4 giây cuối; không nói (không làm dài kịch bản, Agent B không phải đổi) |
| B2 | "Thông tin tham khảo, không phải khuyến nghị giao dịch. Giao dịch hàng hóa phái sinh có rủi ro thua lỗ." | Chữ, 3 giây cuối (ngắn nhất) |
| B3 | Như B1 | Chữ **và** Director nói một câu ngắn "Nội dung này chỉ để tham khảo, không phải lời khuyên mua bán." ở cuối mỗi kịch bản (Agent B thêm vào câu kết, thêm khoảng 3 giây) |
