"""Per-customer API keys, rate limits, monthly quotas and usage metering (SQLite, stdlib only).

Keys are stored as SHA-256 hashes, so a leaked database does not leak working keys.
Manage them with the CLI:   python -m app.customers add|list|revoke|usage ...
"""
import hashlib
import os
import secrets
import sqlite3
import sys
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

DB_PATH = Path(os.getenv("DATA_DIR", "/data")) / "customers.db"
_lock = threading.Lock()
_conn: Optional[sqlite3.Connection] = None


@dataclass
class Customer:
    key_id: str            # sha256 of the key (never the key itself)
    name: str
    rate_per_min: int      # new (uncached) syntheses per minute
    monthly_chars: int     # 0 = unlimited
    allowed_voices: str = ""   # comma list; empty = all voices
    max_chars: int = 0          # per-request text limit; 0 = server default
    expires: float = 0.0        # epoch seconds; 0 = never
    user_id: int = 0            # >0 when the request came from a logged-in web account
    free: bool = False          # free web account (or its own key): the global free-tier caps apply
    owner_id: int = 0           # web user who owns this customer row (their own cloned voices are usable with it)


def _db() -> sqlite3.Connection:
    global _conn
    if _conn is None:
        DB_PATH.parent.mkdir(parents=True, exist_ok=True)
        _conn = sqlite3.connect(DB_PATH, check_same_thread=False, isolation_level=None)
        _conn.execute("PRAGMA journal_mode=WAL")
        _conn.executescript("""
            CREATE TABLE IF NOT EXISTS customers(
                key_id TEXT PRIMARY KEY, name TEXT NOT NULL, rate_per_min INTEGER NOT NULL,
                monthly_chars INTEGER NOT NULL, active INTEGER NOT NULL DEFAULT 1, created REAL NOT NULL);
            CREATE TABLE IF NOT EXISTS usage(
                key_id TEXT NOT NULL, month TEXT NOT NULL,
                chars INTEGER NOT NULL DEFAULT 0, requests INTEGER NOT NULL DEFAULT 0,
                synth INTEGER NOT NULL DEFAULT 0, PRIMARY KEY(key_id, month));
            CREATE TABLE IF NOT EXISTS users(
                id INTEGER PRIMARY KEY AUTOINCREMENT, phone TEXT UNIQUE NOT NULL, key_id TEXT NOT NULL,
                created REAL NOT NULL, last_login REAL NOT NULL);
            CREATE TABLE IF NOT EXISTS otps(
                phone TEXT PRIMARY KEY, code_hash TEXT NOT NULL, expires REAL NOT NULL, attempts INTEGER NOT NULL DEFAULT 0);
            CREATE TABLE IF NOT EXISTS otp_sent(phone TEXT NOT NULL, ip TEXT NOT NULL, ts REAL NOT NULL);
            CREATE TABLE IF NOT EXISTS sessions(
                token_hash TEXT PRIMARY KEY, user_id INTEGER NOT NULL, expires REAL NOT NULL);
            CREATE TABLE IF NOT EXISTS history(
                id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL, ts REAL NOT NULL, voice TEXT NOT NULL,
                speed REAL NOT NULL, pitch REAL NOT NULL, fmt TEXT NOT NULL, chars INTEGER NOT NULL, text TEXT NOT NULL);
            CREATE INDEX IF NOT EXISTS history_user ON history(user_id, id);
            CREATE TABLE IF NOT EXISTS user_voices(
                id TEXT PRIMARY KEY, user_id INTEGER NOT NULL, name TEXT NOT NULL, lang TEXT NOT NULL,
                ref_text TEXT NOT NULL DEFAULT '', secs REAL NOT NULL DEFAULT 0, created REAL NOT NULL,
                consent_ip TEXT NOT NULL DEFAULT '');
            CREATE INDEX IF NOT EXISTS user_voices_user ON user_voices(user_id);
            CREATE TABLE IF NOT EXISTS course_requests(
                id INTEGER PRIMARY KEY AUTOINCREMENT, created REAL NOT NULL, name TEXT NOT NULL, phone TEXT NOT NULL,
                course TEXT NOT NULL, level TEXT NOT NULL, mode TEXT NOT NULL, note TEXT NOT NULL DEFAULT '',
                ip TEXT NOT NULL DEFAULT '', handled INTEGER NOT NULL DEFAULT 0);
            CREATE TABLE IF NOT EXISTS api_keys(
                key_hash TEXT PRIMARY KEY, user_id INTEGER UNIQUE NOT NULL, last4 TEXT NOT NULL, created REAL NOT NULL);
        """)
        for col in ("allowed_voices TEXT NOT NULL DEFAULT ''", "max_chars INTEGER NOT NULL DEFAULT 0",
                    "expires REAL NOT NULL DEFAULT 0", "note TEXT NOT NULL DEFAULT ''"):
            try:
                _conn.execute(f"ALTER TABLE customers ADD COLUMN {col}")
            except sqlite3.OperationalError:
                pass                                    # column already there
        try:
            _conn.execute("ALTER TABLE users ADD COLUMN display TEXT NOT NULL DEFAULT ''")
        except sqlite3.OperationalError:
            pass
        try:
            _conn.execute("ALTER TABLE user_voices ADD COLUMN shared INTEGER NOT NULL DEFAULT 0")   # 1 = usable by every user
        except sqlite3.OperationalError:
            pass
    return _conn


