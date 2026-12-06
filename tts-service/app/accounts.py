"""Phone-number accounts: one-time codes by SMS (sms.ir), sessions, free-plan keys and request history.

Every account is backed by a normal customer row (app.customers), so quota, rate limit,
voice restrictions and revoking work exactly like for API customers and show up in /admin.
"""
import hashlib
import hmac
import json
import logging
import os
import re
import secrets
import time
import urllib.request

from . import customers
from .customers import Customer, _db, _lock

log = logging.getLogger("tts.accounts")

SMSIR_API_KEY = os.getenv("SMSIR_API_KEY", "")
SMSIR_TEMPLATE_OTP = os.getenv("SMSIR_TEMPLATE_OTP", "")
SMSIR_PARAM_NAME = os.getenv("SMSIR_PARAM_NAME", "Code")
DEV_OTP = os.getenv("DEV_OTP", "").lower() in ("1", "true")      # log the code instead of sending an SMS (testing only)

FREE_RATE = int(os.getenv("FREE_RATE_PER_MIN", "1"))              # new syntheses per minute
FREE_CHARS = int(os.getenv("FREE_MONTHLY_CHARS", "10000"))
FREE_MAX_CHARS = int(os.getenv("FREE_MAX_CHARS", "300"))

OTP_TTL = 120            # seconds a code stays valid
OTP_COOLDOWN = 60        # seconds before a new code can be requested for the same number
OTP_MAX_ATTEMPTS = 5
OTP_PER_PHONE_HOUR = 5
OTP_PER_IP_HOUR = 15
SESSION_DAYS = 30
_SECRET = (os.getenv("OTP_SECRET") or secrets.token_hex(32)).encode()


class AuthError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status, self.message = status, message


# ------------------------------------------------------------------ phone numbers
_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")


def normalize_phone(raw: str) -> str | None:
    """Iranian mobile number in any common spelling -> 09xxxxxxxxx, or None."""
    d = re.sub(r"\D", "", (raw or "").translate(_DIGITS))
    if d.startswith("0098"):
        d = "0" + d[4:]
    elif d.startswith("98") and len(d) == 12:
        d = "0" + d[2:]
    elif len(d) == 10 and d.startswith("9"):
        d = "0" + d
    return d if re.fullmatch(r"09\d{9}", d) else None


def normalize_code(raw: str) -> str:
    return re.sub(r"\D", "", (raw or "").translate(_DIGITS))


# ------------------------------------------------------------------ SMS
def send_sms(phone: str, code: str) -> None:
    """Send the code with sms.ir's template ('verify') endpoint. Blocking: call it from a thread."""
    if not (SMSIR_API_KEY and SMSIR_TEMPLATE_OTP):
        if DEV_OTP:
            log.warning("DEV_OTP: code for %s is %s", phone, code)
            return
        raise RuntimeError("sms.ir is not configured")
    body = json.dumps({"mobile": phone, "templateId": int(SMSIR_TEMPLATE_OTP),
                       "parameters": [{"name": SMSIR_PARAM_NAME, "value": code}]}).encode()
    req = urllib.request.Request("https://api.sms.ir/v1/send/verify", data=body, method="POST", headers={
        "Content-Type": "application/json", "Accept": "application/json", "x-api-key": SMSIR_API_KEY})
    with urllib.request.urlopen(req, timeout=15) as r:
        data = json.loads(r.read().decode() or "{}")
    if data.get("status") != 1:
        raise RuntimeError(f"sms.ir error: {data}")


# ------------------------------------------------------------------ one-time codes
def _hash_code(phone: str, code: str) -> str:
    return hmac.new(_SECRET, f"{phone}:{code}".encode(), hashlib.sha256).hexdigest()


def prepare_otp(phone: str, ip: str) -> str:
    """Checks the limits, stores a fresh code and returns it (the caller sends the SMS)."""
    now = time.time()
    with _lock:
        db = _db()
        db.execute("DELETE FROM otp_sent WHERE ts<?", (now - 3600,))
        last = db.execute("SELECT MAX(ts) FROM otp_sent WHERE phone=?", (phone,)).fetchone()[0]
        if last and now - last < OTP_COOLDOWN:
            wait = int(OTP_COOLDOWN - (now - last)) + 1
            raise AuthError(429, f"برای دریافت کد جدید {wait} ثانیه صبر کنید.")
        if db.execute("SELECT COUNT(*) FROM otp_sent WHERE phone=?", (phone,)).fetchone()[0] >= OTP_PER_PHONE_HOUR:
            raise AuthError(429, "تعداد درخواست‌های این شماره زیاد است. یک ساعت دیگر تلاش کنید.")
        if db.execute("SELECT COUNT(*) FROM otp_sent WHERE ip=?", (ip,)).fetchone()[0] >= OTP_PER_IP_HOUR:
            raise AuthError(429, "تعداد درخواست‌ها زیاد است. کمی بعد دوباره تلاش کنید.")
        code = f"{secrets.randbelow(10 ** 6):06d}"
        db.execute("INSERT INTO otp_sent(phone,ip,ts) VALUES(?,?,?)", (phone, ip, now))
        db.execute("INSERT INTO otps(phone,code_hash,expires,attempts) VALUES(?,?,?,0) "
                   "ON CONFLICT(phone) DO UPDATE SET code_hash=excluded.code_hash, expires=excluded.expires, attempts=0",
                   (phone, _hash_code(phone, code), now + OTP_TTL))
    return code


