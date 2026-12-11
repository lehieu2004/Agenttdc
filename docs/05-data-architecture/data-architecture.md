# Data Architecture & Database Design — TDC AI Enterprise

**Phiên bản:** 1.0  
**Trạng thái:** Foundation Draft  
**Hệ quản trị dự kiến:** PostgreSQL + `pgvector`, S3-compatible object storage

## 1. Kiến trúc dữ liệu 3 tầng

```text
[1. RAW INTELLIGENCE]  -->  [2. VERIFIED KNOWLEDGE]  -->  [3. APPROVED KNOWLEDGE]
  (Dữ liệu gốc)               (Đã xác minh/chống trùng)     (Tri thức chính thức đã duyệt)
```

1. **RAW INTELLIGENCE:**
   - Tin tức, tài liệu, báo cáo, dữ liệu thị trường thu thập từ nguồn gốc.
   - Giữ nguyên nguồn, URL, thời gian công bố, thời gian sự kiện, thời gian thu thập và nội dung gốc.
2. **VERIFIED KNOWLEDGE:**
   - Dữ liệu đã kiểm tra nguồn, đối chiếu, xác minh, phân loại và loại bỏ trùng lặp (phân biệt tin mới với tin cũ đăng lại).
   - Agent được phép sử dụng tầng này để nghiên cứu; không bắt buộc Human Director duyệt từng bài báo gốc.
3. **APPROVED KNOWLEDGE:**
   - Báo cáo đã duyệt, nhận định đã duyệt, tài liệu nội bộ đã duyệt, nội dung chuẩn của TDC.
   - Chỉ được ghi nhận sau khi qua **Approval Engine** và được Human Director phê duyệt.

## 2. Các nhóm bảng Database dự kiến

| Nhóm | Bảng dự kiến | Mục đích |
|---|---|---|
| **Organization** | `departments`, `roles`, `permissions`, `users` | Quản lý cơ cấu, phân quyền RBAC, tách biệt quyền kỹ thuật & quyền duyệt. |
| **Agents** | `agents`, `agent_runs` | Đăng ký Agent, cấu hình quyền tool, lịch sử thực thi & chi phí/trạng thái. |
| **Tasks** | `tasks`, `task_assignments`, `task_results` | Giao việc từ AI COO / Human Director, theo dõi tiến độ và kết quả đầu ra. |
| **Approval** | `approval_requests`, `approval_history` | Lưu `version_id`, `approval_status`, `approval_scope`, người duyệt, thời điểm duyệt. |
| **Knowledge** | `knowledge_documents`, `knowledge_chunks` | Lưu tài liệu 3 tầng và vector embedding (`pgvector`) phục vụ truy xuất. |
| **Financial Intelligence** | `sources`, `news_items`, `report_citations` | Quản lý nguồn tin, tin tức chống trùng lặp và trích dẫn báo cáo ngày. |
| **Operations** | `audit_logs`, `notification_logs`, `workflow_runs` | Nhật ký kiểm toán bất biến, lịch sử gửi thông báo đa kênh, chạy n8n/workflow. |
| **Assets** | `asset_versions`, `published_assets` | Quản lý phiên bản sản phẩm và lịch sử phát hành theo `approval_scope`. |

## 3. Ràng buộc kỹ thuật bắt buộc cho Schema cuối cùng
- Mọi bảng phải có Primary Key (`id`), Foreign Key rõ ràng, Indexes cho truy vấn chính và Constraints toàn vẹn dữ liệu.
- `approval_history` và `audit_logs` thiết kế theo hướng **append-only** (không cho phép sửa/xóa từ tầng Agent).
- Chính sách lưu trữ & sao lưu (retention/backup policy) sẽ được chốt trước Giai đoạn 3 & 4.
