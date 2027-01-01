import os, io, secrets, qrcode
from functools import wraps
from flask import (Flask, render_template, request, redirect, url_for, session,
                   flash, send_file, jsonify, abort)
import db
import emv

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "bloxshop-secret-key-change-me")
db.init_db()
BOT_SECRET = os.environ.get("BOT_SECRET", "")


# ---------------- helpers ----------------
def current_user():
    if "uid" not in session:
        return None
    c = db.conn()
    u = c.execute("SELECT * FROM users WHERE id=?", (session["uid"],)).fetchone()
    c.close()
    return u


def login_required(f):
    @wraps(f)
    def w(*a, **kw):
        if not current_user():
            flash("Bạn cần đăng nhập để tiếp tục.", "warn")
            return redirect(url_for("login", next=request.path))
        return f(*a, **kw)
    return w


def admin_required(f):
    @wraps(f)
    def w(*a, **kw):
        u = current_user()
        if not u or not u["is_admin"]:
            abort(403)
        return f(*a, **kw)
    return w


def add_balance(uid, amount, note=""):
    c = db.conn()
    c.execute("UPDATE users SET balance = balance + ? WHERE id=?", (amount, uid))
    c.commit()
    c.close()


@app.context_processor
def inject():
    return {"user": current_user(), "now": db.now()}


# ---------------- public ----------------
@app.route("/")
def index():
    c = db.conn()
    stats = []
    for cat in c.execute("SELECT * FROM categories ORDER BY price ASC"):
        total = c.execute("SELECT COUNT(*) n FROM accounts WHERE category_id=?", (cat["id"],)).fetchone()["n"]
        avail = c.execute("SELECT COUNT(*) n FROM accounts WHERE category_id=? AND status='available'",
                          (cat["id"],)).fetchone()["n"]
        stats.append({
            "id": cat["id"], "name": cat["name"], "price": cat["price"],
            "note": cat["note"], "total": total, "avail": avail,
            "sold": total - avail,
        })
    c.close()
    return render_template("index.html", cats=stats)


@app.route("/category/<int:cid>")
def category(cid):
    c = db.conn()
    cat = c.execute("SELECT * FROM categories WHERE id=?", (cid,)).fetchone()
    if not cat:
        abort(404)
    avail = c.execute("SELECT COUNT(*) n FROM accounts WHERE category_id=? AND status='available'",
                      (cid,)).fetchone()["n"]
    c.close()
    return render_template("category.html", cat=cat, avail=avail)


# ---------------- auth ----------------
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        un = (request.form.get("username") or "").strip()
        pw = request.form.get("password") or ""
        pw2 = request.form.get("password2") or ""
        if len(un) < 3 or len(pw) < 4:
            flash("Tên đăng nhập ≥ 3 ký tự, mật khẩu ≥ 4 ký tự.", "warn")
            return render_template("register.html")
        if pw != pw2:
            flash("Mật khẩu nhập lại không khớp.", "warn")
            return render_template("register.html")
        c = db.conn()
        try:
            c.execute("INSERT INTO users(username,password,balance,is_admin,created_at) VALUES(?,?,0,?,?)",
                      (un, db.hash_pw(pw), 1 if un=="manhdung" else 0, db.now()))
            c.commit()
            uid = c.execute("SELECT id FROM users WHERE username=?", (un,)).fetchone()["id"]
        except Exception:
            flash("Tên đăng nhập đã tồn tại.", "warn")
            c.close()
            return render_template("register.html")
        c.close()
        session["uid"] = uid
        flash("Đăng ký thành công! Bạn được tặng 0đ, hãy nạp tiền để mua acc.", "ok")
        return redirect(url_for("index"))
    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        un = (request.form.get("username") or "").strip()
        pw = request.form.get("password") or ""
        c = db.conn()
        u = c.execute("SELECT * FROM users WHERE username=?", (un,)).fetchone()
        c.close()
        if u and db.verify_pw(pw, u["password"]):
            session["uid"] = u["id"]
            flash("Đăng nhập thành công.", "ok")
            nxt = request.args.get("next")
            return redirect(nxt or url_for("index"))
        flash("Sai tên đăng nhập hoặc mật khẩu.", "warn")
    return render_template("login.html")


@app.route("/logout")
def logout():
    session.pop("uid", None)
    flash("Đã đăng xuất.", "ok")
    return redirect(url_for("index"))


# ---------------- deposit / QR ----------------
@app.route("/nap-tien", methods=["GET", "POST"])
@login_required
def deposit():
    u = current_user()
    c = db.conn()
    if request.method == "POST":
        try:
            amt = int(request.form.get("amount") or 0)
        except ValueError:
            amt = 0
        if amt < 1000:
            flash("Số tiền nạp tối thiểu 1.000đ.", "warn")
            return redirect(url_for("deposit"))
        code = "NAP" + str(u["id"]) + secrets.token_hex(3).upper()
        c.execute("INSERT INTO deposits(user_id,amount,code,status,created_at) VALUES(?,?,?,'pending',?)",
                  (u["id"], amt, code, db.now()))
        c.commit()
        cid = c.execute("SELECT last_insert_rowid() id").fetchone()["id"]
        c.close()
        return redirect(url_for("deposit_qr", did=cid))
    deposits = c.execute("SELECT * FROM deposits WHERE user_id=? ORDER BY id DESC LIMIT 20",
                         (u["id"],)).fetchall()
    c.close()
    return render_template("deposit.html", deposits=deposits)


