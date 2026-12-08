"""Tests with a fake voice (no model download needed). Run: pytest -q"""
import math, os, struct, tempfile, time
os.environ.update(CACHE_DIR=tempfile.mkdtemp(), VOICES="en_US-test,fa_IR-test", API_KEYS="secret123",
                  RATE_LIMIT_PER_MIN="1000", MAX_SYNTH_PER_MIN="0", FREE_RATE_PER_MIN="1000", CUSTOMER_MAX_CHARS="0")
import app.main as m
import app.customers as cu
cu.reset_for_tests(__import__("pathlib").Path(tempfile.mkdtemp()) / "c.db")
from fastapi.testclient import TestClient

class FakeVoice:
    def synthesize_wav(self, text, wf, syn_config=None):
        time.sleep(0.05)
        wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(22050)
        n = 22050 * min(2, 0.05 * len(text))
        wf.writeframes(b"".join(struct.pack("<h", int(8000 * math.sin(i / 10))) for i in range(int(n))))

m.load_voice = lambda name: FakeVoice()
m.synth_config = lambda speed: None
H = {"X-API-Key": "secret123"}

def test_all():
    with TestClient(m.app) as c:
        assert c.get("/health").json()["status"] == "ok"
        assert c.get("/voices").json()["default"] == "en_US-test"
        # auth
        assert c.post("/tts", json={"text": "hi"}).status_code == 401
        # mp3, then cache hit
        r = c.post("/tts", json={"text": "Welcome to Word Village!"}, headers=H)
        assert r.status_code == 200 and r.headers["content-type"] == "audio/mpeg" and r.headers["x-cache"] == "MISS"
        assert r.content[:3] == b"ID3" or r.content[:2] in (b"\xff\xfb", b"\xff\xf3", b"\xff\xf2")
        r2 = c.post("/tts", json={"text": "  Welcome   to Word Village! "}, headers=H)
        assert r2.headers["x-cache"] == "HIT" and r2.content == r.content
        # GET with key in query, ogg + other voice
        r3 = c.get("/tts", params={"text": "سلام", "voice": "fa_IR-test", "format": "ogg", "key": "secret123"})
        assert r3.status_code == 200 and r3.content[:4] == b"OggS"
        # validation
        assert c.post("/tts", json={"text": "   "}, headers=H).status_code == 422
        assert c.post("/tts", json={"text": "x" * 5000}, headers=H).status_code == 413
        assert c.post("/tts", json={"text": "hi", "voice": "nope"}, headers=H).status_code == 404
        assert c.post("/tts", json={"text": "hi", "speed": 9}, headers=H).status_code == 422
        h = c.get("/health").json(); assert h["synthesized"] == 2 and h["cache_hits"] == 1

def test_concurrent_same_text_synthesized_once():
    import asyncio, httpx
    async def run():
        m.sem = asyncio.Semaphore(1)
        m.voices.update({"en_US-test": FakeVoice(), "fa_IR-test": FakeVoice()})
        before = m.stats["synth"]
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=m.app), base_url="http://t") as c:
            rs = await asyncio.gather(*[c.post("/tts", json={"text": "Same sentence for everyone."}, headers=H) for _ in range(6)])
            assert all(r.status_code == 200 for r in rs)
            assert len({r.content for r in rs}) == 1
            assert m.stats["synth"] - before == 1
            # different texts queue up one at a time and all succeed
            rs = await asyncio.gather(*[c.post("/tts", json={"text": f"Sentence number {i}."}, headers=H) for i in range(5)])
            assert all(r.status_code == 200 for r in rs)
    asyncio.run(run())


def test_customer_keys_quota_and_revoke():
    import subprocess
    db = cu._db()
    import secrets, time as _t
    key = "tts_" + secrets.token_hex(8)
    db.execute("INSERT INTO customers(key_id,name,rate_per_min,monthly_chars,created) VALUES(?,?,?,?,?)", (cu.hash_key(key), "acme", 2, 30, _t.time()))
    HC = {"X-API-Key": key}
    with TestClient(m.app) as c:
        assert c.post("/tts", json={"text": "Hello there"}, headers=HC).status_code == 200       # 11 chars
        assert c.post("/tts", json={"text": "Hello there"}, headers=HC).status_code == 200       # cache hit, 22 chars
        assert c.post("/tts", json={"text": "Hello there"}, headers=HC).status_code == 429       # 33 > quota 30
        assert c.post("/tts", json={"text": "x"}, headers={"X-API-Key": "tts_wrong"}).status_code == 401
        db.execute("UPDATE customers SET active=0 WHERE name='acme'")
        assert c.post("/tts", json={"text": "Hi"}, headers=HC).status_code == 401                 # revoked
    assert db.execute("SELECT chars,requests FROM usage").fetchone() == (22, 2)


