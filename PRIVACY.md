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

## 2b. Các Bảng Còn Lại Trên Máy Chủ

Mỗi trường đều có mục đích; trường không giải thích được mục đích thì không đưa vào lược đồ. "Đến khi xóa" nghĩa là còn đến lúc phụ huynh xóa trẻ/thiết bị/tài khoản (xóa dây chuyền) hoặc bấm "Xóa toàn bộ dữ liệu của con tôi" (với bảng gắn với trẻ). Mật khẩu, token và khóa bí mật **không bao giờ hiển thị** cho ai, kể cả phụ huynh.

**`users` (tài khoản phụ huynh)**

| Trường | Mục đích | Thời hạn | Ai xem |
| :--- | :--- | :--- | :--- |
| `email` | Đăng nhập, nhận thông báo và thư đặt lại mật khẩu | Đến khi xóa tài khoản | Chính phụ huynh |
| `password_hash` | Kiểm tra mật khẩu (Argon2id, không lưu mật khẩu gốc) | Như trên | Không ai |
| `full_name` | Hiển thị tên người thay đổi luật trong nhật ký cho trẻ (NT5) | Như trên | Phụ huynh, trẻ |
| `role` | Phân quyền (phụ huynh / quản trị) | Như trên | Hệ thống |
| `failed_login_attempts`, `locked_until` | Khóa tạm 15 phút sau 5 lần sai, chống dò mật khẩu | Xóa khi đăng nhập đúng | Hệ thống |
| `totp_secret` | Xác thực 2 lớp (mã hóa AES-GCM), rỗng nếu không bật | Đến khi tắt TOTP | Không ai |

**`children`, `devices`, `enrollment_codes`, `policies`**

| Trường | Mục đích | Thời hạn | Ai xem |
| :--- | :--- | :--- | :--- |
| `children.child_name` | Hiển thị hồ sơ trẻ (có thể đặt biệt danh) | Đến khi xóa | Phụ huynh, trẻ |
| `children.birth_year`, `age_group` | Áp bộ chính sách theo độ tuổi (preset 6–11) | Đến khi xóa | Phụ huynh |
| `children.child_view_token` | Cho trẻ mở trang "Hôm nay em đã dùng gì" chỉ đọc | Đến khi xóa | Hệ thống |
| `devices.device_name` | Phân biệt máy khi trẻ có nhiều máy | Đến khi thu hồi/xóa | Phụ huynh, trẻ |
| `devices.device_fingerprint` | Nhận ra cùng một máy khi ghép đôi lại | Như trên | Hệ thống |
| `devices.refresh_token_hash`, `shared_hmac_secret_enc` | Xác thực thiết bị, ký chính sách (băm / mã hóa) | Như trên | Không ai |
| `devices.is_online`, `last_heartbeat_at`, `policy_version_ack` | Hiện trạng thái máy, báo mất kết nối, biết máy đã nhận chính sách mới chưa | Ghi đè mỗi 60 giây | Phụ huynh, trẻ |
| `devices.entertainment_used_sec`, `study_used_sec` | Hiện số phút đã dùng hôm nay | Ghi đè mỗi 60 giây | Phụ huynh, trẻ |
| `devices.enforcing` | Cho phụ huynh biết máy đang khóa/chặn thật hay chỉ chạy chế độ thử | Ghi đè mỗi 60 giây | Phụ huynh, trẻ |
| `devices.is_revoked` | Từ chối token của thiết bị đã bị gỡ | Đến khi xóa trẻ/tài khoản | Hệ thống |
| `enrollment_codes.*` | Ghép đôi bằng mã 8 ký tự; `consent_confirmed` ghi nhận đồng ý của cha mẹ (NĐ 13/2023) | Mã hết hiệu lực sau 10 phút | Phụ huynh |
| `policies.*` | Luật thời gian, ứng dụng, lọc web; 4 trường mới: giải trí tối đa khi mất kết nối (NC-1), nhắc nghỉ mắt (NC-4) | Đến khi xóa trẻ | Phụ huynh, trẻ |

**`unlock_requests`, `audit_logs`**

| Trường | Mục đích | Thời hạn | Ai xem |
| :--- | :--- | :--- | :--- |
| `unlock_requests.request_type`, `subject`, `reason`, `status`, `parent_response_note` | Trẻ xin thêm giờ / mở trang và nhận phản hồi (NT3). `subject` là số phút hoặc tên miền cấp hai | Đến khi xóa dữ liệu của trẻ | Phụ huynh, trẻ |
| `audit_logs.actor_name`, `ip_address`, `action`, `old_value_json`, `new_value_json`, `timestamp` | Minh bạch ai đổi luật gì, lúc nào, từ đâu (F4, NT5) | Đến khi xóa trẻ | Phụ huynh, trẻ |
| `unlock_requests.reviewed_at`, `audit_logs.actor_id` | Thời điểm phụ huynh trả lời; tài khoản đã thực hiện thay đổi | Như hai dòng trên | Phụ huynh, trẻ |
| `children.parent_id`, `audit_logs.child_id`, `notifications.parent_id` và các cột mã định danh (`id`, `child_id`, `device_id`) | Liên kết bản ghi với đúng chủ sở hữu, phục vụ kiểm tra quyền và xóa dây chuyền | Theo bản ghi chứa nó | Hệ thống |

