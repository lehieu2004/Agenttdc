# PRD — Agent Dựng video (Agent C)

**Phiên bản:** 0.1
**Trạng thái:** **Đã chốt 2026-12-13**. Mã đã viết; chờ nghiệm thu bằng cảnh quay thật (xem ADR-0012, mục "Đã triển khai").
**Ngày:** 2026-12-13
**Quyết định đi kèm:** [ADR-0012](../../decisions/0012-video-editor-agent.md)
**Bộ tiêu chuẩn dựng:** [tieu-chuan-dung-tdc.md](../06-content/tieu-chuan-dung-tdc.md) (bản 1)
**Liên quan:** ADR-0002, ADR-0004, ADR-0009 (Agent C = bộ phận 5), ADR-0011 (Agent B cung cấp kịch bản đã duyệt), [marketing-department-design.md](../02-organization/marketing-department-design.md) mục 5, 7.4, 9, 10

> Quy ước: ✅ đã chạy · 🟡 có một phần · ❌ chưa có · ❓ chờ Director chốt.
> Mọi mục không có ✅ là **thiết kế dự kiến**.

---

## 1. Director đã chốt (2026-12-13)

| Câu hỏi | Trả lời |
|---|---|
| Ai dựng | **Hệ thống tự dựng toàn bộ.** Director chỉ duyệt hoặc ghi "Cần sửa" trên Bảng điều khiển |
| Hệ thống làm gì | **Hiệu ứng, đồ họa, phụ đề, cắt ghép, và làm sạch giọng cho rõ tiếng hơn.** Hình và giọng vẫn là của Director (bổ sung 2026-12-13) |
| Quay thế nào | **Điện thoại, nhiều đoạn** cho mỗi video |
| Phong cách, logo, nhạc | Director **gửi video mẫu sau**. Bản 1 dùng phong cách trung tính, tắt logo và nhạc |
| Video mẫu, cảnh quay thử | Chưa có, gửi sau. Thư mục `D:\AI edit` không đụng tới |

## 2. Hiện trạng (kiểm tra 2026-12-12)

- 🟡 `media_producer` trong `backend/app/services/media_pipeline.py` chỉ vẽ **một tấm hình có tiêu đề rồi kéo thành video câm** (Pillow + FFmpeg). Không đọc cảnh quay.
- ✅ Approval Engine: bản nháp → chờ duyệt → Director duyệt; tệp niêm phong bằng SHA-256; tải về chính thức bị khóa tới khi `APPROVED`.
- ✅ Kịch bản đã duyệt: tệp `VIDEO/Kế hoạch/<tháng>.json`, mỗi ngày một mục, `script.lines[]` gồm `say` (lời nói) và `show` (hình). Quyết định duyệt nằm trong bảng `script_reviews`, gắn mã băm kịch bản (ADR-0007).
- ❌ Thư mục `VIDEO/Video gốc/1..3`, `Video mẫu/`, `Hoàn thành/1..3` đang trống.
- ✅ FFmpeg 9.1 trên máy có đủ bộ lọc cần dùng: vẽ phụ đề, đo và chỉnh độ to, dò khoảng lặng.

## 3. Quy trình một video

```text
Director quay nhiều đoạn bằng điện thoại
  → chép vào VIDEO/Video gốc/<số>/ (01.mp4, 02.mp4, ...; ảnh chèn nếu có vào chen/)
  → trên Bảng điều khiển: chọn "Dựng video", chọn số thư mục và ngày kịch bản
      (hoặc lệnh: video-edit <số> --ngay 2026-12-14)
Agent C:
  1. Kiểm tra kịch bản ngày đó ĐÃ DUYỆT và mã băm còn khớp. Không khớp → dừng, báo lý do.
  2. Ghi mã băm từng tệp gốc (để chứng minh không sửa).
  3. Tách tiếng, nhận dạng giọng nói trên máy, lấy thời điểm từng tiếng.
  4. Ghép tiếng nhận dạng với từng câu kịch bản → biết đoạn nào nói câu nào, lần nào là lần nói lại.
  5. Lập "bảng dựng": giữ đoạn nào, cắt đâu, phụ đề nào hiện lúc nào, chữ lớn và hình chèn ở đâu.
  6. Dựng bằng FFmpeg theo bộ tiêu chuẩn dựng → tệp tạm ngoài thư mục gốc.
  7. Tự đo (khung, thời lượng, độ to, khoảng lặng, độ khớp lời) → phiếu đo.
  8. Đưa lên Approval Engine thành phiên bản mới, trạng thái "chờ duyệt". Lưu bảng dựng + phiếu đo.
  9. Báo Telegram: có video chờ duyệt, kèm đường dẫn về Bảng điều khiển.
Director xem trên Bảng điều khiển:
  - Duyệt → hệ thống chép bản đã niêm phong vào VIDEO/Hoàn thành/<số>/, mở tải về.
  - Cần sửa + ghi chú → Agent C dựng phiên bản mới (mục 7); bản cũ vẫn giữ.
  - Từ chối → đóng.
```

