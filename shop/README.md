# Shop Acc Blox Fruit (Flask + SQLite)

Web shop bán acc Blox Fruit tự động: khách nạp tiền qua QR → admin duyệt → số dư cộng → mua acc tự trừ tiền và nhả acc ngay.

## 1. Cài & chạy

```bash
cd shop
pip3 install -r requirements.txt
python3 web.py            # http://localhost:5000
```

Biến môi trường tùy chọn:

```bash
HOST=0.0.0.0 PORT=5000 python3 web.py
```

## 2. Tài khoản admin mặc định

| Tên | Mật khẩu |
|-----|----------|
| `admin` | `admin123` |

**Đổi mật khẩu ngay sau khi cài**: đăng nhập admin → sửa `shop.db` hoặc dùng mục *Người dùng* → cấp admin cho tài khoản khác rồi đăng xuất admin cũ.

## 3. Luồng hoạt động

1. Khách **Đăng ký** / **Đăng nhập**.
2. Vào **Nạp tiền** → nhập số tiền → hệ thống sinh **mã QR** + nội dung chuyển khoản (`NAP<id><random>`).
3. Khách chuyển khoản đúng số tiền + nội dung.
4. Admin vào `/admin` → mục **Phiếu nạp chờ duyệt** → bấm **✔ Cộng tiền** → số dư khách tăng ngay.
   (Nếu muốn tự động 100%, xem mục 5 bên dưới.)
5. Khách bấm **MUA NGAY** → hệ thống trừ tiền, lấy 1 acc `available` trong kho, đánh dấu `sold`, hiện acc ở trang **Acc đã mua**.

## 4. Trang admin (`/admin`)

- **Phiếu nạp chờ duyệt**: ✔ cộng tiền / ✖ từ chối
- **Cấu hình QR / Ngân hàng**: mã ngân hàng, số TK, chủ TK, ghi chú
- **Thêm danh mục**: tên + giá + ghi chú
- **Thêm acc vào kho**: chọn danh mục, nhập tài khoản game + mật khẩu/cookie
- **Kho acc**: xem/xóa acc còn trong kho
- **Người dùng**: cấp quyền admin

## 5. Cộng tiền tự động (tùy chọn)

Mặc định admin duyệt tay. Muốn **tự động cộng khi khách chuyển khoản**, có 2 cách:

**Cách A — Webhook ngân hàng (SePay / Casso / payOS):**

```bash
curl -X POST http://localhost:5000/api/webhook/bank \
  -H "Content-Type: application/json" \
  -H "X-Api-Key: <BOT_SECRET>" \
  -d '{"code":"NAP1AB12CD","amount":50000}'
```

Webhook sẽ tìm phiếu nạp có `code` đó, đúng số tiền, trạng thái `pending` → tự set `approved` + cộng tiền.

**Cách B — Cron kiểm tra thủ công:** dùng Cách A là chuẩn nhất.

Đặt `BOT_SECRET` trong biến môi trường để bảo vệ webhook (khuyến nghị mạnh).

## 6. Danh mục mặc định

| Danh mục | Giá |
|----------|-----|
| Acc Blox Fruit 19k | 19.000đ |
| Acc Blox Fruit 49k | 49.000đ |
| Acc Blox Fruit 99k | 99.000đ |

Thêm/sửa/xóa danh mục trong `/admin`.

## 7. Bảo mật

- Mật khẩu hash PBKDF2-SHA256 (120.000 vòng, salt riêng mỗi user).
- `SECRET_KEY` của Flask đang hardcode: **đổi trước khi deploy** (`export SECRET_KEY=...`).
- Mua acc dùng `BEGIN IMMEDIATE` → không race condition khi 2 khách mua cùng lúc.
- Nên chạy sau Nginx + HTTPS, không mở cổng 5000 trực tiếp ra internet.

## 8. Cấu trúc

```
shop/
├── db.py              # schema + hash mật khẩu + settings
├── web.py             # toàn bộ route Flask
├── requirements.txt
├── run.sh
├── shop.db            # SQLite (tự tạo)
├── templates/         # base, index, category, login, register,
│                      # deposit, deposit_qr, purchases, admin
└── static/            # style.css, app.js
```
