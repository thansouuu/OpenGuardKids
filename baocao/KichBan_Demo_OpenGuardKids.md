# Kịch bản video demo OpenGuard Kids (chạy bằng dòng lệnh, đầy đủ tính năng)

Ký hiệu: **[BB]** bắt buộc theo đề · **[NC]** nên có · **[CT]** có thì tốt / điểm cộng · **[MR]** nhóm làm thêm.

## 0. Chuẩn bị trước khi quay

**Bố trí:** laptop chạy máy chủ và web (phụ huynh). Máy ảo Windows chạy agent và cửa sổ trẻ (máy của trẻ). Quay hai màn hình cạnh nhau.

Chạy agent bằng dòng lệnh cần quyền quản trị, nên máy ảo đăng nhập tài khoản quản trị. Khi dùng thật, tài khoản của trẻ phải là tài khoản thường. Agent sẽ tự cảnh báo điều này và video dùng luôn làm cảnh demo (cảnh 9).

**Làm sẵn**

- [ ] Máy ảo có mã dự án, đã tạo `agent\.venv` và cài `requirements.txt`; có Internet; đã tắt IPv6 trên card mạng; đã chụp snapshot.
- [ ] Xóa `agent\data` trên máy ảo để quay được cảnh ghép đôi.
- [ ] Laptop: đã cấu hình gửi thư (`python -m app.services.mailer setup`). **Không quay màn hình file `backend\.env`.**
- [ ] Trên máy ảo có một chương trình chạy trực tiếp từ một file `.exe` (ví dụ bản portable của Notepad++). Chép thành ba bản: tên gốc, `game.exe`, `minecraft.exe`. Đừng dùng Notepad của Windows 11 vì đó là ứng dụng Store.
- [ ] Điện thoại cùng mạng Wi-Fi (cảnh 18).
- [ ] Chạy thử trọn kịch bản một lần.

**Lệnh khởi động**

Laptop, cửa sổ A (máy chủ HTTPS):

```powershell
cd "<thư mục dự án>\backend"
& "..\agent\.venv\Scripts\Activate.ps1"
$env:PYTHONUTF8 = 1
python scripts/gen_cert.py --host IP_LAPTOP      # chép lại vân tay SHA-256
python -m uvicorn main:app --host 0.0.0.0 --port 8443 --ssl-certfile certs/cert.pem --ssl-keyfile certs/key.pem --no-proxy-headers
```

Laptop, cửa sổ B (web HTTPS, cho cả điện thoại):

```powershell
cd "<thư mục dự án>\frontend"
$env:OGK_WEB_HOST = "0.0.0.0"
npm run dev:https
```

Máy ảo, cửa sổ C (agent, PowerShell **Administrator**):

```powershell
cd "<thư mục dự án>\agent"
& ".\.venv\Scripts\Activate.ps1"
$env:PYTHONUTF8 = 1
$env:OGK_PINNED_CERT_SHA256 = "<vân tay>"
python service.py --run --server https://IP_LAPTOP:8443 --enforce --strict-acl --dns-port 53 --manage-dns --block-doh --verbose
```

Máy ảo, cửa sổ D (cửa sổ trẻ, mở trong vòng 3 phút sau lệnh trên):

```powershell
cd "<thư mục dự án>\agent"
& ".\.venv\Scripts\Activate.ps1"
$env:PYTHONUTF8 = 1
python -m tray_ui.Desktop_ui.desktop_ui
```

---

## Phần I. Giới thiệu và nền tảng

### Cảnh 1. Giới thiệu

**Màn hình:** slide tên đề tài, ba thành viên, sáu nguyên tắc NT1–NT6.

**Lời thoại:**
> Đề tài của nhóm là OpenGuard Kids, công cụ đồng hành giúp phụ huynh quản lý việc dùng máy tính của con, không phải phần mềm theo dõi lén. Sản phẩm theo sáu nguyên tắc: trẻ biết mình đang được hỗ trợ, chỉ thu thập tối thiểu dữ liệu, trẻ có tiếng nói, mọi hành động đều giải thích được, minh bạch hai chiều, và an toàn được ưu tiên tuyệt đối.

### Cảnh 2. Kiến trúc và công nghệ

**Màn hình:** sơ đồ kiến trúc và bảng công nghệ trong báo cáo.

