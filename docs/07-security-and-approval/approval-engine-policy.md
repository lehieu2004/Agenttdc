# Security & Approval Engine Policy — TDC AI Enterprise

**Phiên bản:** 1.0  
**Trạng thái:** Foundation Draft

## 1. Luồng phê duyệt chuẩn

```text
AI AGENT (DRAFT)
   |
   v
QUALITY CONTROL / AI CONTROLLER (IN_REVIEW)
   |
   v
DIRECTOR APPROVAL CENTER (Dashboard)
   |
   +---- APPROVE ---------> APPROVED ---> RELEASED (khi đủ điều kiện scope)
   |
   +---- REVISION REQUIRED -> REVISION_REQUIRED (quay lại chỉnh sửa -> version mới)
   |
   +---- REJECT ----------> REJECTED
```

## 2. Trạng thái phê duyệt hợp lệ
- `DRAFT`
- `IN_REVIEW`
- `APPROVED`
- `REVISION_REQUIRED`
- `REJECTED`
- `RELEASED`
- `SUPERSEDED`

## 3. Tám (08) điều kiện kỹ thuật bắt buộc
1. Mỗi sản phẩm đầu ra phải có `version_id` duy nhất.
2. Mỗi yêu cầu phê duyệt phải có `approval_status` hợp lệ.
3. Bắt buộc lưu định danh người duyệt (`approved_by`) và thời điểm duyệt (`approved_at`).
4. Bắt buộc lưu phạm vi duyệt (`approval_scope`), ví dụ: nội dung duyệt cho TikTok **không** mặc nhiên được duyệt cho YouTube.
5. Mọi thay đổi nội dung sau khi đã duyệt phải tạo `version_id` mới (`SUPERSEDED` bản cũ) và bắt buộc duyệt lại.
6. Nếu `approval_status` không xác định hoặc không phải `APPROVED`, hệ thống **cấm phát hành** (fail-closed).
7. **Agent không có quyền gọi API hoặc ghi DB để tự sửa `approval_status`** — kiểm soát ở tầng phân quyền kỹ thuật (RBAC + API guard + DB permission).
8. **Tách biệt quyền quản trị kỹ thuật (System Admin) và quyền duyệt nội dung (Human Director).**

## 4. Kênh giao tiếp & phê duyệt
- **Dashboard** là trung tâm quản trị và phê duyệt chính thức duy nhất.
- **Telegram, Email, Zalo** chỉ dùng để gửi thông báo, nhận yêu cầu đầu vào và cung cấp đường dẫn bảo mật về Dashboard. Không xây dựng 4 hệ thống phê duyệt độc lập.

## 5. Nguyên tắc bảo mật nền tảng
- Không lưu API key, token, mật khẩu trong mã nguồn hoặc Git (chỉ dùng biến môi trường / secret manager).
- Mọi hành động thay đổi trạng thái phê duyệt và phát hành phải ghi nhận vào `audit_logs`.