def reset_for_tests(path: Path):
    global _conn, DB_PATH
    DB_PATH, _conn = path, None


def hash_key(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()


def month_now() -> str:
    return time.strftime("%Y-%m", time.gmtime())


def lookup(key: str) -> Optional[Customer]:
    with _lock:
        row = _db().execute("SELECT key_id,name,rate_per_min,monthly_chars,allowed_voices,max_chars,expires FROM customers "
                            "WHERE key_id=? AND active=1 AND (expires=0 OR expires>?)", (hash_key(key), time.time())).fetchone()
    return Customer(*row) if row else None


def is_expired(key: str) -> bool:
    """True when the key exists, is active, but its expiry date has passed."""
    with _lock:
        row = _db().execute("SELECT 1 FROM customers WHERE key_id=? AND active=1 AND expires>0 AND expires<=?",
                            (hash_key(key), time.time())).fetchone()
    return bool(row)


def get_by_id(key_id: str) -> Optional[Customer]:
    with _lock:
        row = _db().execute("SELECT key_id,name,rate_per_min,monthly_chars,allowed_voices,max_chars,expires FROM customers "
                            "WHERE key_id=? AND active=1 AND (expires=0 OR expires>?)", (key_id, time.time())).fetchone()
    return Customer(*row) if row else None


def usage_month(key_id: str) -> tuple[int, int]:
    """(characters, requests) used this month."""
    with _lock:
        row = _db().execute("SELECT chars,requests FROM usage WHERE key_id=? AND month=?", (key_id, month_now())).fetchone()
    return (row[0], row[1]) if row else (0, 0)


def charge(c: Customer, chars: int, synthesized: bool) -> bool:
    """Record a request. Returns False (and records nothing) if it would exceed the monthly quota."""
    m = month_now()
    with _lock:
        db = _db()
        used = db.execute("SELECT chars FROM usage WHERE key_id=? AND month=?", (c.key_id, m)).fetchone()
        used = used[0] if used else 0
        if c.monthly_chars and used + chars > c.monthly_chars:
            return False
        db.execute("INSERT INTO usage(key_id,month,chars,requests,synth) VALUES(?,?,?,1,?) "
                   "ON CONFLICT(key_id,month) DO UPDATE SET chars=chars+?, requests=requests+1, synth=synth+?",
                   (c.key_id, m, chars, int(synthesized), chars, int(synthesized)))
    return True


def refund(c: Customer, chars: int, month: str) -> None:
    """Undo a charge() for a request that delivered no audio."""
    with _lock:
        _db().execute("UPDATE usage SET chars=MAX(chars-?,0), requests=MAX(requests-1,0) WHERE key_id=? AND month=?",
                      (chars, c.key_id, month))


# ------------------------------------------------------------------ admin API helpers
def list_all() -> list[dict]:
    m = month_now()
    with _lock:
        rows = _db().execute(
            "SELECT c.key_id,c.name,c.active,c.rate_per_min,c.monthly_chars,c.created,"
            "COALESCE((SELECT chars FROM usage WHERE key_id=c.key_id AND month=?),0),"
            "COALESCE((SELECT requests FROM usage WHERE key_id=c.key_id AND month=?),0),"
            "COALESCE((SELECT SUM(chars) FROM usage WHERE key_id=c.key_id),0),"
            "c.allowed_voices,c.max_chars,c.expires,c.note "
            "FROM customers c ORDER BY c.created DESC", (m, m)).fetchall()
    return [dict(key_id=r[0], key_hint=r[0][:8], name=r[1], active=bool(r[2]), rate_per_min=r[3], monthly_chars=r[4],
                 created=r[5], month_chars=r[6], month_requests=r[7], total_chars=r[8],
                 allowed_voices=r[9], max_chars=r[10], expires=r[11], note=r[12]) for r in rows]


def create(name: str, rate: int, quota: int, allowed_voices: str = "", max_chars: int = 0,
           expires: float = 0.0, note: str = "") -> str:
    key = "tts_" + secrets.token_hex(24)
    with _lock:
        _db().execute("INSERT INTO customers(key_id,name,rate_per_min,monthly_chars,created,allowed_voices,max_chars,expires,note) "
                      "VALUES(?,?,?,?,?,?,?,?,?)",
                      (hash_key(key), name, rate, quota, time.time(), allowed_voices, max_chars, expires, note))
    return key


def update(key_id: str, **fields) -> bool:
    text = {"name", "allowed_voices", "note"}
    cols = {"name", "active", "rate_per_min", "monthly_chars", "allowed_voices", "max_chars", "expires", "note"}
    sets = [(k, v if k in text else (float(v) if k == "expires" else int(v))) for k, v in fields.items()
            if k in cols and v is not None]
    if not sets:
        return False
    with _lock:
        n = _db().execute(f"UPDATE customers SET {','.join(c + '=?' for c, _ in sets)} WHERE key_id=?",
                          [v for _, v in sets] + [key_id]).rowcount
    return n > 0


# ------------------------------------------------------------------ CLI
def _cli(argv: list[str]) -> int:
    usage = ("usage:\n  add NAME [--rate N] [--quota CHARS]   create a key (shown once)\n"
             "  list                                  all customers + this month's usage\n"
             "  revoke NAME                           disable a customer's key\n"
             "  usage [YYYY-MM]                       usage per customer")
    if not argv:
        print(usage); return 1
    cmd, args = argv[0], argv[1:]
    db = _db()
    if cmd == "add" and args:
        name, rate, quota = args[0], 30, 100_000
        if "--rate" in args: rate = int(args[args.index("--rate") + 1])
        if "--quota" in args: quota = int(args[args.index("--quota") + 1])
        key = "tts_" + secrets.token_hex(24)
        db.execute("INSERT INTO customers(key_id,name,rate_per_min,monthly_chars,created) VALUES(?,?,?,?,?)",
                   (hash_key(key), name, rate, quota, time.time()))
        print(f"Customer: {name}\nRate: {rate} new syntheses/min\nQuota: {quota or 'unlimited'} chars/month\n"
              f"API key (save it now, it cannot be shown again):\n{key}")
    elif cmd == "list":
        for r in db.execute("SELECT c.name,c.active,c.rate_per_min,c.monthly_chars,COALESCE(u.chars,0),COALESCE(u.requests,0) "
                            "FROM customers c LEFT JOIN usage u ON u.key_id=c.key_id AND u.month=? ORDER BY c.name",
                            (month_now(),)):
            print(f"{r[0]:<24} {'active' if r[1] else 'REVOKED':<8} rate={r[2]}/min quota={r[3] or 'unlimited'} "
                  f"used={r[4]} chars in {r[5]} requests")
    elif cmd == "revoke" and args:
        n = db.execute("UPDATE customers SET active=0 WHERE name=?", (args[0],)).rowcount
        print(f"Revoked {n} key(s) for {args[0]}")
    elif cmd == "usage":
        m = args[0] if args else month_now()
        for r in db.execute("SELECT c.name,u.chars,u.requests,u.synth FROM usage u JOIN customers c ON c.key_id=u.key_id "
                            "WHERE u.month=? ORDER BY u.chars DESC", (m,)):
            print(f"{r[0]:<24} {r[1]:>10} chars  {r[2]:>7} requests  {r[3]:>6} synthesized")
    else:
        print(usage); return 1
    return 0


if __name__ == "__main__":
    sys.exit(_cli(sys.argv[1:]))