def test_pitch_and_lazy_voices():
    with TestClient(m.app) as c:
        a = c.post("/tts", json={"text": "Pitch test sentence", "format": "wav"}, headers=H)
        b = c.post("/tts", json={"text": "Pitch test sentence", "format": "wav", "pitch": 4}, headers=H)
        assert a.status_code == b.status_code == 200 and a.content != b.content
        assert c.post("/tts", json={"text": "x", "pitch": 99}, headers=H).status_code == 422
        assert c.get("/voices").json()["info"]["en_US-test"]["gender"] == "unknown"


def test_admin_panel_api():
    with TestClient(m.app) as c:
        assert c.get("/admin/api/customers").status_code == 401
        assert c.get("/admin/api/customers", headers={"X-API-Key": "tts_nope"}).status_code == 401
        r = c.post("/admin/api/customers", json={"name": "Beta", "rate_per_min": 5, "monthly_chars": 1000}, headers=H)
        assert r.status_code == 200 and r.json()["key"].startswith("tts_")
        key = r.json()["key"]
        # a customer key must NOT open the admin API
        assert c.get("/admin/api/customers", headers={"X-API-Key": key}).status_code == 401
        rows = c.get("/admin/api/customers", headers=H).json()["customers"]
        row = next(x for x in rows if x["name"] == "Beta")
        assert row["active"] and row["rate_per_min"] == 5 and "key" not in row
        assert c.patch(f"/admin/api/customers/{row['key_id']}", json={"active": False}, headers=H).status_code == 200
        assert c.post("/tts", json={"text": "hi"}, headers={"X-API-Key": key}).status_code == 401
        assert c.get("/admin").status_code == 200


def test_customer_restrictions():
    import time as _t
    with TestClient(m.app) as c:
        r = c.post("/admin/api/customers", headers=H, json={"name": "Gamma", "allowed_voices": "fa_IR-test", "max_chars": 10,
                                                            "expires": "", "note": "n"})
        assert r.status_code == 200, r.text
        HK = {"X-API-Key": r.json()["key"]}
        assert c.post("/tts", json={"text": "hi", "voice": "en_US-test"}, headers=HK).status_code == 403
        assert c.post("/tts", json={"text": "hi"}, headers=HK).status_code == 200            # defaults to its allowed voice
        assert c.post("/tts", json={"text": "this is longer than ten"}, headers=HK).status_code == 413
        assert c.post("/admin/api/customers", headers=H, json={"name": "X", "allowed_voices": "nope"}).status_code == 422
        r2 = c.post("/admin/api/customers", headers=H, json={"name": "Old", "expires": "2020-01-01"})
        assert c.post("/tts", json={"text": "hi"}, headers={"X-API-Key": r2.json()["key"]}).status_code == 401   # expired


def test_kokoro_voice_routing_without_model():
    import app.main as mm
    orig = __import__("importlib").reload  # keep the fake loader used by the other tests intact
    v = type("X", (), {})
    kv = mm.KokoroVoice("bf_emma")
    assert kv.lang == "en-gb" and mm.KokoroVoice("af_heart").lang == "en-us"