## 4. Đầu vào: kịch bản đã duyệt của Agent B

- Agent C chỉ đọc. Không sửa tệp kế hoạch, không sửa `script_reviews`, không đụng các lịch viết kịch bản.
- Điều kiện dựng: lần duyệt mới nhất của ngày đó là `APPROVED` **và** mã băm lúc duyệt bằng mã băm kịch bản hiện tại (dùng lại `script_service.script_hash`). Nếu Agent B sửa kịch bản sau khi duyệt thì Director phải duyệt lại trước khi dựng.
- Mã băm kịch bản được ghi vào bảng dựng, nên luôn biết video dựng theo đúng bản lời nào.

## 5. Phụ đề tiếng Việt: nhận dạng giọng nói và đối chiếu kịch bản

**Cách làm:**
1. Nhận dạng giọng nói **chạy trên máy**, có thời điểm từng tiếng.
2. Đưa chữ nhận dạng và chữ kịch bản về cùng dạng (chữ thường, bỏ dấu câu, đổi số viết bằng chữ ↔ chữ số, ví dụ "mười phần trăm" ↔ "10%").
3. Ghép hai chuỗi theo thứ tự (so khớp chuỗi, chấp nhận sai vài tiếng). Mỗi tiếng kịch bản nhận thời điểm của tiếng nhận dạng tương ứng; tiếng không khớp được thì nội suy từ hai tiếng khớp bên cạnh.
4. **Chữ phụ đề luôn lấy từ kịch bản đã duyệt**, chỉ thời điểm lấy từ nhận dạng.
5. Tính **tỷ lệ khớp** = số tiếng kịch bản tìm thấy trong lời nói / tổng số tiếng kịch bản.
   - ≥ 90%: bình thường.
   - 75–90%: vẫn dựng, ghi cảnh báo và liệt kê các câu lệch để Director xem.
   - < 75%: không dựng, báo "lời nói lệch kịch bản nhiều", kèm danh sách câu thiếu.
   Khi Director nói khác kịch bản, **phụ đề vẫn theo kịch bản đã duyệt**; Director quyết định quay lại hay duyệt kịch bản mới.

**Chọn công cụ nhận dạng (đã kiểm tra sơ bộ 2026-12-13, kiểm tra lại khi cài):**

| Công cụ | Chạy ở đâu | Chi phí | Điều khoản | Đề xuất |
|---|---|---|---|---|
| **faster-whisper** + mô hình **PhoWhisper-medium** (VinAI, luyện riêng cho tiếng Việt) | Trên máy | 0 đồng | faster-whisper: MIT. PhoWhisper-medium: BSD-3 (đã đọc trên trang mô hình 2026-12-13), dùng thương mại được, ghi nguồn bài báo khi công bố kết quả | **Đã chọn và cài** ✅ |
| faster-whisper + Whisper large-v3 (OpenAI) | Trên máy | 0 đồng | MIT | Dự phòng nếu PhoWhisper ghép kém |
| Dịch vụ nhận dạng trên mạng (OpenAI, Google...) | Gửi tiếng ra ngoài | Khoảng 0,006 USD/phút trở lên | Phải gửi giọng Director ra ngoài | **Không dùng** ở bản 1 |

