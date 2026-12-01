LAB3\_MaHoaKhoaCongKhai

Họ và Tên:LẠI THÀNH NHÂN

MSSV: 1150080151

Java 17 và Maven. Gồm RSA, ECC, RSA kết hợp AES, chữ ký ECDSA và lưu lịch sử vào SQL Server.

CÁCH CHẠY
Chạy Chay\_Lab3.cmd để mở menu (bài 3.1 chạy bằng Chay\_RSA\_Console.cmd).
Vào Kết nối SQL Server, giữ nguyên thông tin mặc định rồi bấm Test Connection.
Chọn bài, bấm Generate Keys, Encrypt, Decrypt (ECDSA thì Sign rồi Verify).
Bấm Xem lịch sử để xem bảng dbo.History.

BUILD
Chạy lệnh: mvn clean verify
Dùng NetBeans: mở project, chọn JDK 17 trở lên, chạy lớp week\_03.frm\_Menu.

KẾT QUẢ MONG ĐỢI
Giải mã đúng bản rõ ban đầu.
Dùng sai khóa hoặc sửa bản mã thì giải mã thất bại.
Chữ ký ECDSA đúng hiện VALID, sai hiện INVALID.

LƯU Ý
Mật khẩu lưu khóa từ 8 ký tự.
Không nộp kèm khóa riêng.
Chạy file 01\_Tao\_CSDL.sql để tạo database trước khi dùng.



