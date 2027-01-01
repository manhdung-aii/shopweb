# Deploy lên Render (không cần làm lại từ đầu)

## Nếu repo GitHub đã có code cũ của shop

Chỉ cần **copy đè** các file mới vào repo rồi push:

```bash
git clone https://github.com/<user>/<repo>.git
cd <repo>
cp -r /duong/dan/shop/* .
git add -A
git commit -m "update shop: QR Napas 247 + admin + render config"
git push
```

Render tự build lại. **Không cần tạo service mới**, **không cần cấu hình lại** (nếu service đã tồn tại).

## Nếu tạo service mới trên Render

1. Push code lên GitHub (nhánh `main`).
2. Render → **New** → **Blueprint** → chọn repo → Render đọc `render.yaml` và tự tạo Web Service.
   - Hoặc **New** → **Web Service**:
     - Build Command: `pip install -r requirements.txt`
     - Start Command: `gunicorn wsgi:app --bind 0.0.0.0:$PORT --workers 1 --threads 4 --timeout 60`
     - Env: `SECRET_KEY` (Render tự sinh), `BOT_SECRET` (nếu dùng webhook), `PYTHON_VERSION=3.10.12`

## Lưu ý dữ liệu SQLite trên Render

Render **xoá ổ đĩa ephemeral mỗi lần deploy/restart** → `shop.db` sẽ mất.

Chọn 1 trong 2 cách:

**Cách A — Render Persistent Disk (khuyến nghị):**
- Service → **Disks** → Add Disk: mount path `/var/data`, size 1 GB.
- Env: `DB_PATH=/var/data/shop.db`
- Code đã hỗ trợ `DB_PATH` (đọc trong `db.py`).

**Cách B — Postgres (nếu cần dữ liệu lớn):** không dùng `shop.db` nữa, phải sửa `db.py` sang `psycopg2` (mình chưa làm, chưa cần cho shop nhỏ).

## Env cần đặt

| Biến | Ý nghĩa |
|------|---------|
| `SECRET_KEY` | Khóa session Flask (Render tự sinh nếu dùng Blueprint) |
| `BOT_SECRET` | API key bảo vệ webhook `/api/webhook/bank` |
| `DB_PATH` | Đường dẫn file SQLite (khi dùng Persistent Disk) |
| `PYTHON_VERSION` | `3.10.12` |

## Kiểm tra sau khi deploy

```bash
curl -s -o /dev/null -w "%{http_code}\n" https://<service>.onrender.com/
```

Trả `200` là chạy. Đăng nhập `admin` / `admin123` → đổi mật khẩu ngay.

## Kiểm tra nhanh webhook

```bash
curl -X POST https://<service>.onrender.com/api/webhook/bank \
  -H "Content-Type: application/json" -H "X-Api-Key: <BOT_SECRET>" \
  -d '{"code":"NAP1AB12CD","amount":50000}'
```

## Ghi chú

- `--workers 1` là bắt buộc với SQLite (tránh lock `database is locked`).
- Free plan Render: service sleep sau ~15 phút không truy cập, request đầu tiên mất ~30s.
- `SECRET_KEY` phải đặt qua env, **không** hardcode.