def drop_otp(phone: str) -> None:
    with _lock:
        _db().execute("DELETE FROM otps WHERE phone=?", (phone,))


def check_otp(phone: str, code: str) -> None:
    now = time.time()
    with _lock:
        db = _db()
        row = db.execute("SELECT code_hash,expires,attempts FROM otps WHERE phone=?", (phone,)).fetchone()
        if not row or row[1] < now:
            raise AuthError(400, "کد منقضی شده است. کد جدید دریافت کنید.")
        if row[2] >= OTP_MAX_ATTEMPTS:
            db.execute("DELETE FROM otps WHERE phone=?", (phone,))
            raise AuthError(429, "تعداد تلاش‌ها زیاد بود. کد جدید دریافت کنید.")
        if not hmac.compare_digest(row[0], _hash_code(phone, code)):
            db.execute("UPDATE otps SET attempts=attempts+1 WHERE phone=?", (phone,))
            raise AuthError(400, "کد واردشده درست نیست.")
        db.execute("DELETE FROM otps WHERE phone=?", (phone,))


# ------------------------------------------------------------------ users and sessions
def _get_or_create_user(phone: str, display: str = "") -> int:
    """`phone` is the unique login identifier: an Iranian mobile number, or 'google:<id>' / 'apple:<id>'."""
    with _lock:
        row = _db().execute("SELECT id FROM users WHERE phone=?", (phone,)).fetchone()
        if row:
            _db().execute("UPDATE users SET last_login=?, display=CASE WHEN ?<>'' THEN ? ELSE display END WHERE id=?",
                          (time.time(), display, display, row[0]))
            return row[0]
    if ":" in phone:                                    # Google / Apple account
        name, note = f"user {display or phone}", f"{phone.split(':')[0].title()} account (free plan)"
    else:
        name, note = f"کاربر {phone}", "ثبت‌نام با پیامک (پلن رایگان)"
    key = customers.create(name, FREE_RATE, FREE_CHARS, max_chars=FREE_MAX_CHARS, note=note)
    with _lock:
        cur = _db().execute("INSERT INTO users(phone,key_id,created,last_login,display) VALUES(?,?,?,?,?)",
                            (phone, customers.hash_key(key), time.time(), time.time(), display))
        return cur.lastrowid


def login(phone: str, display: str = "") -> str:
    """Creates the account on first login and returns a new session token."""
    uid = _get_or_create_user(phone, display)
    token = secrets.token_urlsafe(32)
    with _lock:
        db = _db()
        db.execute("DELETE FROM sessions WHERE expires<?", (time.time(),))
        db.execute("INSERT INTO sessions(token_hash,user_id,expires) VALUES(?,?,?)",
                   (customers.hash_key(token), uid, time.time() + SESSION_DAYS * 86400))
    return token


def logout(token: str) -> None:
    with _lock:
        _db().execute("DELETE FROM sessions WHERE token_hash=?", (customers.hash_key(token),))


def session_user(token: str | None):
    """(user_id, phone-or-provider-id, key_id, display name) for a valid session, else None."""
    if not token:
        return None
    with _lock:
        return _db().execute(
            "SELECT u.id,u.phone,u.key_id,u.display FROM sessions s JOIN users u ON u.id=s.user_id "
            "WHERE s.token_hash=? AND s.expires>?", (customers.hash_key(token), time.time())).fetchone()


def is_free_tier(c: Customer) -> bool:
    """A web account stays on the free tier (hard caps apply) until the admin raises any of its limits or gives it
    an expiry in /admin; then it follows its own limits like a paid key."""
    return not (c.rate_per_min > FREE_RATE or c.max_chars > FREE_MAX_CHARS or c.monthly_chars > FREE_CHARS
                or c.monthly_chars == 0 or c.expires > 0)


