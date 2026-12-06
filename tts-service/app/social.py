"""Sign in with Google / Apple: verifies the ID token the browser got from the provider (signature, issuer, audience, expiry).
No client secret is needed for this flow, only the public client ids (env GOOGLE_CLIENT_ID, APPLE_CLIENT_ID)."""
import os

import jwt  # PyJWT

GOOGLE_CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID", "").strip()
APPLE_CLIENT_ID = os.getenv("APPLE_CLIENT_ID", "").strip()          # the "Services ID" of Sign in with Apple

_google_keys = jwt.PyJWKClient("https://www.googleapis.com/oauth2/v3/certs", cache_keys=True)
_apple_keys = jwt.PyJWKClient("https://appleid.apple.com/auth/keys", cache_keys=True)


class SocialError(Exception):
    pass


def _decode(token: str, keys: "jwt.PyJWKClient", audience: str, issuers: set) -> dict:
    if not audience:
        raise SocialError("not configured")
    try:
        key = keys.get_signing_key_from_jwt(token).key
        claims = jwt.decode(token, key, algorithms=["RS256"], audience=audience,
                            options={"require": ["exp", "iat", "sub", "iss", "aud"]}, leeway=30)
    except Exception as e:                              # bad signature, expired, wrong audience, key fetch failed, ...
        raise SocialError(str(e)[:120]) from e
    if claims.get("iss") not in issuers:
        raise SocialError("wrong issuer")
    return claims


def verify_google(token: str) -> tuple[str, str]:
    """Blocking (may fetch Google's keys): call from a thread. Returns (sub, email)."""
    c = _decode(token, _google_keys, GOOGLE_CLIENT_ID, {"https://accounts.google.com", "accounts.google.com"})
    if not c.get("email") or c.get("email_verified") not in (True, "true"):
        raise SocialError("email not verified")
    return str(c["sub"]), str(c["email"]).lower()


def verify_apple(token: str) -> tuple[str, str]:
    """Blocking: call from a thread. Returns (sub, email); email can be empty or an Apple private-relay address."""
    c = _decode(token, _apple_keys, APPLE_CLIENT_ID, {"https://appleid.apple.com"})
    return str(c["sub"]), str(c.get("email") or "").lower()
