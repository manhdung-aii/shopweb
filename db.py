import sqlite3, os, hashlib, secrets, time
from datetime import datetime

DB = os.environ.get(
    "DB_PATH",
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "shop.db"),
)


def conn():
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    return c


def hash_pw(pw: str, salt: str = None) -> str:
    salt = salt or secrets.token_hex(8)
    h = hashlib.pbkdf2_hmac("sha256", pw.encode(), salt.encode(), 120000).hex()
    return f"{salt}${h}"


def verify_pw(pw: str, stored: str) -> bool:
    try:
        salt, h = stored.split("$", 1)
    except ValueError:
        return False
    return hashlib.pbkdf2_hmac("sha256", pw.encode(), salt.encode(), 120000).hex() == h


def now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


SCHEMA = """
CREATE TABLE IF NOT EXISTS users(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  username TEXT UNIQUE NOT NULL,
  password TEXT NOT NULL,
  balance INTEGER NOT NULL DEFAULT 0,
  is_admin INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS categories(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT UNIQUE NOT NULL,
  price INTEGER NOT NULL,
  note TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS accounts(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  category_id INTEGER NOT NULL,
  user_game TEXT NOT NULL,
  pass_game TEXT NOT NULL,
  note TEXT DEFAULT '',
  status TEXT NOT NULL DEFAULT 'available',
  sold_to INTEGER,
  sold_at TEXT,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS deposits(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL,
  amount INTEGER NOT NULL,
  code TEXT UNIQUE NOT NULL,
  status TEXT NOT NULL DEFAULT 'pending',
  created_at TEXT NOT NULL,
  approved_at TEXT,
  approved_by TEXT
);
CREATE TABLE IF NOT EXISTS purchases(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL,
  account_id INTEGER NOT NULL,
  category_id INTEGER NOT NULL,
  price INTEGER NOT NULL,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS settings(
  k TEXT PRIMARY KEY,
  v TEXT
);
"""

DEFAULT_CATS = [
    ("Acc Blox Fruit 19k", 19000, "Tài khoản ngẫu nhiên, có Fruit"),
    ("Acc Blox Fruit 49k", 49000, "Acc xịn, nhiều Fruit + Level cao"),
    ("Acc Blox Fruit 99k", 99000, "Acc VIP, full Fruit, tiền lớn"),
]


def init_db():
    c = conn()
    c.executescript(SCHEMA)
    for name, price, note in DEFAULT_CATS:
        c.execute("INSERT OR IGNORE INTO categories(name,price,note) VALUES(?,?,?)",
                  (name, price, note))
    for k, v in (("bank_code", "970454"), ("bank_acc", "1899ZP26217M5868601"),
                 ("bank_name", "ZaloPay / Napas 247"),
                 ("qr_note", "Chuyen khoan noi dung co ma nap, tien se cong tu dong")):
        c.execute("INSERT OR IGNORE INTO settings(k,v) VALUES(?,?)", (k, v))
    # admin mac dinh
    r = c.execute("SELECT id FROM users WHERE username='admin'").fetchone()
    if not r:
        c.execute("INSERT INTO users(username,password,balance,is_admin,created_at) VALUES(?,?,?,?,?)",
                  ("admin", hash_pw("admin123"), 0, 1, now()))
    c.commit()
    c.close()


def get_setting(k: str, default: str = "") -> str:
    c = conn()
    r = c.execute("SELECT v FROM settings WHERE k=?", (k,)).fetchone()
    c.close()
    return r["v"] if r else default


def set_setting(k: str, v: str):
    c = conn()
    c.execute("INSERT INTO settings(k,v) VALUES(?,?) ON CONFLICT(k) DO UPDATE SET v=excluded.v",
              (k, v))
    c.commit()
    c.close()


if __name__ == "__main__":
    init_db()
    print("DB ready:", DB)