Tải mô hình (khoảng 1,5–3 GB) là việc tải tệp: **chỉ làm khi Director đồng ý** ở bước viết mã. Không dùng bất kỳ công cụ nào tạo mặt, tạo giọng, lồng tiếng.

## 6. Bảng dựng và phiếu đo (để Agent E học)

- **Bảng mới `video_edit_runs`**, chỉ thêm (sửa, xóa bị chặn trong mã, như `script_versions`). Mỗi lần dựng một dòng:
  số thư mục, ngày kịch bản, mã băm kịch bản, mã băm từng tệp gốc, `asset_version_id`, phiên bản bộ tiêu chuẩn, **bảng dựng** (đoạn giữ, điểm cắt, phụ đề, chữ lớn, hình chèn, hiệu ứng), **phiếu đo** (danh sách ở mục 11 bộ tiêu chuẩn), cảnh báo, ghi chú "Cần sửa" đã dẫn tới lần dựng này.
- Kết quả duyệt không ghi trùng: Agent E ghép `video_edit_runs` với `approval_history` qua `asset_version_id` để biết video nào **được duyệt ngay lần đầu**, video nào **bị yêu cầu sửa**, rồi so phiếu đo hai nhóm.
- Bảng dựng cũng lưu thành tệp JSON đi kèm tệp video trong kho lưu trữ, để đọc lại không cần cơ sở dữ liệu.

## 7. Khi Director bấm "Cần sửa"

Bản 1 (đề xuất):
- Ghi chú được lưu, phiên bản cũ giữ nguyên.
- Director dựng lại từ Bảng điều khiển với các **chỉnh nhanh** có sẵn: cỡ phụ đề, vị trí phụ đề, bật/tắt phóng nhẹ, độ dài khoảng lặng giữ lại, bỏ một đoạn theo giây. Mỗi chỉnh nhanh được ghi vào bảng dựng.
- ❓ **Bản 2 (chờ Director chọn):** Claude đọc ghi chú tiếng Việt và tự đổi thành chỉnh nhanh (chỉ trong danh sách trên, không đổi lời, không đổi mặt hay giọng). Chi phí ước tính rất nhỏ mỗi lần (một lần gọi Claude, vài nghìn chữ).

## 8. Quyền hạn và an toàn

| Việc | Agent C | Cách chặn bằng mã |
|---|---|---|
| Đọc `Video gốc/` | Có | — |
| Ghi, sửa, xóa trong `Video gốc/` | **Không** | Chỉ mở tệp gốc để đọc; mọi tệp tạm ở thư mục làm việc riêng; so mã băm trước và sau mỗi lần dựng, lệch thì báo lỗi |
| Tự duyệt video | **Không** | Approval Engine sẵn có chặn Agent và quản trị kỹ thuật tự duyệt |
| Ghi vào `Hoàn thành/` | **Không** | Chỉ bước sau quyết định `APPROVED` của Director mới chép; kiểm tra lại niêm phong SHA-256 trước khi chép; không ghi đè tệp đã có |
| Tải về chính thức | Không | Đã khóa tới khi `APPROVED` |
| Đăng lên TikTok, YouTube | **Không** | Không có mã đăng bài (ADR-0002) |
| Đọc `.env` | Không | Khóa đọc qua biến môi trường như hiện nay |

Agent C hiện trên Bảng điều khiển với tên `video_editor` (thay `media_producer` cho video người thật; cách dựng tấm hình tiêu đề cũ giữ lại cho loại `image_poster_thumb` và bài kiểm tra cũ).

## 9. Phạm vi bản 1

**Có:** ghép nhiều đoạn; cắt đầu, cuối, khoảng lặng; giữ lần nói lại cuối cùng; phụ đề đúng kịch bản; chữ lớn từ cột `show`; hình chèn của Director; phóng nhẹ; **làm sạch giọng** (lọc ù, giảm ồn nền, giảm tiếng xì, làm rõ, nén nhẹ — bộ tiêu chuẩn mục 9.1); chỉnh độ to; phiếu đo; lưu bảng dựng; chờ duyệt; chép vào `Hoàn thành/` sau duyệt; chỉnh nhanh khi cần sửa.

