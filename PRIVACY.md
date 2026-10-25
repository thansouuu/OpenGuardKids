# 🛡️ Chính Sách Quyền Riêng Tư & Tối Thiểu Hóa Dữ Liệu (`PRIVACY.md`)

> **Dự án:** OpenGuard Kids (OGK) – *"Người Bạn Đồng Hành"*  
> **Tuân thủ:** Nguyên tắc Đạo đức NT1–NT6, Mục F3 (Tối thiểu dữ liệu & Lược đồ 7 trường bắt buộc) và Nghị định 13/2023/NĐ-CP về Bảo vệ dữ liệu cá nhân.

---

## 1. Cam Kết "3 KHÔNG" Tuyệt Đối (Nguyên Tắc NT2)

OpenGuard Kids được thiết kế như một công cụ đồng hành minh bạch giữa Cha Mẹ và Trẻ Em, **tuyệt đối không phải phần mềm gián điệp**:
1. **KHÔNG chụp hoặc quay màn hình** (`NO Screenshots / Screen Recording`).
2. **KHÔNG ghi lại thao tác bàn phím hay nội dung tin nhắn** (`NO Keylogger / Chat Sniffing`).
3. **KHÔNG lưu đường dẫn URL đầy đủ hoặc tiêu đề cửa sổ ứng dụng** (`NO Full URL / Window Title`). Mọi địa chỉ truy cập đều được tự động cắt gọt ngay tại đầu vào về **tên miền cấp hai** (VD: `https://portal.fit.hcmus.edu.vn/login?id=123` $\rightarrow$ `hcmus.edu.vn`).

---

## 2. Lược Đồ Sự Kiện 7 Trường Bắt Buộc (Mục F3)

Bảng `events` trong cơ sở dữ liệu chỉ thu thập và lưu trữ đúng **7 trường dữ liệu nghiệp vụ** dưới đây. Bất kỳ trường dữ liệu nào nằm ngoài danh sách này đều bị từ chối tự động ở tầng kiểm tra lược đồ (`Pydantic extra="forbid"`):

| Trường dữ liệu (`events`) | Mục đích thu thập | Thời hạn lưu trữ | Ai được quyền xem |
| :--- | :--- | :--- | :--- |
| `ts` | Xác định thời điểm diễn ra hoạt động (Unix timestamp) để vẽ biểu đồ theo khung giờ/ngày/tuần | Tối đa 90 ngày (tự động xóa) | Phụ huynh & Trẻ (NT5) |
| `device_id` | Phân biệt hoạt động giữa các máy tính khác nhau của trẻ | Tối đa 90 ngày | Phụ huynh & Trẻ |
| `child_id` | Gắn kết dữ liệu với hồ sơ của trẻ thuộc quyền quản lý của phụ huynh | Tối đa 90 ngày | Phụ huynh & Trẻ |
| `type` | Phân loại 9 sự kiện chuẩn (`app_start`, `app_stop`, `domain_query`, `blocked_app`, `blocked_domain`, `quota_warning`, `locked`, `unlock_request`, `override_granted`) | Tối đa 90 ngày | Phụ huynh & Trẻ |
| `subject` | Tên ứng dụng (`.exe`) hoặc tên miền cấp hai để thống kê Top 10 ứng dụng/website | Tối đa 90 ngày | Phụ huynh & Trẻ |
| `duration_sec` | Tính tổng thời gian sử dụng thực tế và kiểm tra hạn mức (Quota) | Tối đa 90 ngày | Phụ huynh & Trẻ |
| `policy_id` | Đối chiếu sự kiện với phiên bản chính sách mà phụ huynh đã ban hành | Tối đa 90 ngày | Phụ huynh & Trẻ |

*(Lưu ý kỹ thuật: Khóa `idempotency_key` chỉ dùng nội bộ để chống ghi trùng bản ghi khi Agent đồng bộ lại sau khi mất mạng theo Mục 2.3).*

---

## 3. Cơ Chế Tự Động Làm Sạch 90 Ngày & Quyền Được Quên (Mục F3)

1. **Tự động xóa sau 90 ngày (`purge_expired_events_90d`):**
   - Ngay khi `OGK-Server` khởi động và định kỳ mỗi 6 giờ, tác vụ nền tự động xóa vĩnh viễn mọi bản ghi `events` có niên hạn vượt quá **90 ngày**.
2. **Nút "Xóa toàn bộ dữ liệu của con tôi" (`DELETE /api/v1/children/{child_id}/data`):**
   - Phụ huynh có thể bấm nút xóa bất cứ lúc nào trên Dashboard. Hệ thống sẽ xóa sạch toàn bộ lịch sử sự kiện và yêu cầu của trẻ trên máy chủ, đồng thời phát lệnh `WIPE_LOCAL_CACHE` qua WebSocket xuống máy tính của trẻ để xóa sạch bộ đệm SQLite cục bộ.
3. **Minh bạch hai chiều (Nguyên tắc NT5):**
   - Trẻ được cấp quyền xem màn hình *"Hôm nay em đã dùng gì"* với cùng bộ thống kê như phụ huynh, và được xem đầy đủ **Nhật ký thay đổi quy tắc (`audit_logs`)** gồm: *Ai đã thay đổi, vào lúc nào, từ địa chỉ IP nào, giá trị cũ và giá trị mới*.
