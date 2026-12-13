# Bộ tiêu chuẩn dựng TDC — bản 1

**Phiên bản:** 1.1 (tạm thời; 1.1 ngày 2026-12-13 thêm câu lưu ý cuối video, mục 10)
**Trạng thái:** Director duyệt 2026-12-13. Sẽ lên bản 2 khi Director gửi video mẫu vào `VIDEO/Video mẫu/`.
**Ngày:** 2026-12-13
**Người dùng tài liệu:** Agent Dựng video (Agent C) đọc mỗi lần dựng; Agent Kiểm duyệt (Agent D) dùng để chấm; Agent Học hỏi (Agent E) đề xuất sửa.
**Liên quan:** [ADR-0004](../../decisions/0004-real-person-video-editing.md), [ADR-0012](../../decisions/0012-video-editor-agent.md), [PRD Agent C](../03-product-requirements/prd-video-editor-agent.md), [Sổ tay biên tập](so-tay-bien-tap.md)

> Mọi con số trong tài liệu này là **giá trị máy đo được**: Agent C ghi lại giá trị thật của từng video, Agent D so với ngưỡng ở đây.
> Mục 13 "Quy tắc dựng đã xác nhận" chỉ Director thêm.

---

## 1. Nguyên tắc không đổi

1. Mặt và giọng trong video là của Director, quay thật. Agent C chỉ làm **hiệu ứng, đồ họa, phụ đề, cắt ghép và làm sạch giọng** (mục 9.1). Không tạo giả, không đổi giọng, không thay mặt, không lồng tiếng bằng AI.
2. Phụ đề là **đúng lời trong kịch bản đã duyệt**. Máy nhận dạng giọng nói chỉ dùng để biết lúc nào nói câu nào, không dùng chữ của máy làm phụ đề.
3. Không sửa, không ghi đè, không xóa cảnh gốc trong `VIDEO/Video gốc/`.
4. Video không tự vào `VIDEO/Hoàn thành/`; chỉ sau khi Director bấm Duyệt trên Bảng điều khiển.

## 2. Khung hình và tệp xuất

| Mục | Giá trị |
|---|---|
| Kích thước | 1080 × 1920 (dọc 9:16) |
| Số hình mỗi giây | 30 |
| Mã hóa hình | H.264, chất lượng cao, `yuv420p` |
| Mã hóa tiếng | AAC, 48 kHz, 192 kb/s, hai kênh |
| Tệp | `.mp4`, phần đầu tệp đặt sẵn để xem ngay khi tải |
| Cảnh quay ngang | Cắt giữa thành dọc; Agent C ghi cảnh báo "cảnh ngang" |

## 3. Thời lượng

| Mục | Giá trị |
|---|---|
| Tối thiểu | **trên 60 giây** (bắt buộc, ADR-0004) |
| Mục tiêu | 75–95 giây (khớp sổ tay biên tập, mục 6) |
| Tối đa | 180 giây; dài hơn thì báo Director |

## 4. Cắt

| Mục | Giá trị |
|---|---|
| Thứ tự đoạn | Theo tên tệp trong `Video gốc/<số>/` (01, 02, 03...) |
| Đầu và cuối mỗi đoạn | Cắt bỏ phần trước tiếng nói đầu tiên và sau tiếng nói cuối cùng, chừa 0,15 giây ở đầu và 0,25 giây ở cuối (để không mất hơi cuối câu) |
| Khoảng lặng giữa câu | Khoảng lặng dài hơn **0,6 giây** bị rút còn 0,25 giây |
| Nói lại câu bị vấp | Một câu kịch bản được nói nhiều lần thì **giữ lần nói cuối cùng đủ câu** |
| Đoạn không khớp kịch bản | Không tự xóa; giữ lại và ghi cảnh báo để Director xem |
| Nhịp cắt mục tiêu | Mỗi cảnh liền dài trung bình 3–8 giây |

## 5. Phụ đề

| Mục | Giá trị |
|---|---|
| Phông chữ | Be Vietnam Pro, đậm (giấy phép mở SIL OFL, dùng thương mại được). Chưa cài thì dùng Arial đậm |
| Cỡ chữ | 64 điểm ảnh |
| Màu chữ | Trắng `#FFFFFF`, viền đen 4 điểm ảnh, bóng nhẹ |
| Tô nổi | Con số, phần trăm, đơn vị tiền: vàng `#FFD400` |
| Vị trí | Giữa, đáy dòng chữ cách mép dưới **420 điểm ảnh** (trên vùng chữ và nút của TikTok) |
| Số dòng | Tối đa 2 dòng, mỗi dòng tối đa 30 ký tự |
| Thời gian hiện | Mỗi khung phụ đề 0,8–5 giây, ngắt theo dấu câu và chỗ ngắt hơi |
| Đúng lời | 100% chữ phụ đề lấy từ kịch bản đã duyệt; chỉ được ngắt dòng, không được đổi chữ |

## 6. Vùng an toàn

Mọi chữ và hình chèn nằm trong khung **x 60–960, y 160–1560**. Bên phải 120 điểm ảnh và đáy 360 điểm ảnh dành cho nút và chú thích của TikTok.

## 7. Chữ lớn và hình chèn

