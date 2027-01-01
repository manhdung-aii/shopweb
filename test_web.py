"""Test end-to-end web shop qua Flask test_client."""
import os
import tempfile

os.environ["SHOP_DB"] = os.path.join(tempfile.mkdtemp(), "test_shop.db")
os.environ["ADMIN_KEY"] = "k-test"
os.environ["SHOP_SECRET"] = "secret-test"

import db  # noqa: E402
import web  # noqa: E402

db.init_db()
app = web.app
app.config["TESTING"] = True
c = app.test_client()

# 1. Trang chu hien catalog 19k / 49k
r = c.get("/")
assert r.status_code == 200, r.status_code
html = r.get_data(as_text=True)
assert "19,000" in html and "49,000" in html, "thieu danh muc gia"

# 2. Chua dang nhap -> mua bi chuyen ve /login
r = c.post("/mua", data={"price": "19000"})
assert r.status_code == 302 and "/login" in r.headers["Location"], r.headers

# 3. Dang ky
r = c.post("/register", data={"username": "khach1", "password": "matkhau1"}, follow_redirects=True)
assert r.status_code == 200
assert "khach1" in r.get_data(as_text=True)

# 4. Dang ky trung ten -> loi
c2 = app.test_client()
r = c2.post("/register", data={"username": "khach1", "password": "matkhau1"})
assert "đã tồn tại" in r.get_data(as_text=True)

# 5. Dang nhap sai mat khau -> loi
r = c2.post("/login", data={"username": "khach1", "password": "saimatkhau"})
assert "Sai tên đăng nhập" in r.get_data(as_text=True)

# 6. Mua khi so du 0 -> khong du tien
r = c.post("/mua", data={"price": "19000"}, follow_redirects=True)
assert "Số dư không đủ" in r.get_data(as_text=True)

# 7. Nap 50000 -> tao ma
r = c.post("/nap", data={"amount": "50000"}, follow_redirects=True)
assert "Mã nạp" in r.get_data(as_text=True)
conn = db.connect()
code = conn.execute("SELECT code FROM deposits ORDER BY id DESC LIMIT 1").fetchone()["code"]
conn.close()

# 8. Admin duyet sai key -> 403
r = c.post("/admin/duyet", data={"code": code, "key": "sai"})
assert r.status_code == 403, r.status_code

# 9. Admin duyet dung key -> cong tien
r = c.post("/admin/duyet", data={"code": code, "key": "k-test"}, follow_redirects=True)
assert "Đã cộng 50000đ" in r.get_data(as_text=True)

# duyet lai -> tu choi (chong duyet trung)
r = c.post("/admin/duyet", data={"code": code, "key": "k-test"}, follow_redirects=True)
assert "đã xử lý" in r.get_data(as_text=True)

conn = db.connect()
bal = conn.execute("SELECT balance FROM users WHERE username='khach1'").fetchone()["balance"]
assert bal == 50000, bal

# 10. Mua 19k -> tru tien, nha acc
r = c.post("/mua", data={"price": "19000"}, follow_redirects=True)
body = r.get_data(as_text=True)
assert "acc bloxfruit 19k" in body, "khong nha acc"
bal = conn.execute("SELECT balance FROM users WHERE username='khach1'").fetchone()["balance"]
assert bal == 31000, bal
sold = conn.execute("SELECT COUNT(*) c FROM accounts WHERE price=19000 AND sold=1").fetchone()["c"]
assert sold == 1, sold
avail = conn.execute("SELECT COUNT(*) c FROM accounts WHERE price=19000 AND sold=0").fetchone()["c"]
assert avail == 1, avail

# 11. Mua 49k khi con 31k -> khong du
r = c.post("/mua", data={"price": "49000"}, follow_redirects=True)
assert "Số dư không đủ" in r.get_data(as_text=True)

# 12. Mua not 19k con lai
r = c.post("/mua", data={"price": "19000"}, follow_redirects=True)
bal = conn.execute("SELECT balance FROM users WHERE username='khach1'").fetchone()["balance"]
assert bal == 12000, bal
# het acc 19k -> bao het
r = c.post("/mua", data={"price": "19000"}, follow_redirects=True)
assert "Hết acc" in r.get_data(as_text=True) or "Số dư không đủ" in r.get_data(as_text=True)

# 13. Lich su co DEPOSIT + BUY
r = c.get("/lichsu")
body = r.get_data(as_text=True)
assert "DEPOSIT" in body and "BUY" in body

# 14. Logout -> user None
r = c.get("/logout", follow_redirects=True)
assert "Đăng nhập" in r.get_data(as_text=True)

conn.close()
print("ALL TESTS PASSED")