def customer_for_session(token: str | None) -> Customer | None:
    u = session_user(token)
    if not u:
        return None
    c = customers.get_by_id(u[2])
    if c is not None:
        c.user_id, c.owner_id, c.free = u[0], u[0], is_free_tier(c)
    return c


# ------------------------------------------------------------------ history
def add_history(user_id: int, text: str, voice: str, speed: float, pitch: float, fmt: str, chars: int) -> None:
    with _lock:
        db = _db()
        db.execute("INSERT INTO history(user_id,ts,voice,speed,pitch,fmt,chars,text) VALUES(?,?,?,?,?,?,?,?)",
                   (user_id, time.time(), voice, speed, pitch, fmt, chars, text[:1000]))
        db.execute("DELETE FROM history WHERE user_id=? AND id NOT IN "
                   "(SELECT id FROM history WHERE user_id=? ORDER BY id DESC LIMIT 100)", (user_id, user_id))


def list_history(user_id: int, limit: int = 50) -> list[dict]:
    with _lock:
        rows = _db().execute("SELECT ts,voice,speed,pitch,fmt,chars,text FROM history WHERE user_id=? "
                             "ORDER BY id DESC LIMIT ?", (user_id, limit)).fetchall()
    return [dict(ts=r[0], voice=r[1], speed=r[2], pitch=r[3], format=r[4], chars=r[5], text=r[6]) for r in rows]


# ------------------------------------------------------------------ personal API key (one per account)
def create_api_key(user_id: int) -> str:
    """Makes a new key for the account (the old one stops working). The key is shown once; only its hash is kept.
    It uses the account's own plan, quota and rate limit."""
    key = "nv_" + secrets.token_urlsafe(32)
    with _lock:
        db = _db()
        db.execute("DELETE FROM api_keys WHERE user_id=?", (user_id,))
        db.execute("INSERT INTO api_keys(key_hash,user_id,last4,created) VALUES(?,?,?,?)",
                   (customers.hash_key(key), user_id, key[-4:], time.time()))
    return key


def api_key_info(user_id: int) -> dict:
    with _lock:
        row = _db().execute("SELECT last4,created FROM api_keys WHERE user_id=?", (user_id,)).fetchone()
    return {"exists": bool(row), "last4": row[0] if row else "", "created": row[1] if row else 0}


def revoke_api_key(user_id: int) -> None:
    with _lock:
        _db().execute("DELETE FROM api_keys WHERE user_id=?", (user_id,))


def customer_for_api_key(key: str) -> Customer | None:
    if not key.startswith("nv_"):
        return None
    with _lock:
        row = _db().execute("SELECT u.key_id,u.id FROM api_keys a JOIN users u ON u.id=a.user_id WHERE a.key_hash=?",
                            (customers.hash_key(key),)).fetchone()
    c = customers.get_by_id(row[0]) if row else None
    if c is not None:
        c.free = is_free_tier(c)
        c.owner_id = row[1]
    return c


# ------------------------------------------------------------------ cloned voices (reference recordings)
VOICES_PER_USER = int(os.getenv("CUSTOM_VOICES_MAX", "2"))          # free accounts; upgraded accounts get 5x


def voices_dir():
    d = customers.DB_PATH.parent / "voices"
    d.mkdir(parents=True, exist_ok=True)
    return d


def voice_limit(c: Customer | None) -> int:
    return VOICES_PER_USER if (c is None or c.free) else VOICES_PER_USER * 5


def list_voices(user_id: int, include_shared: bool = False) -> list[dict]:
    """The user's own voices; with include_shared also the voices the admin made available to everybody (own=False)."""
    q = "SELECT id,name,lang,secs,created,user_id,shared FROM user_voices WHERE user_id=?" + (" OR shared=1" if include_shared else "") + " ORDER BY shared DESC, created"
    with _lock:
        rows = _db().execute(q, (user_id,)).fetchall()
    return [dict(id=r[0], voice="my-" + r[0], name=r[1], lang=r[2], secs=r[3], created=r[4], shared=bool(r[6]), own=r[5] == user_id) for r in rows]


def create_voice(user_id: int, name: str, lang: str, ref_text: str, ip: str, wav: bytes, secs: float) -> dict:
    vid = secrets.token_hex(8)
    (voices_dir() / f"{vid}.wav").write_bytes(wav)
    with _lock:
        _db().execute("INSERT INTO user_voices(id,user_id,name,lang,ref_text,secs,created,consent_ip) VALUES(?,?,?,?,?,?,?,?)",
                      (vid, user_id, name, lang, ref_text, secs, time.time(), ip))
    return dict(id=vid, voice="my-" + vid, name=name, lang=lang, secs=secs)