**Lời thoại:**
> Hệ thống gồm bốn phần. Agent trên Windows viết bằng Python, lo đếm giờ, chặn ứng dụng và chạy DNS proxy. Cửa sổ của trẻ kèm biểu tượng khay, giao tiếp với agent qua địa chỉ nội bộ 127.0.0.1 có mã truy cập. Máy chủ viết bằng FastAPI, SQLite và SQLAlchemy. Web phụ huynh viết bằng React. Giữa agent và máy chủ có nhịp tim 60 giây, WebSocket cho lệnh khẩn, và hàng đợi để làm việc khi mất mạng.

### Cảnh 3. HTTPS với chứng chỉ tự ký [BB]

**Thao tác:**

1. Cửa sổ A: chạy `gen_cert.py`, chỉ vào dòng vân tay, khởi động máy chủ.
2. Cửa sổ khác trên laptop: `curl.exe -sk -D - -o NUL https://127.0.0.1:8443/api/v1/health` → chỉ các header `strict-transport-security`, `content-security-policy`.
3. `curl.exe -s -m 4 http://127.0.0.1:8443/api/v1/health` → HTTP thường bị từ chối.
4. Trình duyệt mở web `https://localhost:5173`, chỉ cảnh báo chứng chỉ tự ký.

**Lời thoại:**
> Mọi kết nối tới máy chủ dùng HTTPS với TLS 1.2 trở lên. Máy chủ đặt ở nhà nên nhóm dùng chứng chỉ tự ký, vì vậy trình duyệt cảnh báo. Để agent không bị máy chủ giả lừa, nhóm dùng ghim chứng chỉ: agent so vân tay SHA-256 của chứng chỉ nhận được với vân tay đã cấu hình, ngay sau bắt tay TLS và trước khi gửi bất kỳ token nào. Cookie đăng nhập có cờ HttpOnly, Secure và SameSite.

### Cảnh 4. Tài khoản phụ huynh [BB]

**Thao tác:** web đăng ký tài khoản → thử mật khẩu ngắn hơn 10 ký tự (bị từ chối) → đăng ký đúng.

**Lời thoại:**
> Mật khẩu tối thiểu mười ký tự và được băm bằng Argon2id, máy chủ không lưu mật khẩu gốc. Phiên đăng nhập hết hạn sau mười hai giờ, đăng xuất là hủy ngay trên máy chủ. Mọi thao tác ghi đều phải kèm mã chống giả mạo CSRF.

### Cảnh 5. Ghim chứng chỉ và ghép đôi [BB]

**Thao tác:**

1. Máy ảo chạy agent với **vân tay sai** (đổi một ký tự), nhập mã ghép → thất bại vì sai chứng chỉ. Dừng bằng Ctrl+C.
2. Chạy lại với vân tay đúng, mở cửa sổ trẻ.
3. Web tạo mã kết nối, tích ô đồng ý → nhập mã 8 ký tự vào cửa sổ trẻ.
4. Chỉ biểu tượng khay và thông báo lúc khởi động.

**Lời thoại:**
> Khi vân tay không khớp, agent đóng kết nối, không gửi gì đi. Với vân tay đúng, phụ huynh tạo mã ghép đôi tám ký tự, dùng một lần, hết hạn sau mười phút, và phải tự tích đồng ý thu thập dữ liệu theo Nghị định 13. Máy chủ cấp cho máy trẻ một token truy cập mười lăm phút và một token làm mới, gắn với đúng thiết bị đó. Biểu tượng khay luôn hiển thị để trẻ biết phần mềm đang chạy.

### Cảnh 6. Giao diện của trẻ và minh bạch hai chiều [BB]

**Thao tác:** lướt các thẻ trong cửa sổ trẻ: thời gian còn lại, hôm nay đã dùng gì, trang bị chặn, nhật ký đổi luật.

**Lời thoại:**
> Trẻ thấy còn bao nhiêu giờ, hôm nay đã dùng gì bằng ngôn ngữ đơn giản, trang nào bị chặn và phụ huynh đã đổi luật gì. Đây là cùng bộ số liệu mà phụ huynh xem.

## Phần II. Lọc web và ứng dụng

### Cảnh 7. Lọc web bằng DNS và SafeSearch [BB]

**Thao tác:**

