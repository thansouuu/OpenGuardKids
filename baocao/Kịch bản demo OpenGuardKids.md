# Kịch bản video demo OpenGuard Kids

Demo chạy bằng dòng lệnh. Video đi theo một câu chuyện: phụ huynh cài đặt, trẻ dùng máy, có chuyện phát sinh, hai bên trao đổi, cuối cùng là bảo vệ dữ liệu.

Ký hiệu: **[BB]** bắt buộc theo đề · **[NC]** nên có · **[CT]** điểm cộng · **[MR]** nhóm làm thêm.

## Phân công trình bày

Mỗi người thuyết trình và trả lời câu hỏi cho các cảnh mang tên mình. Bảng này là phân công cho buổi demo; phần ai viết mã nào xem ở nhật ký sử dụng AI.

| Người trình bày | Cảnh | Phần mạng phải nắm |
|---|---|---|
| **Hứa Phước Duy** | 5, 7, 8, 11 | Phân giải DNS cục bộ (cổng 53), SafeSearch, chặn DoH bằng tường lửa, phát hiện VPN, proxy, đổi DNS, gửi bù khi mất mạng |
| **Huỳnh Hải Đăng** | 3, 9, 12, 13, 15 | HTTPS và ghim chứng chỉ, ghép đôi, REST API, lệnh điều khiển qua WebSocket, bảo vệ tài khoản |
| **Trương Lâm Thành Danh** | 1, 2, 4, 6, 10, 14 | Sơ đồ mạng và các cổng (53, 8443, 5173, IPC 127.0.0.1:18153), đường đi của một yêu cầu từ máy con lên phụ huynh, trả lại DNS khi agent dừng |

## 0. Chuẩn bị trước khi quay

**Bố trí:** laptop chạy máy chủ và web (phụ huynh). Máy ảo Windows chạy agent và cửa sổ trẻ (máy của trẻ). Ghép hai màn hình cạnh nhau, gắn nhãn "Phụ huynh" và "Máy của con" để người xem không lẫn.

Agent chạy bằng dòng lệnh cần quyền quản trị, nên máy ảo đăng nhập tài khoản quản trị. Khi dùng thật, tài khoản của trẻ phải là tài khoản thường. Cảnh 11 dùng chính điều này để demo cảnh báo.

- [ ] Máy ảo có mã dự án bản mới nhất, đã tạo `agent\.venv`, cài `requirements.txt`, có Internet, đã tắt IPv6, đã chụp snapshot.
- [ ] Máy chủ và web cũng phải là bản mới nhất, cùng bản với agent.
- [ ] Xóa `agent\data` trên máy ảo để quay được cảnh ghép đôi.
- [ ] Laptop đã cấu hình gửi thư (`python -m app.services.mailer setup`). **Không quay file `backend\.env`.**
- [ ] Máy ảo có một chương trình chạy từ một file `.exe` (ví dụ Notepad++ portable, không dùng Notepad của Windows 11). Chép thành ba bản: tên gốc, `game.exe`, `minecraft.exe`.
- [ ] Điện thoại cùng mạng Wi-Fi.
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

Laptop, cửa sổ B (web HTTPS):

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

Máy ảo, cửa sổ D (cửa sổ trẻ, mở trong vòng 3 phút sau cửa sổ C):

```powershell
cd "<thư mục dự án>\agent"
& ".\.venv\Scripts\Activate.ps1"
$env:PYTHONUTF8 = 1
python -m tray_ui.Desktop_ui.desktop_ui
```

---

## Phần I. Bài toán và cách nhóm giải quyết

### Cảnh 1. Mở đầu — Danh

**Màn hình:** slide tên đề tài, ba thành viên, sáu nguyên tắc.

**Lời thoại:**
> Thưa thầy, con trẻ dùng máy tính để học, nhưng cũng rất dễ sa vào trò chơi hoặc gặp nội dung không phù hợp. Cấm hẳn thì không được, còn theo dõi lén thì làm mất lòng tin. Nhóm làm OpenGuard Kids theo hướng thứ ba: phụ huynh đặt giới hạn, còn trẻ biết rõ giới hạn đó, hiểu lý do và được lên tiếng. Suốt video, mong thầy để ý một điều: mỗi khi hệ thống chặn hay khóa, trẻ đều được cho biết vì sao.

