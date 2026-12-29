# Bài thực hành mạng cho Danh: bắt gói và kiểm chứng OpenGuard Kids

Làm trên máy ảo (máy của trẻ), máy chủ chạy trên laptop. Khởi động hệ thống theo mục 0 của `Kịch bản demo OpenGuardKids.md`. Cài Wireshark kèm Npcap và chọn hỗ trợ bắt gói loopback.

Mỗi bài lưu lại: tệp `.pcapng`, ảnh chụp màn hình, và 2–3 câu tự giải thích. Kết quả khác với "Cần thấy" thì ghi đúng cái mình thấy.

## Bài 1. DNS được phép và DNS bị chặn

1. Bắt đồng thời hai giao diện: **Adapter for loopback traffic capture** và card mạng đang dùng. Bộ lọc hiển thị: `dns`.
2. Chạy `ipconfig /flushdns`.
3. Chạy `nslookup www.wikipedia.org 127.0.0.1`, rồi `nslookup betting-sim-01.example.com 127.0.0.1`.

**Cần thấy:** cả hai truy vấn đi tới `127.0.0.1:53`. Tên được phép có thêm truy vấn đi ra DNS ngoài trên card mạng. Tên bị chặn được trả `127.0.0.1` ngay và không có truy vấn đi ra ngoài.

**Tự trả lời:** vì sao lọc ở DNS không cần đọc nội dung trang web?

## Bài 2. Bắt tay TLS với máy chủ

1. Bắt trên card mạng. Bộ lọc: `tcp.port == 8443`. Nếu chưa hiện là TLS thì chuột phải → Decode As → TLS.
2. Chạy `curl.exe -k --tls-max 1.2 https://IP_LAPTOP:8443/api/v1/health`.
3. Tìm Client Hello, Server Hello, Certificate.

**Cần thấy:** ba bước bắt tay TCP, rồi bắt tay TLS, sau đó dữ liệu chỉ còn là `Application Data` đã mã hóa. Lệnh ép TLS 1.2 vì ở TLS 1.3 gói Certificate bị mã hóa, không xem được.

**Tự trả lời:** ghim vân tay chứng chỉ chống được kiểu tấn công nào?

## Bài 3. Các cách lách

Chạy agent với `--manage-dns --block-doh`, thử từng cách và điền bảng.

| Cách thử | Lệnh hoặc thao tác | Bị chặn? | Chỉ cảnh báo? |
|---|---|---|---|
| Hỏi thẳng DNS ngoài | `nslookup betting-sim-01.example.com 8.8.8.8` | | |
| Bật proxy hệ thống | Settings → Proxy, đợi khoảng 30 giây | | |
| Đổi DNS card mạng | Đặt DNS thành `8.8.8.8`, đợi khoảng 30 giây | | |
| Truy cập bằng địa chỉ IP | Mở thẳng địa chỉ IP của một trang | | |

Xong thì tắt proxy, dừng agent bằng Ctrl+C và kiểm tra `ipconfig /all` thấy DNS đã trả lại.

## Sau khi làm xong

Thêm vào nhật ký của mình đúng những gì đã hỏi AI và đã làm, ghi đúng ngày thực hiện, kèm tên tệp `.pcapng` làm minh chứng.