1. Mở file `baocao\BangPhanLoai_OpenGuardKids.csv`.
2. Trình duyệt mở `http://betting-sim-01.example.com` → trang giải thích. Mở bản `https://` → cảnh báo chứng chỉ → trang giải thích.
3. CMD: `nslookup betting-sim-01.example.com` → `127.0.0.1`; `nslookup www.google.com` → địa chỉ SafeSearch.
4. Web: chặn một tên miền tự nhập, rồi cho phép một tên miền khác → đợi tối đa 60 giây → thử trên máy trẻ.
5. Cửa sổ trên laptop: `python tools\acceptance\dns_acceptance.py --mode engine` → 50/50 bị chặn, 0/20 chặn nhầm.

**Lời thoại:**
> Agent tự làm DNS proxy tại 127.0.0.1 cổng 53 và trỏ DNS của máy về đó, nên áp dụng cho mọi trình duyệt dùng DNS hệ thống mà không đọc nội dung truy cập. Chặn một tên miền thì chặn luôn mọi tên miền con. Có sáu nhóm phân loại: giáo dục, giải trí, mạng xã hội, trò chơi, không phù hợp lứa tuổi và chưa phân loại, với bảng 267 mục và bộ luật mặc định cho trẻ 6 đến 11 tuổi. Danh sách an toàn đứng đầu để không luật nào chặn nhầm trang học tập hay đường dây khẩn cấp. Công cụ tìm kiếm bị ép dùng SafeSearch bằng DNS. Trang HTTPS bị chặn có cảnh báo trước vì nhóm cố ý không cài chứng chỉ gốc giả vào máy trẻ. Kết quả đo: chặn đủ 50 trên 50 tên miền thử, không chặn nhầm trang nào trong 20 trang giáo dục. Tên miền trong demo là tên thử nghiệm, không có nội dung thật.

### Cảnh 8. Chặn DNS mã hóa bằng tường lửa [MR]

**Thao tác:** PowerShell trên máy ảo: `Get-NetFirewallRule -DisplayName "OGK-DoH-*" | Select DisplayName, Action`.

**Lời thoại:**
> Trình duyệt có thể gửi DNS qua HTTPS để đi vòng qua bộ lọc. Agent tạo luật Windows Firewall chặn cổng 443 tới các máy chủ DoH đã biết, cổng 853, và cổng 53 ra ngoài. Trình duyệt buộc phải quay về DNS của hệ thống. Dừng agent thì các luật này được gỡ sạch.

### Cảnh 9. Phát hiện lách luật [MR]

**Thao tác:** web mở thông báo "tài khoản có quyền quản trị" → trên máy ảo bật proxy hệ thống trong Settings → đợi khoảng 30 giây → thông báo trên cả hai bên → tắt proxy.

**Lời thoại:**
> Agent quét định kỳ bốn dấu hiệu: VPN, proxy, DNS bị đổi và tài khoản có quyền quản trị. Máy ảo này đang dùng tài khoản quản trị để chạy demo, và hệ thống đã cảnh báo đúng. Agent chỉ báo cho phụ huynh và nói rõ cho trẻ, không tự gỡ phần mềm, vì quyết định thuộc về gia đình.

### Cảnh 10. Yêu cầu của trẻ [BB]

**Thao tác:** trình duyệt máy trẻ mở `facebook.com` (bị chặn theo mặc định) → cửa sổ trẻ, phần trang bị chặn: chọn `facebook.com`, bấm **Con nghĩ trang này bị chặn nhầm** → web duyệt → đợi → máy trẻ mở được.

**Lời thoại:**
> Trẻ có tiếng nói. Trẻ cho rằng bị chặn nhầm thì gửi yêu cầu kèm lý do, phụ huynh duyệt hoặc từ chối, và trẻ luôn nhận được phản hồi.

### Cảnh 11. Ngân sách theo nhóm ứng dụng [NC]

**Thao tác:**

1. Web, trang **Luật dùng máy**, ô **Ngân sách theo nhóm ứng dụng**: đặt Trò chơi = 1 → **Lưu ngân sách**.
2. Máy trẻ mở `minecraft.exe`, dùng hơn 1 phút → ứng dụng nhóm trò chơi bị đóng, ứng dụng khác vẫn dùng được.
3. Đặt lại Trò chơi = 45 → **Lưu ngân sách**.