### Cảnh 2. Kiến trúc — Danh

**Màn hình:** sơ đồ kiến trúc trong báo cáo.

**Lời thoại:**
> Hệ thống có hai phía. Trên máy của con có một agent chạy nền, lo đếm giờ, chặn ứng dụng, lọc web, và một cửa sổ để con xem. Phía phụ huynh là máy chủ FastAPI cùng trang web React. Hai phía chỉ nói chuyện qua mạng, nên phụ huynh quản lý được mà không cần ngồi vào máy con.

### Cảnh 3. Kết nối an toàn và ghép đôi [BB] — Đăng

**Thao tác:**

1. Cửa sổ A: chạy `gen_cert.py`, chỉ vào vân tay, khởi động máy chủ.
2. `curl.exe -s -m 4 http://127.0.0.1:8443/api/v1/health` → HTTP thường bị từ chối. `curl.exe -sk -D - -o NUL https://127.0.0.1:8443/api/v1/health` → chỉ các header bảo mật.
3. Web: mở `https://localhost:5173`, chỉ cảnh báo chứng chỉ → đăng ký, thử mật khẩu ngắn (bị từ chối) rồi đăng ký đúng.
4. Máy ảo: chạy agent với **vân tay sai** một ký tự → ghép thất bại → Ctrl+C.
5. Chạy lại với vân tay đúng → web tạo mã, tích ô đồng ý → nhập mã 8 ký tự vào cửa sổ trẻ.

**Lời thoại:**
> Trước khi quản lý được gì, phải trả lời câu hỏi: làm sao máy con biết đang nói chuyện với đúng máy chủ của bố mẹ? Mọi kết nối đều dùng HTTPS. Máy chủ đặt ở nhà nên nhóm dùng chứng chỉ tự ký, vì thế trình duyệt cảnh báo. Bù lại, agent ghim vân tay của chứng chỉ. Như thầy thấy, chỉ sai một ký tự là agent ngắt kết nối và không gửi gì đi. Vân tay đúng rồi, phụ huynh tạo mã ghép tám ký tự, dùng một lần, hết hạn sau mười phút, và phải tự tích đồng ý thu thập dữ liệu. Mật khẩu phụ huynh được băm bằng Argon2id, máy chủ không giữ mật khẩu gốc.

### Cảnh 4. Con nhìn thấy gì [BB] — Danh

**Thao tác:** chỉ biểu tượng khay → lướt cửa sổ trẻ: thời gian còn lại, hôm nay đã dùng gì, trang bị chặn, nhật ký đổi luật.

**Lời thoại:**
> Đây là màn hình của con. Biểu tượng ở khay luôn hiện để con biết phần mềm đang chạy. Con thấy còn bao nhiêu thời gian, đã dùng gì, trang nào bị chặn và bố mẹ vừa đổi luật gì, cùng bộ số liệu với phụ huynh. Nhóm gọi đây là minh bạch hai chiều.

## Phần II. Giữ con an toàn

### Cảnh 5. Lọc web [BB] [MR] — Duy

**Thao tác:**

1. Máy con mở `http://betting-sim-01.example.com` → trang giải thích chặn. CMD: `nslookup betting-sim-01.example.com` → `127.0.0.1`; `nslookup www.google.com` → địa chỉ SafeSearch.
2. Web: chặn `example.net`, gõ lý do "Tối nay mình tập trung làm bài nhé" → đợi tối đa 60 giây → máy con mở `http://example.net`, **lý do của bố mẹ hiện trên trang chặn**.
3. Web: thử chặn `chinhphu.vn` → bị từ chối.
4. Mở `baocao\Bảng phân loại OpenGuardKids.csv`, lướt nhanh. Chạy `python tools\acceptance\dns_acceptance.py --mode engine` → 50/50, 0/20.
5. `Get-NetFirewallRule -DisplayName "OGK-DoH-*" | Select DisplayName, Action`.

