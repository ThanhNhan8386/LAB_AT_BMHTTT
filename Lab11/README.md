# LAB 2 - Mã hóa đối xứng hiện đại

**Họ tên:** Lê Thanh Tịnh  
**MSSV:** 1150080160

## Cách chạy chương trình Java

1. Cài đặt JDK 17 và Maven.
2. Giải nén bài tập.
3. Mở Terminal tại thư mục `demo`.
4. Chạy lần lượt hai lệnh:

```bash
mvn clean compile
mvn exec:java
```

5. Chương trình sẽ hiện menu. Chọn bài muốn chạy.

## Chạy bài Python (AES-256-CBC)

1. Mở Terminal tại thư mục `demo/python`.
2. Cài thư viện:

```bash
py -m pip install -r requirements.txt
```

3. Chạy chương trình:

```bash
py aes_cbc_gui.py
```

## Kết nối SQL Server

Nếu muốn dùng chức năng đăng nhập và xem lịch sử:

1. Mở SQL Server Management Studio.
2. Chạy file `demo/sql/01_Tao_CSDL.sql`.
3. Chạy tiếp file `demo/sql/02_Tao_Tai_Khoan_SQL.sql`.
4. Mở chương trình và chọn **Kết nối SQL Server** để nhập thông tin kết nối.

---
Sinh viên: Lê Thanh Tịnh - 1150080160