**Lời thoại:**
> Ngoài hạn mức chung, mỗi nhóm ứng dụng có ngân sách riêng và được đếm độc lập. Ở đây trò chơi được một phút, hết giờ thì chỉ trò chơi bị đóng.

### Cảnh 12. Chặn ứng dụng theo tên và mã băm [BB]

**Thao tác:** web thêm luật chặn chương trình demo (tên file gốc) → mở bản tên gốc, bị đóng kèm hộp thoại lý do → mở `game.exe`, vẫn bị đóng.

**Lời thoại:**
> Ứng dụng bị chặn sẽ bị kết thúc và hiện hộp thoại nêu lý do cùng người đặt luật, không im lặng. Trẻ đổi tên file cũng không qua được, vì agent đối chiếu cả mã băm SHA-256. Ngược lại, đổi tên trò chơi thành ứng dụng học tập cũng không được miễn trừ.

## Phần III. Quản lý thời gian

### Cảnh 13. Hạn mức, cảnh báo, ân hạn, xin thêm giờ [BB]

**Thao tác:**

1. Web đặt hạn mức ngày thường và cuối tuần; đặt hạn mức hôm nay thành **3 phút** (nếu đã dùng quá, đặt bằng số phút đã dùng cộng 3).
2. Máy trẻ mở một ứng dụng giải trí (tua nhanh) → cảnh báo còn 1 phút.
3. Lúc có cảnh báo, trẻ bấm **Xin thêm giờ** → hết giờ, ân hạn 60 giây → máy khóa.
4. Web bấm **Duyệt** → đăng nhập lại Windows, dùng tiếp được.
5. Đặt hạn mức lại 120 phút.

**Lời thoại:**
> Phụ huynh đặt hạn mức riêng cho ngày thường và cuối tuần. Agent chỉ đếm thời gian dùng thật: màn hình khóa hoặc không thao tác quá năm phút thì không tính, sai số đo được khoảng 9,5 giây mỗi giờ. Trẻ được cảnh báo trước 10, 5 và 1 phút, có 60 giây để lưu bài rồi máy mới khóa. Trẻ xin thêm giờ, phụ huynh duyệt từ xa.

### Cảnh 14. Chống chỉnh đồng hồ [BB]

**Thao tác:** ghi lại số phút đã dùng → lùi giờ Windows 3 tiếng → số phút không đổi, web nhận cảnh báo → chỉnh giờ về đúng.

**Lời thoại:**
> Agent dựa trên đồng hồ đơn điệu của hệ thống và đối chiếu với giờ máy chủ. Lùi giờ ba tiếng, hạn mức không tăng, và sự việc được ghi nhận, báo cho phụ huynh.

### Cảnh 15. Lịch tuần, khóa từ xa, cộng giờ [BB]

**Thao tác:**

1. Web kéo chuột tô lịch tuần; bật giờ giới nghiêm.
2. Tô ô giờ hiện tại thành khóa → máy khóa sau vài giây. **Bỏ khóa ô đó.**
3. Bấm **Khóa máy ngay** → máy khóa → bấm **Mở khóa máy**.
4. Bấm **+15 phút** → máy trẻ hiện thông báo.

**Lời thoại:**
> Lịch tuần có bảy ngày, mỗi ô ba mươi phút, tổng 336 ô. Ngoài khung cho phép máy bị khóa trong năm giây, đo được 2,16 giây. Lệnh khóa, mở khóa và cộng giờ đi qua WebSocket, tới máy trong vài giây (đo được khóa máy 1,2 giây, cộng giờ 3,47 giây). Thay đổi chính sách thường có hiệu lực trong 60 giây. Mỗi chính sách có số phiên bản và chữ ký HMAC-SHA256, agent từ chối chính sách bị sửa hoặc bị hạ phiên bản.

### Cảnh 16. Giờ tập trung, nhiệm vụ, nhắc việc, nhắc nghỉ, lời nhắn [CT] [MR]

**Thao tác:**

1. Web bắt đầu **Giờ tập trung** → mở trang giải trí, bị chặn → kết thúc sớm.
2. Web giao nhiệm vụ thưởng 15 phút → trẻ báo đã xong → web **Duyệt & thưởng**.
3. Web tạo nhắc việc → máy trẻ hiện đếm ngược. Đặt nhắc nghỉ 1 phút → lời nhắc hiện → đặt lại 0.
4. Web gửi lời nhắn khẩn → trẻ trả lời **Cần nói chuyện** → chuông thông báo trên web.