**Lời thoại:**
> Để lọc web mà không đọc nội dung con xem, agent tự làm máy phân giải tên miền ngay trên máy. Trang xấu được trỏ về một trang giải thích, công cụ tìm kiếm bị ép bật tìm kiếm an toàn. Phụ huynh tự chặn thêm và viết lý do, lời ấy hiện đúng trên máy con. Ngược lại, có những trang không ai được chặn, như cổng chính phủ hay tổng đài bảo vệ trẻ em 111, vì an toàn của trẻ đứng trên mọi luật. Bộ phân loại có 267 mục, khi thử chặn đủ 50 trên 50 tên miền và không chặn nhầm trang nào trong 20 trang học tập. Trình duyệt có thể gửi DNS mã hóa để đi vòng, nên nhóm chặn luôn đường đó bằng tường lửa Windows.

### Cảnh 6. Khi con không đồng ý [BB] — Danh

**Thao tác:** máy con mở `facebook.com` (bị chặn mặc định) → cửa sổ trẻ, bấm **Con nghĩ trang này bị chặn nhầm**, ghi lý do → web duyệt kèm lời nhắn → máy con mở được → trang yêu cầu trên web, bấm **Sửa lý do**, đổi lời nhắn → máy con thấy lời mới.

**Lời thoại:**
> Bộ lọc nào cũng có lúc sai, hoặc con có lý do chính đáng. Con không phải tìm cách lách mà gửi yêu cầu ngay trên máy. Bố mẹ đồng ý hay từ chối đều kèm một lời nhắn, viết chưa rõ thì sửa lại được. Điều nhóm muốn là biến việc chặn thành một cuộc trao đổi.

### Cảnh 7. Kiểm soát ứng dụng [BB] [NC] — Duy

**Thao tác:**

1. Web chặn chương trình demo, ghi lý do → mở bản tên gốc: bị đóng, hộp thoại hiện lý do → mở `game.exe`: vẫn bị đóng.
2. Web, **Luật dùng máy** → **Ngân sách theo nhóm ứng dụng**: Trò chơi = 1 → **Lưu ngân sách** → mở `minecraft.exe`, hơn 1 phút thì bị đóng, ứng dụng khác vẫn dùng được → đặt lại 45.

**Lời thoại:**
> Với ứng dụng, câu hỏi đầu tiên của một đứa trẻ lanh lợi là: đổi tên file thì sao? Vì vậy agent so cả mã băm của file, đổi tên vẫn bị nhận ra. Không phải thứ gì cũng cần cấm, nên phụ huynh có thể cho từng nhóm một ngân sách riêng. Ở đây trò chơi được một phút, hết thì chỉ trò chơi đóng, bài tập vẫn làm được.

## Phần III. Thời gian dùng máy

### Cảnh 8. Hạn mức và xin thêm giờ [BB] — Duy

**Thao tác:**

1. Web đặt hạn mức ngày thường, cuối tuần; đặt hôm nay còn khoảng **3 phút**.
2. Ghi số phút đã dùng → Win+L, đợi 1 phút (tua nhanh) → mở khóa, số phút không tăng.
3. Dùng tiếp → cảnh báo còn 1 phút → bấm **Xin thêm giờ** → ân hạn 60 giây → máy khóa → web **Duyệt** → đăng nhập lại, dùng tiếp.
4. Đặt lại 120 phút.

**Lời thoại:**
> Bây giờ đến thời gian. Agent chỉ tính lúc con thật sự dùng, khóa màn hình hay bỏ máy quá năm phút thì không tính, sai số khoảng 9,5 giây mỗi giờ. Gần hết giờ, con được báo trước ở mốc 10, 5 và 1 phút, rồi còn thêm 60 giây để lưu bài. Nhóm không muốn máy tắt ngang làm con mất bài. Cần thêm giờ thì con xin, bố mẹ duyệt từ xa.

### Cảnh 9. Lịch tuần và điều khiển từ xa [BB] — Đăng

**Thao tác:**

1. Web kéo chuột tô lịch tuần, chỉ giờ giới nghiêm.
2. Tô ô giờ hiện tại thành khóa → máy khóa → web bấm **+15 phút** → đăng nhập lại được trong 15 phút đó → bỏ khóa ô.
3. Bấm **Khóa máy ngay** → máy khóa → **Mở khóa máy**.
4. Lùi giờ Windows 3 tiếng → số phút không đổi, web nhận cảnh báo → chỉnh lại.