def test_sms_login_flow():
    import app.accounts as ac
    sent = {}
    ac.send_sms = lambda phone, code: sent.update(phone=phone, code=code)
    assert ac.normalize_phone("۰۹۱۲۳۴۵۶۷۸۹") == "09123456789"
    assert ac.normalize_phone("+98 912 345 6789") == "09123456789"
    assert ac.normalize_phone("12345") is None
    with TestClient(m.app, base_url="https://testserver") as c:
        assert c.get("/").status_code == 200 and "نجواکده" in c.get("/").text
        assert c.get("/assets/fonts/Vazirmatn.woff2").status_code == 200
        assert c.get("/auth/me").status_code == 401
        assert c.post("/tts", json={"text": "hi"}).status_code == 401
        assert c.post("/auth/request-otp", json={"phone": "abc"}).status_code == 422
        # request a code; a second request right away is refused (cooldown)
        assert c.post("/auth/request-otp", json={"phone": "0912 345 6789"}).status_code == 200
        assert sent["phone"] == "09123456789" and len(sent["code"]) == 6
        assert c.post("/auth/request-otp", json={"phone": "09123456789"}).status_code == 429
        # wrong code, then the right one
        wrong = "000000" if sent["code"] != "000000" else "111111"
        assert c.post("/auth/verify", json={"phone": "09123456789", "code": wrong}).status_code == 400
        r = c.post("/auth/verify", json={"phone": "09123456789", "code": sent["code"]})
        assert r.status_code == 200 and r.json()["quota"] == ac.FREE_CHARS
        assert "nv_session" in r.headers["set-cookie"] and "HttpOnly" in r.headers["set-cookie"]
        # a code works only once
        assert c.post("/auth/verify", json={"phone": "09123456789", "code": sent["code"]}).status_code == 400
        # logged in: speak (POST only), usage and history are recorded
        assert c.get("/auth/me").json()["phone"] == "09123456789"
        assert c.get("/tts", params={"text": "hello"}).status_code == 401           # cookie is not accepted for GET
        r = c.post("/tts", json={"text": "Hello from the web", "voice": "en_US-test"})
        assert r.status_code == 200
        me = c.get("/auth/me").json()
        assert me["month_chars"] == len("Hello from the web") and me["month_requests"] == 1
        assert c.get("/me/history").json()["items"][0]["text"] == "Hello from the web"
        # free plan limit per request
        assert c.post("/tts", json={"text": "x" * (ac.FREE_MAX_CHARS + 1)}).status_code == 413
        # personal API key: shown once, works for software (header or ?key=), shares the account quota
        assert c.get("/me/api-key").json()["exists"] is False
        k1 = c.post("/me/api-key").json()["key"]
        assert k1.startswith("nv_") and c.get("/me/api-key").json()["last4"] == k1[-4:]
        with TestClient(m.app) as sw:                                   # no cookie: like a customer's own program
            assert sw.post("/tts", json={"text": "From my software", "voice": "en_US-test"}, headers={"X-API-Key": k1}).status_code == 200
            assert sw.get("/tts", params={"text": "From my software too", "voice": "en_US-test", "key": k1}).status_code == 200
            assert sw.post("/tts", json={"text": "x"}, headers={"X-API-Key": "nv_wrong"}).status_code == 401
            assert sw.post("/me/api-key").status_code == 401            # creating keys needs a login
            k2 = c.post("/me/api-key").json()["key"]                    # new key replaces the old one
            assert sw.post("/tts", json={"text": "old"}, headers={"X-API-Key": k1}).status_code == 401
            assert sw.post("/tts", json={"text": "new key", "voice": "en_US-test"}, headers={"X-API-Key": k2}).status_code == 200
            assert c.get("/auth/me").json()["month_requests"] >= 4      # key use counts against the same account
            c.post("/me/api-key/revoke")
            assert sw.post("/tts", json={"text": "gone"}, headers={"X-API-Key": k2}).status_code == 401
        # admin revokes the customer -> web session stops working
        key_id = ac.session_user(c.cookies.get("nv_session"))[2]
        assert cu.update(key_id, active=0)
        assert c.post("/tts", json={"text": "hello"}).status_code == 401
        cu.update(key_id, active=1)
        # logout
        assert c.post("/auth/logout").status_code == 200
        assert c.get("/auth/me").status_code == 401


def test_otp_attempt_limit():
    import app.accounts as ac
    code = ac.prepare_otp("09120000001", "1.2.3.4")
    for _ in range(ac.OTP_MAX_ATTEMPTS):
        try:
            ac.check_otp("09120000001", "999999" if code != "999999" else "888888")
        except ac.AuthError:
            pass
    try:
        ac.check_otp("09120000001", code)
        assert False, "should be locked after too many wrong tries"
    except ac.AuthError as e:
        assert e.status == 429


