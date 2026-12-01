# Bộ đo nghiệm thu (tools/acceptance)

Bằng chứng số cho phần "Kiểm thử và đánh giá" của báo cáo. Bảng 17 tiêu chí nằm ở `frontend/readme.md` mục 3.

| Tệp | Việc |
|---|---|
| `dns_acceptance.py` | Đo F2/F4 về DNS: chặn >= 95% trong 50 tên miền, 0 dương tính giả trên 20 tên miền giáo dục, 5 điểm cuối DoH, SafeSearch, bảng phân loại >= 200 mục, HMAC từ chối chính sách bị sửa, chống hạ cấp phiên bản, độ trễ DNS (chế độ proxy) |
| `dnsq.py` | Hỏi nhanh DNS proxy của agent: `python tools/acceptance/dnsq.py [cổng] <tên miền>...` |
| `f1_quota_timing.py` | Đo F1 theo thời gian thật: hạn mức N phút (mặc định 3) -> cảnh báo -> hết hạn mức -> 60 giây ân hạn -> lệnh khóa. Agent thật, cửa sổ giải trí giả, hàm khóa giả (máy KHÔNG bị khóa). Kết quả `results/f1_quota_*.md` |
| `data/blocked_50.txt` | 50 tên miền mô phỏng cần chặn (gồm 4 tên miền con); chỉ dùng miền `example/test/invalid` |
| `data/education_20.txt` | 20 tên miền giáo dục (kèm `mail/classroom/docs.google.com`) để đo dương tính giả |
| `data/doh_5.txt` | 5 điểm cuối DNS-over-HTTPS |
| `results/` | Kết quả đã chạy (`dns_engine_*.md`, `dns_proxy_*.md`, `f1_quota_*.md`): ghi ngày giờ và tên máy |

## Cách chạy

```powershell
cd "E:\giáo trình\Mạng máy tính\OpenGuardKids"
& ".\agent\.venv\Scripts\Activate.ps1"
$env:PYTHONUTF8 = 1
python tools\acceptance\dns_acceptance.py --mode engine              # bộ luật trong tiến trình, không cần agent
python tools\acceptance\dns_acceptance.py --mode proxy --port 10053  # hỏi DNS proxy của agent đang chạy
python tools\acceptance\f1_quota_timing.py --minutes 3               # khoảng 4 phút; không khóa máy thật
```

Mã thoát 0 khi mọi tiêu chí đạt. Độ trễ ở chế độ proxy gồm cả truy vấn bị chặn (không đi upstream) và truy vấn được phép
(đi upstream), nên trung vị thấp hơn độ trễ thật của tên miền được phép.

## Quy tắc dữ liệu

Chỉ dùng địa chỉ công khai, an toàn (miền `example`, `test`, `invalid`, miền trường học, Google). **Không dùng và không
đính kèm tên miền nội dung người lớn thật**: nộp danh sách như vậy bị trừ điểm.

## Chưa có (cần máy ảo Windows)

Khóa máy THẬT theo hạn mức (`f1_quota_timing.py` mới đo đến lệnh khóa), khóa theo lịch tuần, sai số đếm giờ, lùi đồng hồ,
độ trễ lệnh khẩn, ACL, RAM agent, `nslookup`/trình duyệt khi DNS máy trỏ về agent. Xem `agent/readme.md` mục 2.