**Chưa có:** biểu đồ số liệu, logo, nhạc nền (chờ video mẫu và tệp của Director); video dài 16:9 cho YouTube; Claude tự hiểu ghi chú sửa (mục 7, bản 2); Agent D kiểm tra nội dung.

## 10. Tiêu chí nghiệm thu (đo được)

| # | Tiêu chí | Cách đo |
|---|---|---|
| 1 | Cảnh quay thật trong `Video gốc/1` (nhiều đoạn) cho ra video 1080×1920, 30 hình/giây, H.264 + AAC | Đọc thông số tệp bằng ffprobe |
| 2 | Thời lượng **trên 60 giây**; video ≤ 60 giây bị từ chối ở bước tự đo | ffprobe + bài kiểm tra tự động |
| 3 | Phụ đề: **100%** chữ phụ đề có trong kịch bản đã duyệt, đúng thứ tự; ≥ 98% tiếng kịch bản xuất hiện trong phụ đề | So khớp tự động tệp phụ đề với kịch bản |
| 4 | Phụ đề khớp giọng: lệch thời điểm trung bình ≤ 0,3 giây (Director xem thử 10 câu bất kỳ, không thấy lệch rõ) | Đo tự động + Director xem |
| 5 | Không còn khoảng lặng giữa câu dài hơn 0,8 giây | Bộ lọc dò khoảng lặng trên tệp xuất |
| 6 | Độ to −14 ± 1 LUFS, đỉnh ≤ −1 dBTP | Bộ lọc đo độ to |
| 6b | Làm sạch giọng: ồn nền ở khoảng lặng giảm ít nhất 6 dB so với cảnh gốc; thời lượng và cao độ giọng không đổi; Director nghe thấy sạch hơn, không méo | Đo tự động + Director nghe |
| 7 | Có ít nhất 1 chữ lớn trong 3 giây đầu; chữ lớn và hình chèn đúng câu theo cột `show` | Bảng dựng + Director xem |
| 8 | Mã băm mọi tệp trong `Video gốc/1` **giống hệt** trước và sau khi dựng | So mã băm |
| 9 | Video ở trạng thái chờ duyệt; `Hoàn thành/1` vẫn trống tới khi Director bấm Duyệt; sau Duyệt có đúng tệp đã niêm phong | Bài kiểm tra tự động + thử thật |
| 10 | Agent và quản trị kỹ thuật thử tự duyệt hoặc tự chép vào `Hoàn thành/` đều bị chặn và ghi nhật ký | Bài kiểm tra tấn công tự động |
| 11 | Kịch bản chưa duyệt hoặc mã băm đã đổi → không dựng | Bài kiểm tra tự động |
| 12 | Mỗi lần dựng có đúng 1 dòng `video_edit_runs` đủ các mục phiếu đo; sửa hoặc xóa dòng bị chặn | Bài kiểm tra tự động |
| 13 | Video 90 giây dựng xong trong ≤ 15 phút trên máy hiện tại | Đo thời gian thật |
| 14 | Toàn bộ bài kiểm tra tự động của dự án đạt | Chạy pytest |

Tiêu chí 1, 4, 7, 8, 9, 13 chỉ nghiệm thu được khi Director đã đưa cảnh quay thật vào `Video gốc/1`.

## 11. Rủi ro

- **Nhận dạng tiếng Việt sai chữ:** không ảnh hưởng chữ phụ đề (lấy từ kịch bản), chỉ ảnh hưởng thời điểm; đã có ngưỡng tỷ lệ khớp.
- **Chọn nhầm lần nói lại:** quy tắc "lần cuối đủ câu"; Director bỏ đoạn bằng chỉnh nhanh nếu sai.
- **Máy chậm:** nhận dạng trên bộ xử lý thường; nếu quá 15 phút thì dùng mô hình nhỏ hơn và ghi lại.
- **Phong cách chưa đúng ý:** bản 1 trung tính có chủ ý; chỉnh theo video mẫu thành bản 2 của bộ tiêu chuẩn.