def test_fa_voice_goes_to_microservice(monkeypatch):
    import io, wave, urllib.request
    seen = {}

    class Resp:
        def __init__(self, b): self.b = b
        def read(self): return self.b
        def __enter__(self): return self
        def __exit__(self, *a): pass

    def fake_urlopen(req, timeout=0):
        import json
        seen.update(json.loads(req.data)); seen["url"] = req.full_url
        buf = io.BytesIO()
        with wave.open(buf, "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(24000); w.writeframes(b"\x00\x10" * 2400)
        return Resp(buf.getvalue())

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    out = io.BytesIO()
    with wave.open(out, "wb") as wf:
        m.FaVoice("fa-1").synthesize_wav("سلام", wf, None)
    assert seen["voice"] == "fa-1" and seen["text"] == "سلام" and seen["url"].endswith("/synth")
    assert wave.open(io.BytesIO(out.getvalue())).getframerate() == 24000


def _free_key(phone):
    import app.accounts as ac
    return ac.create_api_key(ac._get_or_create_user(phone))      # a web account's own key (free tier)


def test_free_tier_caps_and_paid_keys_are_not_capped(monkeypatch):
    monkeypatch.setattr(m, "MAX_SYNTH_PER_MIN", 1)
    monkeypatch.setattr(m, "CUSTOMER_MAX_CHARS", 300)
    m.hits.clear()
    free = {"X-API-Key": _free_key("09100000001")}
    with TestClient(m.app) as c:
        # free: 1 new audio per minute, repeats from the cache are free, 300 characters, contact number in the message
        assert c.post("/tts", json={"text": "First one", "voice": "en_US-test"}, headers=free).status_code == 200
        r = c.post("/tts", json={"text": "Second one", "voice": "en_US-test"}, headers=free)
        assert r.status_code == 429 and int(r.headers["retry-after"]) <= 60 and m.CONTACT_PHONE in r.text
        assert c.post("/tts", json={"text": "First one", "voice": "en_US-test"}, headers=free).status_code == 200
        m.hits.clear()
        assert c.post("/tts", json={"text": "a" * 300, "voice": "en_US-test"}, headers=free).status_code == 200
        r = c.post("/tts", json={"text": "a" * 301, "voice": "en_US-test"}, headers=free)
        assert r.status_code == 413 and m.CONTACT_PHONE in r.text
        # paid key made by the admin: its own limits apply, the free caps do not
        paid = {"X-API-Key": cu.create("paid", 60, 100000, max_chars=2000)}
        for t in ("p" * 500, "q" * 600):
            assert c.post("/tts", json={"text": t, "voice": "en_US-test"}, headers=paid).status_code == 200
        assert c.post("/tts", json={"text": "r" * 2001, "voice": "en_US-test"}, headers=paid).status_code == 413
        # admin (.env) keys are not capped either
        assert c.post("/tts", json={"text": "Admin one", "voice": "en_US-test"}, headers=H).status_code == 200
        assert c.post("/tts", json={"text": "Admin two", "voice": "en_US-test"}, headers=H).status_code == 200


def test_no_audio_means_no_charge(monkeypatch):
    import app.accounts as ac
    monkeypatch.setattr(m, "MAX_SYNTH_PER_MIN", 1)
    m.hits.clear()
    h = {"X-API-Key": _free_key("09100000004")}
    key_id = cu._db().execute("SELECT key_id FROM users WHERE phone=?", ("09100000004",)).fetchone()[0]
    say = lambda text, c: c.post("/tts", json={"text": text, "voice": "en_US-test"}, headers=h).status_code

    class Broken:
        def synthesize_wav(self, *args, **kwargs):
            raise RuntimeError("boom")

    with TestClient(m.app) as c:
        with monkeypatch.context() as mp:               # server failure: no charge, and the turn is given back
            mp.setattr(m, "get_voice", lambda name: Broken())
            assert say("refund after a failure", c) == 500
        assert cu.usage_month(key_id) == (0, 0)
        with monkeypatch.context() as mp:               # busy server: same
            mp.setattr(m, "MAX_QUEUE", 0)
            assert say("refund when busy", c) == 503
        assert cu.usage_month(key_id) == (0, 0)
        assert say("refund counts once", c) == 200
        assert say("refused this minute", c) == 429
        assert cu.usage_month(key_id) == (len("refund counts once"), 1)


def test_expired_key_says_so():
    key = cu.create("short", 60, 1000, expires=time.time() + 3600)
    with TestClient(m.app) as c:
        assert c.post("/tts", json={"text": "hi", "voice": "en_US-test"}, headers={"X-API-Key": key}).status_code == 200
        import sqlite3
        cu._db().execute("UPDATE customers SET expires=? WHERE key_id=?", (time.time() - 5, cu.hash_key(key)))
        r = c.post("/tts", json={"text": "hi again", "voice": "en_US-test"}, headers={"X-API-Key": key})
        assert r.status_code == 401 and "expired" in r.text and m.CONTACT_PHONE in r.text
        assert c.post("/tts", json={"text": "hi"}, headers={"X-API-Key": "nonsense"}).json()["detail"] == "Missing or wrong API key"


def test_seo_basics():
    import json, re
    with TestClient(m.app) as c:
        html = c.get("/").text
        assert "<title>نجواکده" in html and 'rel="canonical" href="https://tts.najvakadeh.ir/"' in html
        assert html.count("<h1>") == 1 and "پلن رایگان و پلن ویژه" in html and "۰۹۱۰۴۰۸۳۶۶۹" in html
        ld = json.loads(re.search(r'ld\+json">(.*?)</script>', html, re.S).group(1))
        kinds = {x["@type"] for x in ld["@graph"]}
        assert {"WebSite", "WebApplication", "FAQPage"} <= kinds
        faq = next(x for x in ld["@graph"] if x["@type"] == "FAQPage")
        assert len(faq["mainEntity"]) == html.count("<summary>")          # visible FAQ matches the structured data
        r = c.get("/robots.txt", headers={"host": "tts.najvakadeh.ir"}).text
        assert "Disallow: /admin" in r and "Sitemap: https://tts.najvakadeh.ir/sitemap.xml" in r
        sm = c.get("/sitemap.xml")
        assert sm.headers["content-type"].startswith("application/xml") and "<loc>https://tts.najvakadeh.ir/</loc>" in sm.text
        assert c.get("/admin").headers["x-robots-tag"].startswith("noindex")


def test_paid_keys_can_use_farsi_voices(monkeypatch):
    monkeypatch.setattr(m, "VOICES", m.VOICES + ["fa-1"])
    monkeypatch.setattr(m, "load_voice", lambda name: FakeVoice())
    paid = {"X-API-Key": cu.create("paid-fa", 60, 100000)}
    with TestClient(m.app) as c:
        assert c.post("/tts", json={"text": "سلام", "voice": "fa-1"}, headers=paid).status_code == 200


def test_admin_can_upgrade_a_web_account():
    import app.accounts as ac
    key = _free_key("09100000003")
    key_id = cu._db().execute("SELECT key_id FROM users WHERE phone=?", ("09100000003",)).fetchone()[0]
    h = {"X-API-Key": key}
    with TestClient(m.app) as c:
        assert c.post("/tts", json={"text": "c" * 301, "voice": "en_US-test"}, headers=h).status_code == 413    # free caps
        assert cu.update(key_id, rate_per_min=30, max_chars=600, monthly_chars=200000)                     # admin upgrades it
        m.hits.clear()
        for t in ("d" * 500, "e" * 500):
            assert c.post("/tts", json={"text": t, "voice": "en_US-test"}, headers=h).status_code == 200


def test_info_pages_and_seo_plumbing():
    import json, re
    import app.pages as pg
    with TestClient(m.app) as c:
        for slug in pg.PAGES:
            r = c.get("/" + slug, headers={"host": "tts.najvakadeh.ir"})
            assert r.status_code == 200 and r.text.count("<h1>") == 1
            assert f'rel="canonical" href="https://tts.najvakadeh.ir/{slug}"' in r.text and "x-robots-tag" not in r.headers
            json.loads(re.search(r'ld\+json">(.*?)</script>', r.text, re.S).group(1))
            assert c.head("/" + slug).status_code == 200
            assert f"https://tts.najvakadeh.ir/{slug}</loc>" in c.get("/sitemap.xml").text
            assert f'href="/{slug}"' in c.get("/").text                                  # linked from the home page
        # unknown hostnames must not be indexed
        assert c.get("/", headers={"host": "other.example.com"}).headers["x-robots-tag"] == "noindex"
        assert "Disallow: /\n" in c.get("/robots.txt", headers={"host": "other.example.com"}).text
        assert c.get("/assets/fonts/Vazirmatn.woff2").headers["cache-control"].startswith("public, max-age=")
        assert c.get("/admin").status_code == 200 and c.get("/health").status_code == 200 and c.get("/voices").status_code == 200
        assert c.get("/nope").status_code == 404


def test_login_through_farasa_is_one_shared_account(monkeypatch):
    """The browser's Google/Apple ID token goes to Farasa's API; the Farasa user id is the account here."""
    import app.farasa_sso as fs
    calls = []

    def fake_post(path, body):
        calls.append((path, body))
        if body["idToken"] == "down":
            raise fs.FarasaUnavailable("boom")
        if body["idToken"] != "good":
            raise fs.SocialError("farasa answered 401")
        return {"user": {"id": "u-42", "name": "Ali", "email": "ali@example.com"}, "token": "farasa-session"}
    monkeypatch.setattr(fs, "_post", fake_post)
    monkeypatch.setattr(fs, "GOOGLE_CLIENT_ID", "gid"); monkeypatch.setattr(fs, "APPLE_CLIENT_ID", "aid")
    with TestClient(m.app, base_url="https://testserver") as c:
        assert c.get("/auth/config").json() == {"google": "gid", "apple": "aid"}
        assert c.post("/auth/google", json={"credential": "forged"}).status_code == 401
        assert c.post("/auth/google", json={"credential": "down"}).status_code == 502
        assert c.get("/auth/me").status_code == 401
        r = c.post("/auth/google", json={"credential": "good"})
        assert r.status_code == 200 and r.json()["name"] == "ali@example.com" and "HttpOnly" in r.headers["set-cookie"]
        assert calls[-1] == ("/auth/google", {"idToken": "good", "locale": "ar"})
        assert "farasa-session" not in r.text                                            # Farasa's own token is never exposed
        uid = m.accounts.session_user(c.cookies.get("nv_session"))[0]
        assert c.post("/tts", json={"text": "Hello", "voice": "en_US-test"}).status_code == 200
    with TestClient(m.app, base_url="https://testserver") as c2:
        # same Farasa user via Apple (Farasa links the identity) = the same account here, with its usage
        r = c2.post("/auth/apple", json={"id_token": "good", "name": "Ali K"})
        assert r.status_code == 200 and calls[-1] == ("/auth/apple", {"idToken": "good", "locale": "ar", "name": "Ali K"})
        assert m.accounts.session_user(c2.cookies.get("nv_session"))[0] == uid
        assert c2.get("/auth/me").json()["month_requests"] == 1


def test_arabic_site_on_the_farasa_host():
    import json, re
    h = {"host": "tts.farasa-iq.com"}
    with TestClient(m.app) as c:
        r = c.get("/", headers=h)
        html = r.text
        assert r.status_code == 200 and '<html lang="ar" dir="rtl">' in html and "x-robots-tag" not in r.headers
        assert 'rel="canonical" href="https://tts.farasa-iq.com/"' in html and html.count("<h1>") == 1
        assert "/*CSS*/" not in html and "Vazirmatn" in html                      # stylesheet injected
        for must in ("ما هو النموذج؟", "اللغة العربية غير مدعومة بعد", "https://wa.me/hadiataei", "@hadiataei"):
            assert must in html
        ld = json.loads(re.search(r'ld\+json">(.*?)</script>', html, re.S).group(1))
        faq = next(x for x in ld["@graph"] if x["@type"] == "FAQPage")
        assert len(faq["mainEntity"]) == html.count("<summary>") == 7
        # the Farsi site is untouched on its own host, and Farsi guide pages do not exist on the Arabic host
        fa = c.get("/", headers={"host": "tts.najvakadeh.ir"}).text
        assert '<html lang="fa" dir="rtl">' in fa and 'lang="ar"' not in fa
        assert c.get("/farsi-text-to-speech", headers=h).status_code == 404
        assert c.get("/farsi-text-to-speech", headers={"host": "tts.najvakadeh.ir"}).status_code == 200
        rb = c.get("/robots.txt", headers=h).text
        assert "Allow: /" in rb and "Sitemap: https://tts.farasa-iq.com/sitemap.xml" in rb and "Disallow: /\n" not in rb
        sm = c.get("/sitemap.xml", headers=h).text
        assert sm.count("<loc>") == 1 and "<loc>https://tts.farasa-iq.com/</loc>" in sm
        assert c.get("/admin", headers=h).headers["x-robots-tag"].startswith("noindex")


def _tone_wav(secs, rate=16000):
    import io, math, wave
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate)
        w.writeframes(b"".join(struct.pack("<h", int(9000 * math.sin(i / 7) * (0.6 + 0.4 * math.sin(i / 900)))) for i in range(int(rate * secs))))
    return buf.getvalue()