**Lời thoại:**
> Ngoài tổng số giờ, gia đình còn cần khung giờ, ví dụ khuya thì không dùng máy. Phụ huynh tô lên lịch tuần, đến giờ là máy khóa, đo được sau 2,16 giây. Nếu hôm đó con cần làm bài gấp, bố mẹ cộng 15 phút là mở được, hết 15 phút lại khóa theo lịch. Bố mẹ cũng khóa hoặc mở ngay được, lệnh tới máy sau khoảng một giây. Còn nếu con chỉnh lùi đồng hồ để kiếm thêm giờ thì không ăn thua, vì agent không tin đồng hồ Windows mà còn đối chiếu với máy chủ.

### Cảnh 10. Giúp con tự quản [CT] [MR] — Danh

**Thao tác:**

1. Web bật **Giờ tập trung** → mở trang giải trí, bị chặn → kết thúc.
2. Cửa sổ trẻ: con tự đặt một nhắc nhở, tự bấm tập trung 15 phút rồi dừng.
3. Web giao nhiệm vụ thưởng 15 phút → con bấm **Con đã xong** → web **Duyệt & thưởng**.
4. Đặt nhắc nghỉ 1 phút → lời nhắc hiện → đặt lại 0.
5. Web gửi lời nhắn khẩn → con trả lời **Cần nói chuyện** → chuông trên web.

**Lời thoại:**
> Đích đến không phải là bố mẹ canh mãi, mà là con dần tự quản. Nên con tự đặt nhắc nhở, tự bật giờ tập trung được. Làm xong việc nhà thì nhận giờ thưởng, có bố mẹ duyệt. Máy cũng nhắc con nghỉ mắt. Khi có việc gấp, bố mẹ gửi lời nhắn và biết con đã đọc, đã trả lời gì. Nhóm cố ý không làm cuộc gọi tự kết nối, vì dễ thành công cụ nghe lén.

## Phần IV. Khi có sự cố, và bảo vệ dữ liệu

### Cảnh 11. Mất mạng và lách luật [BB] [MR] — Duy

**Thao tác:**

1. Tắt máy chủ (cửa sổ A) → máy con vẫn chặn web, vẫn đếm giờ → bật lại → web hiện đủ số liệu.
2. Web chỉ cảnh báo "tài khoản có quyền quản trị" → máy ảo bật proxy trong Settings → khoảng 30 giây, hai bên nhận thông báo → tắt proxy.

**Lời thoại:**
> Thực tế mạng sẽ rớt, và trẻ sẽ tìm kẽ hở. Mất mạng, máy con vẫn giữ luật đã lưu và xếp hàng số liệu, có mạng lại thì gửi bù, không đếm trùng. Mất quá bảy ngày, máy vào chế độ an toàn: vẫn học được, giải trí bị giới hạn. Với các cách lách như VPN, proxy, đổi DNS, agent phát hiện và báo cho cả hai bên, không lén gỡ, vì xử lý thế nào là chuyện của gia đình. Cảnh báo tài khoản quản trị thầy thấy ở đây là thật, do máy ảo đang dùng tài khoản đó để demo.

### Cảnh 12. Phụ huynh xem lại [BB] [MR] — Đăng

**Thao tác:** web xem biểu đồ ngày và tuần, ứng dụng và tên miền dùng nhiều, số lần chặn → phần gợi ý → nhật ký đổi luật → **xuất CSV**, **in PDF** → mở web trên điện thoại `https://IP_LAPTOP:5173` → `python tools\demo_api.py <email> them-con "Bé Na"` → `python tools\demo_api.py <email> thiet-bi`.

**Lời thoại:**
> Cuối tuần bố mẹ cần một bức tranh chung, không phải từng cú bấm chuột. Báo cáo cho biết con dùng gì nhiều, bị chặn bao nhiêu lần, kèm gợi ý chỉnh luật theo quy tắc cố định, không dùng AI. Mỗi lần đổi luật đều ghi lại ai đổi, lúc nào, từ đâu. Trang web xem được trên điện thoại, và một phụ huynh quản lý được nhiều con, mỗi con nhiều máy.