**Bảng của tính năng nâng cao**

| Bảng / trường | Mục đích | Thời hạn | Ai xem |
| :--- | :--- | :--- | :--- |
| `reminders.title`, `due_at`, `remind_before_json` | Nhắc nhở hạn chót **do phụ huynh tạo** (NC-4). Nhắc nhở trẻ tự đặt **chỉ lưu trên máy trẻ**, không lên máy chủ | Đến khi phụ huynh xóa, bấm "Xóa toàn bộ dữ liệu" hoặc xóa trẻ | Phụ huynh, trẻ |
| `tasks.title`, `reward_minutes`, `status`, `child_note`, `parent_note`, `claimed_device_id`, các mốc thời gian | Nhiệm vụ thưởng giờ (NC-7): trẻ báo xong, phụ huynh duyệt, cộng đúng máy đã báo | Đến khi phụ huynh xóa, bấm "Xóa toàn bộ dữ liệu" hoặc xóa trẻ | Phụ huynh, trẻ |
| `notifications.kind`, `message`, `device_id`, `created_at`, `read_at` | Báo phụ huynh khi có yêu cầu mới, nhiệm vụ xong, máy mất kết nối, đồng hồ bị chỉnh, agent bị tắt, chính sách hết hạn (NC-5). `device_id` để chống gửi lặp mỗi giờ | **90 ngày** (tự xóa) hoặc khi xóa dữ liệu của trẻ | Chính phụ huynh |
| `parent_messages.sender_name`, `text`, `reply_code`, `read_device_id`, các mốc thời gian | **Lời nhắn khẩn** một chiều của phụ huynh (chỉ chữ, tối đa 300 ký tự; không âm thanh, không hình ảnh). Trẻ trả lời bằng câu soạn sẵn. Nhật ký kiểm toán chỉ ghi mã tin, không ghi nội dung | **90 ngày** (tự xóa), khi bấm "Xóa toàn bộ dữ liệu của con tôi" hoặc xóa trẻ. Trên máy trẻ: xóa sau khi câu trả lời đã gửi tới máy chủ | Phụ huynh, trẻ |
| `password_resets.token_hash`, `expires_at`, `used_at` | Đặt lại mật khẩu (NC-11a). Chỉ lưu **băm SHA-256**, hạn 30 phút, dùng một lần | Tự xóa khi hết hạn | Không ai |
| `password_resets.user_id`, `failed_attempts` | Gắn yêu cầu với đúng tài khoản; hủy token khi nhập sai mã TOTP quá 5 lần | Tự xóa khi hết hạn | Không ai |
| `password_resets.requested_ip` | Ghi địa chỉ IP đã gửi yêu cầu đặt lại, để tra soát khi có lạm dụng | Tự xóa khi hết hạn | Không ai |

Nhắc nhở và nhiệm vụ **không đi qua bảng `events`**, nên không làm thay đổi lược đồ 7 trường ở mục 2. Thư điện tử (thông báo, đặt lại mật khẩu) chỉ gửi tới email của chính phụ huynh; khi chưa cấu hình SMTP, thư được ghi vào `backend/outbox/` trên máy chủ (không đưa lên git).

---

## 3. Cơ Chế Tự Động Làm Sạch 90 Ngày & Quyền Được Quên (Mục F3)

1. **Tự động xóa sau 90 ngày (`purge_expired_events_90d`):**
   - Ngay khi `OGK-Server` khởi động và định kỳ mỗi 6 giờ, tác vụ nền tự động xóa vĩnh viễn mọi bản ghi `events`, `notifications` và `parent_messages` có niên hạn vượt quá **90 ngày**, cùng các token đặt lại mật khẩu đã hết hạn.
2. **Nút "Xóa toàn bộ dữ liệu của con tôi" (`DELETE /api/v1/children/{child_id}/data`):**
   - Phụ huynh có thể bấm nút xóa bất cứ lúc nào trên Dashboard. Hệ thống sẽ xóa sạch toàn bộ lịch sử sự kiện, yêu cầu, thông báo, nhắc nhở, nhiệm vụ và lời nhắn khẩn của trẻ trên máy chủ, đồng thời phát lệnh `WIPE_LOCAL_CACHE` qua WebSocket xuống máy tính của trẻ để xóa sạch bộ đệm SQLite cục bộ. Máy đang tắt lúc đó vẫn xóa khi kết nối lại (kể cả khi máy chủ đã khởi động lại): mốc xóa được lấy từ nhật ký trong CSDL và gửi ở mỗi nhịp tim; máy chủ không nhận lại dữ liệu cũ hơn mốc này.
3. **Minh bạch hai chiều (Nguyên tắc NT5):**
   - Trẻ được cấp quyền xem màn hình *"Hôm nay em đã dùng gì"* với cùng bộ thống kê như phụ huynh, và được xem đầy đủ **Nhật ký thay đổi quy tắc (`audit_logs`)** gồm: *Ai đã thay đổi, vào lúc nào, từ địa chỉ IP nào, giá trị cũ và giá trị mới*.
