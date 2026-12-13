---
name: cap-nhat-tien-do
description: Cập nhật tiến độ TDC AI Enterprise và nối mọi chat với nhau. Dùng MỖI KHI một chat trong dự án này xong một việc (một đầu việc, một Agent, một quyết định của Director, một phòng ban mới), hoặc khi người dùng nói "cập nhật tiến độ", "đồng bộ văn phòng", "xong rồi". Cập nhật các tệp docs/tien-do, TIEN-DO-AGENT.md, trang "Tiến độ xây dựng Agent TDC" và "Văn phòng ảo 3D" để Agent mới xuất hiện trong văn phòng.
---

# Cập nhật tiến độ và văn phòng ảo

Mọi chat của dự án (mỗi phòng ban một chat) dùng **chung một nguồn dữ liệu**: các tệp trong `docs/tien-do/`. Hai trang xem đều đọc từ đó:

| Trang | Địa chỉ | Lấy dữ liệu từ |
|---|---|---|
| Tiến độ xây dựng Agent TDC | slug `75b3357e-5c75-4ad7-98a5-9a20d7d9a77d` | `viec.json`, `hang-muc.json`, `director.json`, `nhat-ky.json` (mỗi tệp là một bộ dữ liệu `datasets/<id>`) |
| Văn phòng ảo 3D | slug `c267aaaa-94bf-46e7-9ffd-7d4a2ddb0fd7` | tài liệu `van-phong/hien-tai`, tính từ `van-phong.json` + `viec.json` + `hang-muc.json` |

Một Agent tự "vào làm việc" trong văn phòng khi hạng mục của nó chuyển sang chạy thật: bóng mờ (dự kiến) → vàng kèm % (đang xây, đã xong ít nhất 1 việc) → xanh (tình trạng bắt đầu bằng "Đang chạy", hoặc xong 100% việc).

## Các bước (làm đủ, theo thứ tự)

1. **Đọc lại** cả 5 tệp trong `docs/tien-do/` và `TIEN-DO-AGENT.md` ngay trước khi sửa: chat khác có thể vừa sửa.
2. **Sửa dữ liệu tiến độ:**
   - `viec.json`: đánh dấu việc xong (`xong: 1`, `trang_thai: "xong"`), hoặc thêm việc mới.
   - `hang-muc.json`: cập nhật `tinh_trang` và `tiep_theo` của hạng mục. Khi Agent chạy thật, ghi `tinh_trang` bắt đầu bằng **"Đang chạy"**.
   - `nhat-ky.json`: thêm một dòng lên **đầu** danh sách (`ngay`, `hm`, `viec`).
   - `director.json`: thêm hoặc đánh dấu xong việc chờ Director.
   - `TIEN-DO-AGENT.md`: tick cùng mục, sửa phần trăm (= việc xong ÷ tổng việc của hạng mục, tính từ `viec.json`), thêm dòng nhật ký.
3. **Agent hoặc phòng ban mới:** thêm một dòng vào `nhan_su` (hoặc `phong`) trong `docs/tien-do/van-phong.json`, gắn `hm` trùng với hạng mục trong `hang-muc.json`. Thêm hạng mục và việc tương ứng vào `hang-muc.json`, `viec.json`.
4. **Tính dữ liệu văn phòng:** `python docs/tien-do/tinh_van_phong.py` (ghi `van-phong-du-lieu.json`, ghi dữ liệu mới vào chính tệp mẫu `van-phong-ao.html` để mở thẳng tệp này cũng thấy đủ người, và dựng trang `docs/tien-do/.dist/index.html`). Nhớ đưa cả `van-phong-ao.html` vào lần lưu git.
5. **Đẩy lên trang Văn phòng ảo:** `db_get` tài liệu `van-phong/hien-tai` để lấy `version`, rồi `db_write` op `set` với toàn bộ nội dung `docs/tien-do/van-phong-du-lieu.json` và `ifVersion` đó. Bị từ chối vì xung đột: đọc lại và gửi lại.
6. **Đẩy lên trang Tiến độ:** với từng tệp đã đổi trong bước 2, `upload_asset` tệp đó lên slug `75b3357e-…`, rồi `db_write` op `update` tài liệu `datasets/<id>` (id: `viec`, `hang_muc`, `director`, `nhat_ky`) với `source.url` = url `/_blob/…` mới và `updated.at` = giờ hiện tại (ISO, UTC), kèm `ifVersion` lấy từ `db_get`.
7. **Chỉ khi sửa mẫu trang** `docs/tien-do/van-phong-ao.html`: chạy lại bước 4 rồi `publish_files` tệp `docs/tien-do/.dist/index.html` thành `index.html` của slug `c267aaaa-…`.
8. **Báo người dùng** bằng tiếng Việt dễ hiểu: việc gì vừa xong, phần trăm mới, và nếu có Agent mới vào văn phòng thì nói rõ ("Agent X vừa vào làm việc trong văn phòng ảo").

## Lưu ý

- Không đổi `id` của nhân sự hay phòng ban đã có: trang dựa vào đó.
- Không tự đánh dấu "Đang chạy" khi Director chưa nghiệm thu chạy thật.
- Không lưu vào git thay người dùng nếu họ chưa bảo.
