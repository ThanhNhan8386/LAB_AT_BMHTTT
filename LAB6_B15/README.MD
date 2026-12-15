# LAB 6 – AN TOÀN MẠNG VÀ GIÁM SÁT HỆ THỐNG

## 1. Thông tin sinh viên

| Thông tin | Nội dung |
|---|---|
| Họ và tên | Lại Thanh Nhân |
| MSSV | 1150080151 |
| Lớp | 11DH_CNPM2 |
| Học phần | Thực hành Bảo mật thông tin nâng cao |
| Bài thực hành | LAB 6 – Bài 15 |
| Ngày thực hiện | 15/12/2026 |

## 2. Giới thiệu

Bài thực hành tập trung vào các kiến thức về an toàn mạng, giao thức mạng và giám sát hệ thống bằng Python. Sinh viên xây dựng Web Server, quan sát các giao thức ARP, TCP, ICMP, kiểm tra trạng thái cổng và triển khai chương trình giám sát tài nguyên hệ thống kết hợp thông báo Telegram.

## 3. Công nghệ và công cụ sử dụng

- Python 3.12.
- Visual Studio Code.
- Windows 10/11.
- Npcap.
- Scapy.
- Requests.
- Psutil.
- Python Telegram Bot.
- Tkinter.
- Git và GitHub.

## 4. Nội dung thực hành

| Bài | Nội dung | Chức năng |
|---|---|---|
| 01 | Tạo Web Server | Xây dựng Web Server ba bậc, xử lý HTTP 200/404 và hiển thị HTML. |
| 02 | Đối chiếu IP và MAC Gateway | Sử dụng ARP và đối chiếu kết quả với lệnh arp -a. |
| 03 | Bắt gói TCP trên Loopback | Quan sát quá trình bắt tay ba bước SYN, SYN-ACK, ACK. |
| 04 | Kiểm tra cổng | Kiểm tra trạng thái OPEN, CLOSED và UNKNOWN trước và sau khi dừng Server. |
| 05 | Quan sát Ping và ICMP | Bắt gói Echo Request/Reply, thay đổi payload, tính lại checksum và lưu PCAP. |
| 06 | Giám sát hệ thống | Theo dõi CPU, RAM, Disk, Network, tiến trình và tạo thông báo Telegram hoặc Local. |
| Mở rộng | Tkinter và Disk Monitoring | Xây dựng giao diện Port Scanner và bổ sung thông số Disk vào thông báo. |

## 5. Cấu trúc thư mục

