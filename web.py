"""Web shop Blox Fruit - Flask app dung chung schema voi bot Telegram."""
import os

from flask import Flask, abort, flash, redirect, render_template, request, session, url_for

import db

app = Flask(__name__)
app.secret_key = os.environ.get("SHOP_SECRET", os.urandom(32).hex())
ADMIN_KEY = os.environ.get("ADMIN_KEY", "admin123")

# Khoi tao DB ngay khi import -> bat buoc khi chay duoi gunicorn/uwsgi (khong vao __main__)
db.init_db()


@app.context_processor
def inject_user():
    uid = session.get("uid")
    return {"user": db.get_user(uid) if uid else None}


@app.route("/")
def index():
    return render_template("index.html", title="Trang chủ", catalog=db.catalog())


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        uid, err = db.register(request.form.get("username", "").strip(), request.form.get("password", ""))
        if err:
            flash(err, "error")
            return render_template("auth.html", title="Đăng ký")
        session["uid"] = uid
        flash("Đăng ký thành công, đã đăng nhập.", "success")
        return redirect(url_for("index"))
    return render_template("auth.html", title="Đăng ký")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        uid = db.login(request.form.get("username", "").strip(), request.form.get("password", ""))
        if not uid:
            flash("Sai tên đăng nhập hoặc mật khẩu.", "error")
            return render_template("auth.html", title="Đăng nhập")
        session["uid"] = uid
        return redirect(url_for("index"))
    return render_template("auth.html", title="Đăng nhập")


@app.route("/logout")
def logout():
    session.pop("uid", None)
    return redirect(url_for("index"))


@app.route("/mua", methods=["POST"])
def mua():
    uid = session.get("uid")
    if not uid:
        return redirect(url_for("login"))
    try:
        price = int(request.form.get("price", 0))
    except ValueError:
        abort(400)
    ok, msg = db.buy(uid, price)
    flash(msg, "success" if ok else "error")
    return redirect(url_for("index"))


@app.route("/nap", methods=["POST"])
def nap():
    uid = session.get("uid")
    if not uid:
        return redirect(url_for("login"))
    try:
        amount = int(request.form.get("amount", 0))
    except ValueError:
        abort(400)
    if amount < 1000:
        flash("Số tiền nạp tối thiểu 1.000đ.", "error")
        return redirect(url_for("index"))
    code = db.create_deposit(uid, amount)
    flash("Mã nạp: %s (chờ duyệt cộng %dđ)." % (code, amount), "info")
    return redirect(url_for("index"))


@app.route("/lichsu")
def lichsu():
    uid = session.get("uid")
    if not uid:
        return redirect(url_for("login"))
    return render_template("history.html", title="Lịch sử", rows=db.history(uid))


@app.route("/admin/duyet", methods=["POST"])
def admin_duyet():
    """Admin duyet nap: gui code + key. Hoac cong thanh toan goi webhook vao day."""
    key = request.form.get("key") or request.headers.get("X-Admin-Key") or request.args.get("key")
    if key != ADMIN_KEY:
        abort(403)
    code = request.form.get("code", "").strip().upper()
    ok, msg = db.confirm_deposit(code)
    if request.accept_mimetypes.best == "application/json":
        return {"ok": ok, "msg": msg}
    flash(msg, "success" if ok else "error")
    return redirect(url_for("index"))


if __name__ == "__main__":
    db.init_db()
    app.run(host=os.environ.get("HOST", "127.0.0.1"), port=int(os.environ.get("PORT", 5000)), debug=False)