def test_cloned_voices_are_private_and_limited(monkeypatch):
    import app.accounts as ac
    seen = []
    monkeypatch.setitem(m.CLONE_ENGINES, "fa", lambda voice, wav, ref_text: seen.append((voice, len(wav))) or FakeVoice())
    t1, t2 = ac.login("09100000011"), ac.login("09100000012")
    with TestClient(m.app, base_url="https://testserver") as a, TestClient(m.app, base_url="https://testserver") as b:
        a.cookies.set("nv_session", t1); b.cookies.set("nv_session", t2)
        good = _tone_wav(6)
        q = {"name": "My voice", "lang": "fa", "consent": 1}
        assert a.post("/me/voices", params={**q, "consent": 0}, content=good).status_code == 422          # no consent
        assert a.post("/me/voices", params=q, content=b"not audio at all" * 200).status_code == 422         # not audio
        assert a.post("/me/voices", params=q, content=_tone_wav(1.2)).status_code == 422                    # too short
        assert a.post("/me/voices", params={**q, "lang": "xx"}, content=good).status_code == 422
        assert a.post("/me/voices", params=q).status_code == 422                                           # empty body
        r = a.post("/me/voices", params=q, content=good)
        assert r.status_code == 200 and r.json()["voice"].startswith("my-")
        v = r.json()["voice"]
        assert [x["voice"] for x in a.get("/me/voices").json()["voices"]] == [v] and b.get("/me/voices").json()["voices"] == []
        # the owner can speak with it (web session); the clip reached the engine as a clean 24 kHz WAV
        assert a.post("/tts", json={"text": "Hello", "voice": v}).status_code == 200 and seen and seen[0][0] == v
        # nobody else can
        assert b.post("/tts", json={"text": "Hello", "voice": v}).status_code == 404
        assert b.post("/me/voices/%s/delete" % v[3:]).status_code == 404
        # the owner's own API key works too
        key = ac.create_api_key(ac.session_user(t1)[0])
        with TestClient(m.app) as sw:
            assert sw.post("/tts", json={"text": "Hello again", "voice": v}, headers={"X-API-Key": key}).status_code == 200
        # per-account limit (free = 2), then delete frees a slot and removes the file
        m.hits.clear()
        assert a.post("/me/voices", params={**q, "name": "Second"}, content=good).status_code == 200
        assert a.post("/me/voices", params={**q, "name": "Third"}, content=good).status_code == 409
        assert a.post("/me/voices/%s/delete" % v[3:]).status_code == 200
        assert not (ac.voices_dir() / f"{v[3:]}.wav").exists()
        assert a.post("/tts", json={"text": "Hello", "voice": v}).status_code == 404
        m.hits.clear()
        assert a.post("/me/voices", params={**q, "name": "Third"}, content=good).status_code == 200


def test_admin_signups_list():
    import app.accounts as ac
    ac._get_or_create_user("09100000021")
    ac._get_or_create_user("farasa:u-77", "newbie@example.com")
    with TestClient(m.app) as c:
        assert c.get("/admin/api/signups").status_code == 401                          # admin key required
        j = c.get("/admin/api/signups", headers=H).json()
        assert j["total"] >= 2 and j["last_24h"] >= 2 and j["last_7d"] >= 2
        by = {s["identifier"]: s for s in j["signups"]}
        assert by["farasa:u-77"]["who"] == "newbie@example.com" and by["farasa:u-77"]["method"].startswith("Farasa")
        assert by["09100000021"]["method"] == "SMS (phone)" and by["09100000021"]["plan"] == "free"
        # newest first, and upgrading a customer in the admin shows up as 'upgraded'
        assert j["signups"][0]["created"] >= j["signups"][-1]["created"]
        cu.update(by["09100000021"]["key_id"], rate_per_min=30, max_chars=600)
        again = {s["identifier"]: s for s in c.get("/admin/api/signups", headers=H).json()["signups"]}
        assert again["09100000021"]["plan"] == "upgraded"
        assert 'id="su"' in c.get("/admin").text