| Mục | Giá trị |
|---|---|
| Nguồn | Cột "show" của từng câu kịch bản: phần "Chữ lớn: ..." và "Ghi chữ: ..." |
| Chữ lớn | Cỡ 96, đậm, trắng trên nền đen trong suốt 60%, tối đa 3 dòng, ở phần ba trên (y 300–700) |
| Ghi chữ | Cỡ 44, trắng, góc trên trái, ví dụ "ví dụ minh họa" |
| Thời gian | Hiện cùng lúc câu nói tương ứng, 2,5–4 giây |
| Hình chèn của Director | Tệp ảnh trong `Video gốc/<số>/chen/`, đặt tên theo số câu (`03.png` = câu 3). Hiện khung giữa, chiếm tối đa 900 × 900 |
| Biểu đồ số liệu | **Chưa làm ở bản 1**; chờ video mẫu. Khi làm chỉ lấy số từ kho đã xác minh của Agent A |
| Hình tạo bằng AI | **Không dùng** ở bản 1 |
| Câu mở (3 giây đầu) | Phải có chữ lớn của câu 1 trong 3 giây đầu; không có màn đen |

## 8. Hiệu ứng

| Mục | Giá trị |
|---|---|
| Phóng nhẹ | Xen kẽ các cảnh liền: cảnh chẵn phóng 108% để giấu vết cắt |
| Chuyển cảnh | Cắt thẳng. Không dùng hiệu ứng xoay, lật |
| Chữ lớn | Hiện dần 0,2 giây |

## 9. Âm thanh

| Mục | Giá trị |
|---|---|
| Độ to tổng | −14 LUFS (sai lệch tối đa ±1) |
| Đỉnh | Không vượt −1 dBTP |
| Nhạc nền | **Tắt ở bản 1.** Chỉ bật khi Director gửi bài có giấy phép rõ; khi bật, nhạc thấp hơn giọng ít nhất 18 dB |

### 9.1 Làm sạch giọng (Director yêu cầu 2026-12-13)

Chỉ **làm sạch** giọng thật, không đổi giọng: không đổi cao độ, không đổi tốc độ nói, không thay bằng giọng máy. Các bước chạy theo thứ tự, đều là bộ lọc sẵn có trong FFmpeg, không tải thêm gì:

| Bước | Giá trị |
|---|---|
| 1. Lọc tiếng ù, tiếng gió | Cắt dưới 80 Hz |
| 2. Giảm ồn nền (quạt, xe, máy lạnh) | Giảm ồn theo dải tần, mức vừa: giảm tối đa 12 dB; tự đo tiếng ồn ở khoảng lặng của chính đoạn quay |
| 3. Giảm tiếng xì ("s", "x") | Mức nhẹ |
| 4. Làm giọng rõ hơn | Tăng nhẹ 2 dB quanh 3 kHz; giảm 2 dB quanh 300 Hz nếu giọng bị ồm |
| 5. Đều giọng | Nén nhẹ: tỉ lệ 3:1, để câu nói nhỏ và to không chênh nhiều |
| 6. Độ to tổng | −14 LUFS, đỉnh ≤ −1 dBTP (như bảng trên) |

Phiếu đo ghi thêm: độ ồn nền trước và sau làm sạch (dB). Nếu giảm ồn làm giọng méo, Director chọn "Cần sửa" kèm ghi chú; mức giảm ồn là một chỉnh nhanh (tắt / nhẹ / vừa / mạnh).

## 10. Logo và cảnh cuối

| Mục | Giá trị |
|---|---|
| Logo | **Tắt ở bản 1**, chờ Director gửi tệp. Khi bật: góc trên phải trong vùng an toàn, rộng 140 điểm ảnh, mờ 85% |
| Câu lưu ý cuối video | **Luôn hiện** ở 4 giây cuối mọi video, đúng nguyên văn sổ tay biên tập mục 14 (Director chốt 2026-12-13, ADR-0013). Chữ trắng cỡ 40 trên nền đen trong suốt 60%, giữa khung, trong dải y 1000–1300 (trong vùng an toàn, phía trên phụ đề, không chồng phụ đề), tối đa 4 dòng. Không phụ thuộc kịch bản; Director không phải nói. Agent D kiểm có đủ và đúng chữ |

## 11. Điều Agent C phải ghi lại cho mỗi video

Danh sách cố định này là nguyên liệu để Agent E so sánh video được duyệt ngay với video bị yêu cầu sửa:
thời lượng; số cảnh liền; độ dài trung bình mỗi cảnh; số lần cắt mỗi phút; tổng giây đã cắt bỏ; số câu nói lại; số chữ lớn và hình chèn mỗi phút; cỡ, màu, vị trí phụ đề; số khung phụ đề; độ to tổng và đỉnh; tỷ lệ lời nói khớp kịch bản; cảnh báo; phiên bản bộ tiêu chuẩn đã dùng.

## 12. Thay đổi bộ tiêu chuẩn

- Chỉ Director sửa tài liệu này hoặc xác nhận quy tắc. Agent E chỉ đề xuất.
- Mỗi lần sửa tăng số phiên bản. Video ghi lại phiên bản bộ tiêu chuẩn đã dùng.

## 13. Quy tắc dựng đã xác nhận

Chỉ Director xác nhận (trên Bảng điều khiển hoặc Telegram); Agent Học hỏi (Agent E) chỉ đề xuất. Mã chép quy tắc đã xác nhận vào giữa hai dấu mốc dưới đây (ADR-0014). Quy tắc có đổi con số trong bộ tiêu chuẩn không tự đổi mã của Agent C: nó cần một bản tiêu chuẩn mới.

<!-- QUY-TAC-TU-DONG: BAT-DAU — phần này do mã viết khi Director quyết định trên Bảng điều khiển hoặc Telegram (ADR-0014); đừng sửa tay -->
*(Chưa có quy tắc nào.)*
<!-- QUY-TAC-TU-DONG: KET-THUC -->
