# Shop Blox Fruit - Web (Flask + SQLite)

Web shop bán acc Blox Fruit dùng chung schema `shop.db` với bot Telegram.
Tự cộng tiền khi admin duyệt mã nạp, mua tự nhả acc + trừ tiền, có đăng ký/đăng nhập.

---

## 1. Cấu trúc

```
shopweb/
├── web.py             # Flask app (routes)
├── db.py              # SQLite: users, accounts, txs, deposits
├── test_web.py        # Test end-to-end (14 bước)
├── templates/         # base, index, auth, history
├── static/style.css   # dark theme
├── requirements.txt   # Flask + gunicorn
├── Procfile           # Render / Railway / Heroku
├── render.yaml        # Deploy 1 click Render
├── Dockerfile         # Deploy container
├── start.sh           # Chạy local nhanh
├── .env.example       # Mẫu biến môi trường
└── .gitignore         # Chặn shop.db + .env
```

## 2. Chạy local (30 giây)

```bash
pip3 install -r requirements.txt
bash start.sh
```

Mở Chrome: `http://127.0.0.1:5000`

Hoặc thủ công:

```bash
export SHOP_SECRET="chuoi-bi-mat-bat-ky"
export ADMIN_KEY="khoa-admin-cua-ban"
python3 web.py
```

## 3. Truy cập từ điện thoại cùng mạng LAN

```bash
python3 -c "import web; web.app.run(host='0.0.0.0', port=5000)"
```

Lấy IP máy: `hostname -I` (Linux/Termux) hoặc `ipconfig` (Windows).
Trên điện thoại mở `http://<IP-may-tinh>:5000`.

---

# ĐƯA LÊN GITHUB (3 cách)

## Cách A - Render.com (khuyến nghị, free, có HTTPS sẵn)

### A1. Đẩy code lên GitHub

```bash
cd shopweb
git init
git add .
git commit -m "Shop Blox Fruit web"
git branch -M main
git remote add origin https://github.com/<ten-ban>/<ten-repo>.git
git push -u origin main
```

Nếu bị hỏi mật khẩu: dùng **Personal Access Token** (GitHub → Settings → Developer settings → Personal access tokens → Tokens (classic) → Generate new token → tick `repo`), nhập token vào chỗ mật khẩu.

### A2. Deploy trên Render

1. Vào https://dashboard.render.com → **New +** → **Web Service**
2. **Connect GitHub** → chọn repo `<ten-ban>/<ten-repo>`
3. Điền:
   - **Name**: `shopweb-bloxfruit`
   - **Region**: Singapore
   - **Runtime**: Python 3
   - **Build Command**: `pip install -r requirements.txt`
   - **Start Command**: `gunicorn web:app --bind 0.0.0.0:$PORT --workers 1 --threads 4 --timeout 60`
   - **Plan**: Free
4. **Environment Variables** (tab Environment):
   - `SHOP_SECRET` = chuỗi random dài (bấm Generate)
   - `ADMIN_KEY` = khoá admin của bạn (tự đặt)
   - `PYTHON_VERSION` = `3.12.3`
5. **Create Web Service** → chờ ~2 phút
6. Render trả URL: `https://shopweb-bloxfruit.onrender.com`
7. Mở bằng Chrome → xong.

> **Lưu ý quan trọng về dữ liệu:** gói Free của Render **không có ổ đĩa cố định**, `shop.db` sẽ **mất mỗi lần deploy lại / service sleep**. Muốn giữ dữ liệu:
> - Dùng gói trả phí + thêm **Disk** (mount `/var/data`), rồi đặt env `SHOP_DB=/var/data/shop.db`.
> - Hoặc chuyển sang Postgres (Render cũng có Postgres free) — cần sửa `db.py` dùng `psycopg2`.
> - Cách nhanh nhất: định kỳ backup `shop.db` ra chỗ khác.

### A3. Deploy 1 click bằng `render.yaml`

