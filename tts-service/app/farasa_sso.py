"""Sign-in shared with farasa-iq.com: the browser gets a Google / Apple ID token (with Farasa's own client ids) and this
service hands it to Farasa's API (POST /auth/google | /auth/apple), which verifies it and finds or creates the Farasa
account. The Farasa user id then identifies the account here, so one person = one account on both sites."""
import json
import os
import urllib.error
import urllib.request

FARASA_API = os.getenv("FARASA_API_URL", "https://farasa-iq.com/api").rstrip("/")
GOOGLE_CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID", "").strip()       # Farasa's web client ids (public identifiers)
APPLE_CLIENT_ID = os.getenv("APPLE_CLIENT_ID", "").strip()


class SocialError(Exception):
    """Farasa did not accept the sign-in."""


class FarasaUnavailable(SocialError):
    """Farasa's API could not be reached or answered with a server error."""


def _post(path: str, body: dict) -> dict:
    req = urllib.request.Request(f"{FARASA_API}{path}", data=json.dumps(body).encode(), method="POST",
                                 headers={"Content-Type": "application/json", "Accept": "application/json",
                                          "User-Agent": "FarasaTTS/1.0 (+https://tts.farasa-iq.com)"})   # Cloudflare blocks the default Python-urllib agent (403)
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return json.loads(r.read().decode() or "{}")
    except urllib.error.HTTPError as e:
        if 400 <= e.code < 500:
            raise SocialError(f"farasa answered {e.code}") from e
        raise FarasaUnavailable(f"farasa answered {e.code}") from e
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as e:
        raise FarasaUnavailable(str(e)[:100]) from e


def _identity(data: dict) -> tuple[str, str]:
    u = data.get("user") or {}
    if not u.get("id"):
        raise SocialError("no user in the answer")
    return str(u["id"]), str(u.get("email") or u.get("name") or "")


def login_google(id_token: str) -> tuple[str, str]:
    """Blocking: call from a thread. Returns (farasa_user_id, email-or-name)."""
    return _identity(_post("/auth/google", {"idToken": id_token, "locale": "ar"}))


def login_apple(id_token: str, name: str = "") -> tuple[str, str]:
    return _identity(_post("/auth/apple", {"idToken": id_token, "locale": "ar", **({"name": name} if name else {})}))