### Cảnh 13. Bảo vệ tài khoản [BB] [CT] [MR] — Đăng

**Thao tác:**

1. Đăng ký tài khoản phụ, sai mật khẩu 5 lần → bị khóa.
2. Laptop (trong `backend`): `python scripts/set_role.py <email chính> admin` → đăng nhập lại → **Quản trị hệ thống** → mở khóa tài khoản phụ.
3. Bật **Xác thực 2 lớp**, quét QR → đăng nhập có mã 6 số.
4. **Quên mật khẩu?** → mở Gmail → bấm liên kết → nhập mã 6 số, đặt mật khẩu mới.

**Lời thoại:**
> Ai chiếm được tài khoản bố mẹ thì điều khiển được máy con, nên nhóm khóa tài khoản sau năm lần sai. Quản trị viên mở khóa được nhưng không đọc được dữ liệu của trẻ. Phụ huynh bật thêm xác thực hai lớp. Quên mật khẩu thì máy chủ gửi thư thật, liên kết dùng một lần trong 30 phút, và vẫn phải nhập mã hai lớp, để đặt lại mật khẩu không thành cửa sau.

### Cảnh 14. Dữ liệu của con [BB] — Danh

**Thao tác:**

1. Máy ảo: `icacls data` trong thư mục `agent`; mở `PRIVACY.md`.
2. Đóng cửa sổ D (Ctrl+C) → khoảng 3 phút (tua nhanh) agent tự dừng, web nhận thông báo, `ipconfig /all` thấy DNS đã trả lại.
3. Chạy lại agent và cửa sổ trẻ → web **Xóa toàn bộ dữ liệu của con tôi** → hai bên đã trống.
4. `python tools\demo_api.py <email> go-thiet-bi <device_id>` → máy con báo đã bị gỡ.

**Lời thoại:**
> Đây là dữ liệu của trẻ em nên nhóm thu càng ít càng tốt: không lưu địa chỉ trang đầy đủ, phím gõ hay ảnh màn hình. Dữ liệu trên máy được mã hóa, tự xóa sau 90 ngày, và phụ huynh xóa ngay được. Phần mềm cũng không chạy ẩn: tắt cửa sổ của con thì agent tự dừng và trả mạng về như cũ. Gỡ thiết bị thì con được báo rõ.

### Cảnh 15. Kết — Đăng

**Màn hình:** thư mục `tools\installer` → Task Manager, mức bộ nhớ của agent → chạy `python tests\test_agent_fixes.py` → bảng nghiệm thu trong báo cáo.

**Lời thoại:**
> Khi dùng thật, agent chạy như dịch vụ Windows, tự khởi động cùng máy. Nhóm đã đóng gói bộ cài một file cho máy không có Python. Bộ cài đang được kiểm thử tiếp nên hôm nay nhóm demo bằng dòng lệnh. Nhóm cũng nói thẳng hạn chế: trẻ có quyền quản trị thì vượt được, lọc DNS không chặn truy cập thẳng bằng địa chỉ IP và chưa lọc qua IPv6. Tóm lại, điều nhóm muốn gửi đến là: bảo vệ trẻ không nhất thiết phải giấu trẻ. Nhóm cảm ơn thầy đã theo dõi.

---

## Lưu ý khi quay

- Nói chậm, nói trước khi thao tác: người xem biết cần nhìn gì rồi mới thấy kết quả.
- Đoạn chờ (60 giây đổi chính sách, 3 phút tự dừng, gõ mã) thì tua nhanh khi dựng.
- Cảnh 8: khi máy khóa vì hết giờ, duyệt trên web trước rồi mới đăng nhập lại.
- Cảnh 9: bỏ khóa ô lịch trước khi quay tiếp.
- Cảnh 13: **tắt xác thực hai lớp sau khi quay**, vì `demo_api.py` ở cảnh 14 không đăng nhập được khi đang bật.
- Cảnh 15: xem số bộ nhớ trong Task Manager lúc chạy thử. Chạy qua Python có thể khác con số 12,9 MB trong báo cáo; nếu vượt 40 MB thì bỏ cảnh này và kiểm tra lại.
- Quay xong, dừng agent bằng Ctrl+C để DNS và tường lửa trở về bình thường.
