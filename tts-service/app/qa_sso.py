"""Google sign-in for tts.ai2qatar.com. Independent of Farasa: this service checks the Google ID token itself, with a
Google OAuth client created for the Qatar AI Institute site, and keeps its own accounts ("qa-google:<sub>")."""
import json
import os
import urllib.error
import urllib.parse
import urllib.request

QA_GOOGLE_CLIENT_ID = os.getenv("QA_GOOGLE_CLIENT_ID", "").strip()      # public identifier of the ai2qatar Google client
TOKENINFO = "https://oauth2.googleapis.com/tokeninfo"


class QaSignInError(Exception):
    """Google did not accept the token (or it is for another app)."""


class QaSignInUnavailable(QaSignInError):
    """Google could not be reached."""


def login_google(id_token: str) -> tuple[str, str]:
    """Blocking: call from a thread. Returns (account id, email). Google validates the signature and expiry; we check
    that the token was issued for OUR client id and that the email is verified."""
    if not QA_GOOGLE_CLIENT_ID:
        raise QaSignInUnavailable("QA_GOOGLE_CLIENT_ID is not set")
    url = TOKENINFO + "?" + urllib.parse.urlencode({"id_token": id_token})
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "QatarAITTS/1.0"}), timeout=10) as r:
            info = json.loads(r.read().decode() or "{}")
    except urllib.error.HTTPError as e:
        if 400 <= e.code < 500:
            raise QaSignInError(f"google answered {e.code}") from e
        raise QaSignInUnavailable(f"google answered {e.code}") from e
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as e:
        raise QaSignInUnavailable(str(e)[:100]) from e
    if info.get("aud") != QA_GOOGLE_CLIENT_ID:
        raise QaSignInError("token is for another client")
    if info.get("iss") not in ("accounts.google.com", "https://accounts.google.com"):
        raise QaSignInError("wrong issuer")
    if str(info.get("email_verified")).lower() != "true" or not info.get("sub"):
        raise QaSignInError("email not verified")
    return f"qa-google:{info['sub']}", str(info.get("email") or info.get("name") or "")