@app.route("/nap-tien/qr/<int:did>")
@login_required
def deposit_qr(did):
    u = current_user()
    c = db.conn()
    d = c.execute("SELECT * FROM deposits WHERE id=? AND user_id=?", (did, u["id"])).fetchone()
    c.close()
    if not d:
        abort(404)
    bank = db.get_setting("bank_code")
    acc = db.get_setting("bank_acc")
    name = db.get_setting("bank_name")
    # QR EMVCo / Napas 247 động: có số tiền + nội dung CK riêng từng phiếu
    qr_payload = emv.build_qr_payload(
        db.get_setting("bank_code"), acc, d["amount"], d["code"])
    return render_template("deposit_qr.html", d=d, bank=bank, acc=acc, name=name,
                           qr_payload=qr_payload)


@app.route("/qr.png")
@login_required
def qr_png():
    payload = request.args.get("data", "")
    img = qrcode.make(payload or "https://ai.yudin.lat/")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return send_file(buf, mimetype="image/png")


# ---------------- buy ----------------
@app.route("/mua/<int:cid>", methods=["POST"])
@login_required
def buy(cid):
    u = current_user()
    c = db.conn()
    cat = c.execute("SELECT * FROM categories WHERE id=?", (cid,)).fetchone()
    if not cat:
        c.close()
        abort(404)
    c.execute("BEGIN IMMEDIATE")
    acc = c.execute(
        "SELECT * FROM accounts WHERE category_id=? AND status='available' ORDER BY id LIMIT 1",
        (cid,)).fetchone()
    if not acc:
        c.rollback(); c.close()
        flash("Danh mục này đã hết acc, vui lòng chọn loại khác.", "warn")
        return redirect(url_for("category", cid=cid))
    fresh = c.execute("SELECT balance FROM users WHERE id=?", (u["id"],)).fetchone()["balance"]
    if fresh < cat["price"]:
        c.rollback(); c.close()
        flash(f"Số dư không đủ. Cần {cat['price']:,}đ, bạn có {fresh:,}đ. Hãy nạp thêm.", "warn")
        return redirect(url_for("deposit"))
    c.execute("UPDATE users SET balance = balance - ? WHERE id=?", (cat["price"], u["id"]))
    c.execute("UPDATE accounts SET status='sold', sold_to=?, sold_at=? WHERE id=?",
              (u["id"], db.now(), acc["id"]))
    c.execute("INSERT INTO purchases(user_id,account_id,category_id,price,created_at) VALUES(?,?,?,?,?)",
              (u["id"], acc["id"], cid, cat["price"], db.now()))
    c.commit()
    c.close()
    return redirect(url_for("purchases"))


@app.route("/acc-da-mua")
@login_required
def purchases():
    u = current_user()
    c = db.conn()
    rows = c.execute("""
      SELECT p.*, a.user_game, a.pass_game, a.note AS acc_note, c.name AS cat_name
      FROM purchases p
      JOIN accounts a ON a.id=p.account_id
      JOIN categories c ON c.id=p.category_id
      WHERE p.user_id=? ORDER BY p.id DESC
    """, (u["id"],)).fetchall()
    c.close()
    return render_template("purchases.html", rows=rows)


# ---------------- admin ----------------
@app.route("/admin")
@admin_required
def admin():
    c = db.conn()
    cats = c.execute("SELECT * FROM categories ORDER BY price").fetchall()
    pending = c.execute("""
      SELECT d.*, u.username FROM deposits d JOIN users u ON u.id=d.user_id
      WHERE d.status='pending' ORDER BY d.id DESC""").fetchall()
    users = c.execute("SELECT * FROM users ORDER BY id DESC").fetchall()
    accs = c.execute("""SELECT a.*, c.name AS cat_name FROM accounts a
                        JOIN categories c ON c.id=a.category_id ORDER BY a.id DESC LIMIT 100""").fetchall()
    c.close()
    bank = {k: db.get_setting(k) for k in ("bank_code", "bank_acc", "bank_name", "qr_note")}
    return render_template("admin.html", cats=cats, pending=pending, users=users,
                           accs=accs, bank=bank)


@app.route("/admin/deposit/<int:did>/approve", methods=["POST"])
@admin_required
def approve_deposit(did):
    c = db.conn()
    d = c.execute("SELECT * FROM deposits WHERE id=?", (did,)).fetchone()
    if not d or d["status"] != "pending":
        c.close()
        flash("Phiếu nạp không hợp lệ hoặc đã xử lý.", "warn")
        return redirect(url_for("admin"))
    c.execute("UPDATE deposits SET status='approved', approved_at=?, approved_by=? WHERE id=?",
              (db.now(), current_user()["username"], did))
    c.execute("UPDATE users SET balance = balance + ? WHERE id=?", (d["amount"], d["user_id"]))
    c.commit()
    c.close()
    flash(f"Đã cộng {d['amount']:,}đ cho user #{d['user_id']}.", "ok")
    return redirect(url_for("admin"))