**Lời thoại:**
> Ngoài yêu cầu bắt buộc, nhóm làm thêm các tính năng giúp trẻ tự quản lý. Giờ tập trung chặn tạm giải trí, mạng xã hội và trò chơi, công cụ học tập vẫn dùng được. Nhiệm vụ thưởng giờ chỉ cộng giờ khi phụ huynh duyệt. Nhắc việc và nhắc nghỉ mắt chỉ nhắc, không khóa máy. Lời nhắn khẩn cho phụ huynh biết tin đã tới, đã đọc và trẻ trả lời gì. Nhóm cố ý không làm cuộc gọi tự kết nối vì có thể bị dùng để nghe lén.

## Phần IV. Vận hành, báo cáo, bảo mật

### Cảnh 17. Ngoại tuyến và đồng bộ [BB]

**Thao tác:** tắt máy chủ (cửa sổ A) → máy trẻ vẫn chặn web và đếm giờ, mở vài ứng dụng → bật lại máy chủ → web hiện đủ số liệu.

**Lời thoại:**
> Mất kết nối, agent vẫn áp chính sách đã lưu và giữ sự kiện trong hàng đợi. Có mạng lại thì gửi theo lô, mỗi sự kiện có khóa chống trùng nên không bị đếm hai lần. Nếu mất kết nối quá bảy ngày, máy chuyển sang chế độ an toàn: giữ lọc web và học tập, giới hạn giải trí. Nhóm chọn cách này thay vì mở hết hoặc khóa hết.

### Cảnh 18. Báo cáo, gợi ý, xuất file, điện thoại [BB] [MR]

**Thao tác:** web xem biểu đồ ngày và tuần, 10 ứng dụng, 10 tên miền, số lần chặn → **xuất CSV**, mở bằng Excel → **in PDF** → phần gợi ý điều chỉnh → nhật ký đổi luật → mở web bằng điện thoại `https://IP_LAPTOP:5173`.

**Lời thoại:**
> Phụ huynh xem thời lượng theo ngày, theo tuần, ứng dụng và tên miền dùng nhiều nhất, số lần bị chặn. Báo cáo xuất được ra CSV và PDF. Máy chủ gợi ý chỉnh luật từ số liệu bảy ngày theo quy tắc cố định, không dùng AI. Nhật ký kiểm toán ghi ai đổi, lúc nào, từ địa chỉ IP nào, giá trị cũ và mới. Web dùng được trên điện thoại.

### Cảnh 19. Xác thực hai lớp và quên mật khẩu [CT] [MR]

**Thao tác:**

1. Web bật **Xác thực 2 lớp**, quét mã QR → đăng xuất → đăng nhập có mã 6 số.
2. Đăng xuất → **Quên mật khẩu?** → mở Gmail trên laptop → bấm liên kết → nhập mã 6 số, đặt mật khẩu mới.

**Lời thoại:**
> Phụ huynh có thể bật xác thực hai lớp TOTP, mã đổi mỗi 30 giây và không dùng lại được. Quên mật khẩu thì máy chủ gửi thư thật qua SMTP. Liên kết dùng một lần, hết hạn sau 30 phút, cơ sở dữ liệu chỉ lưu bản băm. Máy chủ trả lời giống nhau dù email có tài khoản hay không, và tài khoản đã bật hai lớp vẫn phải nhập mã, nên đặt lại mật khẩu không thành đường vòng.

### Cảnh 20. Khóa tài khoản và vai trò quản trị [BB]

**Thao tác:**

1. Đăng ký một tài khoản phụ (ví dụ `thu@...`), nhập sai mật khẩu 5 lần → bị khóa 15 phút.
2. Laptop: `python scripts/set_role.py <email chính> admin` (chạy trong `backend`) → đăng nhập lại → trang **Quản trị hệ thống** → mở khóa tài khoản phụ.