Repo đã có sẵn `render.yaml`. Trên Render: **New +** → **Blueprint** → chọn repo → Render tự đọc file và tạo service. Sau đó chỉ cần điền `ADMIN_KEY` trong tab Environment.

## Cách B - Railway.app

1. https://railway.app → **New Project** → **Deploy from GitHub repo** → chọn repo
2. Railway tự nhận `Procfile`. Nếu không, vào Settings → Start Command:
   `gunicorn web:app --bind 0.0.0.0:$PORT --workers 1 --threads 4`
3. Variables → thêm `SHOP_SECRET`, `ADMIN_KEY`
4. Deploy → Railway cấp domain `https://<ten>.up.railway.app`

Railway có **Volume** free: tạo Volume mount `/data`, đặt `SHOP_DB=/data/shop.db` để không mất dữ liệu.

## Cách C - Docker (VPS / máy chủ riêng)

```bash
docker build -t shopweb .
docker run -d -p 8080:8080 \
  -e SHOP_SECRET="chuoi-bi-mat" \
  -e ADMIN_KEY="khoa-admin" \
  -v $(pwd)/data:/data \
  -e SHOP_DB=/data/shop.db \
  --name shopweb shopweb
```

Mở: `http://<IP-VPS>:8080`

## Cách D - GitHub Pages?

**Không dùng được.** GitHub Pages chỉ host file tĩnh (HTML/CSS/JS), không chạy được Python/Flask.
Web shop này cần server → dùng Render/Railway/Docker như trên.
Nếu muốn chạy trên GitHub Pages thì phải viết lại toàn bộ thành static + gọi API riêng, không đáng.

---

## 4. Duyệt nạp để cộng tiền

### Thủ công (curl)

```bash
curl -X POST https://<domain-cua-ban>/admin/duyet \
  -H "Content-Type: application/json" \
  -d '{"code":"NAPXXXXXXXX","key":"khoa-admin-cua-ban"}'
```

Hoặc form:

```bash
curl -X POST https://<domain-cua-ban>/admin/duyet \
  -d "code=NAPXXXXXXXX&key=khoa-admin-cua-ban"
```

### Tự động qua webhook cổng thanh toán

SePay / Casso cho phép set webhook URL khi có tiền vào. Trỏ về:

```
https://<domain-cua-ban>/admin/duyet?key=<ADMIN_KEY>&code={noidung_chuyen_khoan}
```

Khi khách chuyển khoản ghi đúng mã nạp, tiền **tự cộng** không cần bấm gì.

---

## 5. Bảo mật (đọc trước khi public)

- `SHOP_SECRET` phải là chuỗi random dài ≥32 ký tự (đừng để mặc định).
- `ADMIN_KEY` đổi khỏi `admin123` **ngay lập tức**.
- `shop.db` chứa số dư + nội dung acc → `chmod 600`, backup thường xuyên, **không commit lên GitHub** (`.gitignore` đã chặn).
- Chạy HTTPS (Render/Railway tự cấp) — đừng public HTTP trần vì mật khẩu đi plaintext.
- Không đưa `shop.db` vào Git: `git status` kiểm tra trước khi `git push`.

---

## 6. Biến môi trường

| Biến | Bắt buộc | Mô tả |
|---|---|---|
| `SHOP_SECRET` | Có | Flask session key, random dài ≥32 ký tự |
| `ADMIN_KEY` | Có | Khoá duyệt nạp, đổi khỏi mặc định |
| `SHOP_DB` | Không | Đường dẫn DB (mặc định `shop.db` cạnh code) |
| `PORT` | Không | Port chạy, cloud tự cấp |

---

## 7. Chạy test

```bash
python3 test_web.py
```

Kết quả mong đợi: `ALL TESTS PASSED` (14 bước: đăng ký, đăng nhập, nạp, duyệt, mua, trừ tiền, nhả acc, hết acc, lịch sử, logout).