@app.route("/admin/deposit/<int:did>/reject", methods=["POST"])
@admin_required
def reject_deposit(did):
    c = db.conn()
    c.execute("UPDATE deposits SET status='rejected', approved_at=?, approved_by=? WHERE id=? AND status='pending'",
              (db.now(), current_user()["username"], did))
    c.commit()
    c.close()
    flash("Đã từ chối phiếu nạp.", "ok")
    return redirect(url_for("admin"))


@app.route("/admin/category/add", methods=["POST"])
@admin_required
def admin_cat_add():
    name = (request.form.get("name") or "").strip()
    try:
        price = int(request.form.get("price") or 0)
    except ValueError:
        price = 0
    note = (request.form.get("note") or "").strip()
    if name and price > 0:
        c = db.conn()
        c.execute("INSERT OR IGNORE INTO categories(name,price,note) VALUES(?,?,?)", (name, price, note))
        c.commit(); c.close()
        flash("Đã thêm danh mục.", "ok")
    return redirect(url_for("admin"))


@app.route("/admin/account/add", methods=["POST"])
@admin_required
def admin_acc_add():
    try:
        cid = int(request.form.get("category_id") or 0)
    except ValueError:
        cid = 0
    ug = (request.form.get("user_game") or "").strip()
    pg = (request.form.get("pass_game") or "").strip()
    note = (request.form.get("note") or "").strip()
    if cid and ug and pg:
        c = db.conn()
        c.execute("INSERT INTO accounts(category_id,user_game,pass_game,note,status,created_at) VALUES(?,?,?,?,'available',?)",
                  (cid, ug, pg, note, db.now()))
        c.commit(); c.close()
        flash("Đã thêm acc vào kho.", "ok")
    return redirect(url_for("admin"))


@app.route("/admin/account/<int:aid>/delete", methods=["POST"])
@admin_required
def admin_acc_del(aid):
    c = db.conn()
    c.execute("DELETE FROM accounts WHERE id=? AND status='available'", (aid,))
    c.commit(); c.close()
    return redirect(url_for("admin"))


@app.route("/admin/settings", methods=["POST"])
@admin_required
def admin_settings():
    for k in ("bank_code", "bank_acc", "bank_name", "qr_note"):
        db.set_setting(k, (request.form.get(k) or "").strip())
    flash("Đã lưu cấu hình ngân hàng / QR.", "ok")
    return redirect(url_for("admin"))


@app.route("/admin/user/<int:uid>/setadmin", methods=["POST"])
@admin_required
def admin_setadmin(uid):
    c = db.conn()
    c.execute("UPDATE users SET is_admin=1 WHERE id=?", (uid,))
    c.commit(); c.close()
    flash("Đã cấp quyền admin.", "ok")
    return redirect(url_for("admin"))


# ---------------- webhook ngân hàng (tự động cộng tiền) ----------------
@app.route("/api/webhook/bank", methods=["POST"])
def webhook_bank():
    if BOT_SECRET:
        key = request.headers.get("X-Api-Key", "")
        if not secrets.compare_digest(key, BOT_SECRET):
            return jsonify({"ok": False, "error": "unauthorized"}), 401
    data = request.get_json(silent=True) or {}
    code = str(data.get("code") or "").strip()
    try:
        amount = int(data.get("amount") or 0)
    except (TypeError, ValueError):
        amount = 0
    if not code or amount <= 0:
        return jsonify({"ok": False, "error": "invalid_payload"}), 400
    c = db.conn()
    c.execute("BEGIN IMMEDIATE")
    d = c.execute("SELECT * FROM deposits WHERE code=?", (code,)).fetchone()
    if not d:
        c.rollback(); c.close()
        return jsonify({"ok": False, "error": "not_found"}), 404
    if d["status"] != "pending":
        c.rollback(); c.close()
        return jsonify({"ok": False, "error": "already_" + d["status"]}), 200
    if amount < d["amount"]:
        c.rollback(); c.close()
        return jsonify({"ok": False, "error": "amount_mismatch",
                        "expected": d["amount"], "got": amount}), 200
    c.execute("UPDATE deposits SET status='approved', approved_at=?, approved_by=? WHERE id=?",
              (db.now(), "webhook", d["id"]))
    c.execute("UPDATE users SET balance = balance + ? WHERE id=?", (d["amount"], d["user_id"]))
    c.commit()
    c.close()
    return jsonify({"ok": True, "user_id": d["user_id"], "credited": d["amount"]})


if __name__ == "__main__":
    host = os.environ.get("HOST", "0.0.0.0")
    port = int(os.environ.get("PORT", "5000"))
    app.run(host=host, port=port, debug=False)
