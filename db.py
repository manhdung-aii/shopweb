"""Lop truy cap SQLite dung chung schema voi bot Telegram."""
import hashlib
import hmac
import os
import secrets
import sqlite3
import time

DB_PATH = os.environ.get("SHOP_DB", os.path.join(os.path.dirname(__file__), "shop.db"))

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tg_id TEXT UNIQUE,
    username TEXT UNIQUE NOT NULL,
    pass_hash TEXT NOT NULL,
    salt TEXT NOT NULL,
    balance INTEGER NOT NULL DEFAULT 0,
    created_at INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS accounts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    price INTEGER NOT NULL,
    info TEXT NOT NULL,
    sold INTEGER NOT NULL DEFAULT 0,
    sold_to INTEGER,
    sold_at INTEGER
);
CREATE TABLE IF NOT EXISTS txs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    type TEXT NOT NULL,
    amount INTEGER NOT NULL,
    note TEXT,
    created_at INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS deposits (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    amount INTEGER NOT NULL,
    code TEXT UNIQUE NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending',
    created_at INTEGER NOT NULL,
    paid_at INTEGER
);
"""


def connect():
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_db():
    conn = connect()
    conn.executescript(SCHEMA)
    conn.commit()
    n = conn.execute("SELECT COUNT(*) c FROM accounts").fetchone()["c"]
    if n == 0:
        conn.executemany(
            "INSERT INTO accounts (price, info) VALUES (?, ?)",
            [
                (19000, "acc bloxfruit 19k #1 | level 1200 | fruit leopard"),
                (19000, "acc bloxfruit 19k #2 | level 800 | fruit dragon"),
                (49000, "acc bloxfruit 49k #1 | level 2500 | fruit kit+sanguine"),
                (49000, "acc bloxfruit 49k #2 | level 2400 | fruit dragon+venom"),
            ],
        )
        conn.commit()
    conn.close()


def hash_password(password: str, salt: str) -> str:
    return hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 120000).hex()


def register(username: str, password: str):
    if not username or len(username) < 3:
        return None, "Tên đăng nhập phải từ 3 ký tự."
    if not password or len(password) < 6:
        return None, "Mật khẩu phải từ 6 ký tự."
    salt = secrets.token_hex(16)
    conn = connect()
    try:
        cur = conn.execute(
            "INSERT INTO users (username, pass_hash, salt, balance, created_at) VALUES (?,?,?,0,?)",
            (username.lower(), hash_password(password, salt), salt, int(time.time())),
        )
        conn.commit()
        uid = cur.lastrowid
    except sqlite3.IntegrityError:
        conn.close()
        return None, "Tên đăng nhập đã tồn tại."
    conn.close()
    return uid, None


def login(username: str, password: str):
    conn = connect()
    row = conn.execute("SELECT * FROM users WHERE username = ?", (username.lower(),)).fetchone()
    conn.close()
    if not row:
        return None
    if not hmac.compare_digest(row["pass_hash"], hash_password(password, row["salt"])):
        return None
    return row["id"]


def get_user(uid):
    conn = connect()
    row = conn.execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone()
    conn.close()
    return row


def add_balance(uid, amount, note=""):
    if amount <= 0:
        return False
    conn = connect()
    conn.execute("UPDATE users SET balance = balance + ? WHERE id = ?", (amount, uid))
    conn.execute(
        "INSERT INTO txs (user_id, type, amount, note, created_at) VALUES (?,?,?,?,?)",
        (uid, "DEPOSIT", amount, note, int(time.time())),
    )
    conn.commit()
    conn.close()
    return True


def create_deposit(uid, amount):
    if amount <= 0:
        return None
    code = "NAP" + secrets.token_hex(4).upper()
    conn = connect()
    conn.execute(
        "INSERT INTO deposits (user_id, amount, code, status, created_at) VALUES (?,?,?,'pending',?)",
        (uid, amount, code, int(time.time())),
    )
    conn.commit()
    conn.close()
    return code


def confirm_deposit(code):
    conn = connect()
    row = conn.execute("SELECT * FROM deposits WHERE code = ?", (code,)).fetchone()
    if not row or row["status"] != "pending":
        conn.close()
        return False, "Mã nạp không hợp lệ hoặc đã xử lý."
    conn.execute("UPDATE deposits SET status='paid', paid_at=? WHERE code = ?", (int(time.time()), code))
    conn.execute("UPDATE users SET balance = balance + ? WHERE id = ?", (row["amount"], row["user_id"]))
    conn.execute(
        "INSERT INTO txs (user_id, type, amount, note, created_at) VALUES (?,?,?,?,?)",
        (row["user_id"], "DEPOSIT", row["amount"], "auto " + code, int(time.time())),
    )
    conn.commit()
    conn.close()
    return True, "Đã cộng %dđ." % row["amount"]


def catalog():
    conn = connect()
    rows = conn.execute(
        "SELECT price, COUNT(*) total, SUM(CASE WHEN sold=0 THEN 1 ELSE 0 END) avail "
        "FROM accounts GROUP BY price ORDER BY price"
    ).fetchall()
    conn.close()
    return rows


def buy(uid, price):
    """Mua 1 acc theo gia, tru tien va nha acc. Tra (ok, message)."""
    conn = connect()
    try:
        conn.execute("BEGIN IMMEDIATE")
        user = conn.execute("SELECT balance FROM users WHERE id = ?", (uid,)).fetchone()
        if not user:
            conn.rollback()
            return False, "Tài khoản không tồn tại."
        if user["balance"] < price:
            conn.rollback()
            return False, "Số dư không đủ. Cần %dđ, hiện có %dđ." % (price, user["balance"])
        acc = conn.execute(
            "SELECT id, info FROM accounts WHERE price = ? AND sold = 0 ORDER BY id LIMIT 1", (price,)
        ).fetchone()
        if not acc:
            conn.rollback()
            return False, "Hết acc loại này."
        now = int(time.time())
        conn.execute("UPDATE accounts SET sold=1, sold_to=?, sold_at=? WHERE id=?", (uid, now, acc["id"]))
        conn.execute("UPDATE users SET balance = balance - ? WHERE id = ?", (price, uid))
        conn.execute(
            "INSERT INTO txs (user_id, type, amount, note, created_at) VALUES (?,?,?,?,?)",
            (uid, "BUY", -price, "acc #%d" % acc["id"], now),
        )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
    return True, acc["info"]


def history(uid, limit=20):
    conn = connect()
    rows = conn.execute(
        "SELECT * FROM txs WHERE user_id = ? ORDER BY id DESC LIMIT ?", (uid, limit)
    ).fetchall()
    conn.close()
    return rows