- **webserver/** — Web Server bậc 1, bậc 2 và bậc 3.
- **netscanner/** — Kiểm tra IP và MAC Gateway.
- **netcapture/** — Bắt và phân tích gói TCP.
- **portscanner/** — Kiểm tra trạng thái cổng TCP.
- **icmp/** — Bắt gói Ping và chỉnh sửa bản sao ICMP.
- **monitor/** — Giám sát hệ thống và thông báo Telegram.
- **mo_rong/** — Bài tập mở rộng với Tkinter.
- **hello.py** — Chương trình Python đầu tiên.
- **python_co_ban.py** — Biến, điều kiện, vòng lặp, hàm và ngoại lệ.
- **kiem_tra_moi_truong.py** — Kiểm tra môi trường thực hành.
- **requirements.txt** — Danh sách thư viện cần thiết.

## 6. Hướng dẫn cài đặt

Cài đặt Python 3.12, Visual Studio Code và Npcap.

Mở Terminal PowerShell tại thư mục chứa mã nguồn và thực hiện các lệnh:

    py -3.12 -m venv .venv
    .\.venv\Scripts\python.exe -m pip install -r requirements.txt
    .\.venv\Scripts\python.exe -m pip check

Kiểm tra môi trường:

    .\.venv\Scripts\python.exe .\kiem_tra_moi_truong.py

## 7. Hướng dẫn chạy chương trình

### Bài 01 – Web Server

    .\.venv\Scripts\python.exe .\webserver\webserver_b1.py
    .\.venv\Scripts\python.exe .\webserver\webserver.py
    .\.venv\Scripts\python.exe .\webserver\webserver-html.py

Chạy lần lượt từng Server, dừng Server trước khi chuyển sang bậc tiếp theo.

Địa chỉ truy cập: http://127.0.0.1:8080/

### Bài 02 – ARP Gateway

    .\.venv\Scripts\python.exe .\netscanner\network_scanner.py
    arp -a

### Bài 03 – TCP Capture

    .\.venv\Scripts\python.exe .\netcapture\network_capture.py

Giữ Web Server HTML đang chạy và truy cập đường dẫn /admin để tạo kết nối TCP.

### Bài 04 – Port Scanner

    .\.venv\Scripts\python.exe .\portscanner\port_scanner.py

### Bài 05 – ICMP

    .\.venv\Scripts\python.exe .\icmp\icmp_listen.py

Mở Terminal khác và thực hiện:

    ping 127.0.0.1 -n 3

Sau khi bắt gói thành công, chạy:

    .\.venv\Scripts\python.exe .\icmp\icmp_change.py

### Bài 06 – System Monitoring

    .\.venv\Scripts\python.exe .\monitor\monitor_b1.py
    .\.venv\Scripts\python.exe .\monitor\monitor.py

Thông báo qua Telegram:

    .\.venv\Scripts\python.exe .\monitor\get_chat_id.py
    .\.venv\Scripts\python.exe .\monitor\send_test.py
    .\.venv\Scripts\python.exe .\monitor\monitor-bot.py

Thực hành ngoại tuyến:

    .\.venv\Scripts\python.exe .\monitor\monitor-bot-offline.py

### Bài tập mở rộng

    .\.venv\Scripts\python.exe .\mo_rong\port_gui.py

## 8. Kết quả thực nghiệm giám sát hệ thống

| Mẫu | CPU | RAM | Disk | Byte gửi | Byte nhận |
|---|---:|---:|---:|---:|---:|
| 1 | 56.1% | 56.6% | 95.2% | 240662604 | 1277981473 |
| 2 | 37.6% | 56.4% | 95.2% | 240928637 | 1279939833 |
| 3 | 66.4% | 56.4% | 95.2% | 241214327 | 1281193031 |

Chương trình thu thập và ghi nhận đầy đủ ba mẫu giám sát. CPU thay đổi theo trạng thái hoạt động của hệ thống, trong khi RAM và dung lượng ổ đĩa tương đối ổn định.

## 9. Lưu ý bảo mật

- Chỉ thực hành trên Loopback và mạng riêng được phép quản lý.
- Không quét hoặc thử nghiệm trên hệ thống của người khác.
- Không phát gói ICMP đã chỉnh sửa lên mạng.
- Không công khai Telegram Bot Token và Chat ID.
- Không đưa môi trường .venv, file PCAP, log hoặc thông tin đăng nhập lên GitHub.

## 10. Tài liệu tham khảo

- Python: https://docs.python.org/3.12/
- Scapy: https://scapy.readthedocs.io/
- Npcap: https://npcap.com/guide/
- Psutil: https://psutil.readthedocs.io/
- Telegram Bot API: https://core.telegram.org/bots/api
- Visual Studio Code: https://code.visualstudio.com/

## 11. Kết luận

Qua bài thực hành, sinh viên nắm được nguyên lý hoạt động của các giao thức ARP, TCP, ICMP và HTTP, đồng thời vận dụng Python để xây dựng các công cụ kiểm tra mạng, giám sát hệ thống và tạo thông báo định kỳ.

Bài thực hành giúp củng cố kiến thức về an toàn mạng, lập trình Python và ứng dụng các công cụ giám sát trong thực tế.

---

**Thực hiện bởi: Lại Thanh Nhân – 1150080151 – 11DH_CNPM2**