def get_voice(user_id: int, vid: str):
    """(lang, ref_text, wav_bytes) if the voice belongs to the user, else None."""
    if not re.fullmatch(r"[0-9a-f]{16}", vid or ""):
        return None
    with _lock:
        row = _db().execute("SELECT lang,ref_text FROM user_voices WHERE id=? AND (user_id=? OR shared=1)", (vid, user_id or 0)).fetchone()
    p = voices_dir() / f"{vid}.wav"
    return (row[0], row[1], p.read_bytes()) if row and p.exists() else None


def delete_voice(user_id: int, vid: str) -> bool:
    if not re.fullmatch(r"[0-9a-f]{16}", vid or ""):
        return False
    with _lock:
        n = _db().execute("DELETE FROM user_voices WHERE id=? AND user_id=?", (vid, user_id)).rowcount
    if n:
        (voices_dir() / f"{vid}.wav").unlink(missing_ok=True)
    return bool(n)


# ------------------------------------------------------------------ sign-ups (for the admin page)
def _method(ident: str) -> str:
    if ident.startswith("farasa:"):
        return "Farasa login (Google/Apple)"
    if ":" in ident:
        return ident.split(":")[0].title()
    return "SMS (phone)"


def list_signups(limit: int = 300) -> dict:
    """Every web account, newest first, with plan, this month's use, and what they set up. Counters for 24 h / 7 days."""
    now = time.time()
    with _lock:
        db = _db()
        rows = db.execute(
            "SELECT u.id,u.phone,u.display,u.created,u.last_login,u.key_id,c.name,c.active,c.rate_per_min,c.monthly_chars,"
            "c.max_chars,c.expires,COALESCE(us.chars,0),COALESCE(us.requests,0),"
            "(SELECT COUNT(*) FROM user_voices v WHERE v.user_id=u.id),(SELECT COUNT(*) FROM api_keys k WHERE k.user_id=u.id) "
            "FROM users u LEFT JOIN customers c ON c.key_id=u.key_id LEFT JOIN usage us ON us.key_id=u.key_id AND us.month=? "
            "ORDER BY u.created DESC LIMIT ?", (customers.month_now(), limit)).fetchall()
        total = db.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        d1 = db.execute("SELECT COUNT(*) FROM users WHERE created>?", (now - 86400,)).fetchone()[0]
        d7 = db.execute("SELECT COUNT(*) FROM users WHERE created>?", (now - 7 * 86400,)).fetchone()[0]
    out = []
    for r in rows:
        free = True
        if r[6] is not None:
            free = is_free_tier(Customer(key_id=r[5], name=r[6], rate_per_min=r[8], monthly_chars=r[9], max_chars=r[10], expires=r[11]))
        out.append(dict(id=r[0], who=r[2] or r[1], identifier=r[1], method=_method(r[1]), created=r[3], last_login=r[4],
                        key_id=r[5], active=bool(r[7]), plan="free" if free else "upgraded", month_chars=r[12],
                        month_requests=r[13], voices=r[14], has_api_key=bool(r[15])))
    return {"total": total, "last_24h": d1, "last_7d": d7, "signups": out}


# ------------------------------------------------------------------ course registration requests
def add_course_request(name: str, phone: str, course: str, level: str, mode: str, note: str, ip: str) -> int:
    with _lock:
        cur = _db().execute("INSERT INTO course_requests(created,name,phone,course,level,mode,note,ip) VALUES(?,?,?,?,?,?,?,?)",
                            (time.time(), name, phone, course, level, mode, note, ip))
    return cur.lastrowid


def list_course_requests(limit: int = 300) -> dict:
    with _lock:
        rows = _db().execute("SELECT id,created,name,phone,course,level,mode,note,handled FROM course_requests ORDER BY id DESC LIMIT ?",
                             (limit,)).fetchall()
        total = _db().execute("SELECT COUNT(*) FROM course_requests").fetchone()[0]
        new = _db().execute("SELECT COUNT(*) FROM course_requests WHERE handled=0").fetchone()[0]
    keys = ("id", "created", "name", "phone", "course", "level", "mode", "note", "handled")
    return {"total": total, "unhandled": new, "requests": [dict(zip(keys, r)) for r in rows]}


def set_course_request_handled(rid: int, handled: bool) -> bool:
    with _lock:
        return bool(_db().execute("UPDATE course_requests SET handled=? WHERE id=?", (1 if handled else 0, rid)).rowcount)