**Lời thoại:**
> Sai mật khẩu năm lần thì tài khoản bị khóa mười lăm phút, kèm giới hạn tần suất theo địa chỉ IP. Hệ thống có ba vai trò: phụ huynh, trẻ chỉ được xem, và quản trị. Quản trị viên chỉ thấy số liệu chung và mở khóa tài khoản, không đọc được dữ liệu của trẻ. Mọi truy vấn đều kiểm tra quyền sở hữu nên phụ huynh này không xem được con của phụ huynh khác.

### Cảnh 21. Nhiều con, nhiều máy và bảo vệ dữ liệu [BB]

**Thao tác:**

1. Laptop: `python tools\demo_api.py <email> them-con "Bé Na"` → `python tools\demo_api.py <email> thiet-bi`.
2. Máy ảo: `icacls data` trong thư mục `agent` → chỉ SYSTEM và Administrators.
3. Mở `PRIVACY.md`.

Nếu đã bật xác thực hai lớp ở cảnh 19 thì tắt trước khi chạy `demo_api.py`.

**Lời thoại:**
> Một phụ huynh quản lý được nhiều con, mỗi con nhiều máy. Trên máy trẻ, token và khóa được mã hóa AES-256-GCM, khóa giải mã do Windows bảo vệ bằng DPAPI, thư mục dữ liệu chỉ SYSTEM và quản trị viên đọc được. Hệ thống chỉ ghi bảy trường cho mỗi sự kiện, tên miền ở cấp hai, không lưu URL, tiêu đề cửa sổ, phím gõ hay ảnh chụp màn hình.

### Cảnh 22. Không chạy ẩn [BB]

**Thao tác:** đóng hẳn cửa sổ D (Ctrl+C) → sau khoảng 3 phút (tua nhanh) agent tự dừng, web nhận thông báo, DNS máy ảo trở về bình thường (`ipconfig /all`).

**Lời thoại:**
> Sản phẩm không có chế độ ẩn. Nếu không hiển thị được biểu tượng cho trẻ thấy, agent báo phụ huynh rồi tự dừng và trả mạng về như cũ.

### Cảnh 23. Xóa dữ liệu và gỡ thiết bị [BB]

**Thao tác:** chạy lại agent và cửa sổ trẻ → web bấm **Xóa toàn bộ dữ liệu của con tôi** → kiểm tra web và cửa sổ trẻ đã trống → laptop: `demo_api.py <email> go-thiet-bi <device_id>` → máy trẻ báo đã bị gỡ.

**Lời thoại:**
> Dữ liệu tự xóa sau 90 ngày. Phụ huynh cũng có thể xóa toàn bộ ngay, cả trên máy chủ và trong bộ đệm của máy trẻ. Khi gỡ thiết bị, token bị thu hồi và trẻ được thông báo rõ.

### Cảnh 24. Cài đặt, kiểm thử, kết luận

**Màn hình:** thư mục `tools\installer`, script `agent\scripts\install_service.ps1`; chạy một bộ test (`python tests\test_agent_fixes.py`); bảng nghiệm thu trong báo cáo.

**Lời thoại:**
> Để triển khai thật, agent được thiết kế chạy như dịch vụ Windows dưới quyền SYSTEM, tự khởi động cùng máy và tự chạy lại khi lỗi. Nhóm có script cài dịch vụ và đã đóng gói bộ cài một file cho máy không có Python. Bộ cài còn đang được hoàn thiện nên video này chạy bằng dòng lệnh. Nhóm có bộ kiểm thử tự động và đã nghiệm thu các tiêu chí của đề. Hạn chế hiện tại: trẻ có quyền quản trị thì vượt được, lọc DNS không chặn truy cập thẳng bằng địa chỉ IP, chưa lọc DNS qua IPv6, và giao diện trẻ còn cần Internet để hiển thị đúng. Cảm ơn thầy và các bạn đã theo dõi.

---

## Lưu ý khi quay

- Cộng giờ lúc máy đang khóa do lịch tuần sẽ mở khung đó đúng số phút đã cộng, hết thì khóa lại (có cảnh báo trước).
- Khi đã hết hạn mức, nên để phụ huynh duyệt ngay lúc máy đang khóa rồi mới đăng nhập lại.
- Đăng nhập lại Windows xong, đừng mở ứng dụng giải trí khi chưa được cộng giờ, máy sẽ khóa lại (đúng thiết kế).
- Quay xong, dừng agent bằng Ctrl+C để DNS và tường lửa trở về bình thường.
