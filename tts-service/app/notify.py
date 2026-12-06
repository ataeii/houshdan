"""Tells the owner when someone fills in a form: Telegram and/or email, configured by NOTIFY_* variables.
Sending happens in a background thread; a failure is logged and never affects the visitor (the request is
already stored and listed on the admin page)."""
import json
import logging
import os
import smtplib
import threading
import time
import urllib.request
from collections import deque
from email.message import EmailMessage

log = logging.getLogger("tts.notify")
_sent: deque = deque()
MAX_PER_HOUR = 60                       # a flood of fake forms must not flood the owner


def _env(name: str) -> str:
    return os.getenv(name, "").strip()


def _telegram(text: str) -> None:
    token, chat = _env("NOTIFY_TELEGRAM_BOT_TOKEN"), _env("NOTIFY_TELEGRAM_CHAT_ID")
    if not (token and chat):
        return
    req = urllib.request.Request(f"https://api.telegram.org/bot{token}/sendMessage",
                                 data=json.dumps({"chat_id": chat, "text": text}).encode(),
                                 headers={"Content-Type": "application/json"})
    urllib.request.urlopen(req, timeout=15).read()
    log.info("telegram alert sent")


def _email(subject: str, text: str) -> None:
    host, to = _env("NOTIFY_SMTP_HOST"), _env("NOTIFY_EMAIL_TO")
    if not (host and to):
        return
    msg = EmailMessage()
    msg["Subject"], msg["From"], msg["To"] = subject, _env("NOTIFY_EMAIL_FROM") or _env("NOTIFY_SMTP_USER"), to
    msg.set_content(text)
    secure = _env("NOTIFY_SMTP_SECURE") == "true"
    with (smtplib.SMTP_SSL if secure else smtplib.SMTP)(host, int(_env("NOTIFY_SMTP_PORT") or 587), timeout=20) as s:
        if not secure:
            s.ehlo()
            if s.has_extn("starttls"):
                s.starttls()
        if _env("NOTIFY_SMTP_USER"):
            s.login(_env("NOTIFY_SMTP_USER"), os.getenv("NOTIFY_SMTP_PASSWORD", ""))
        s.send_message(msg)
    log.info("email alert sent")


def deliver(subject: str, text: str) -> None:
    for name, fn in (("telegram", lambda: _telegram(f"{subject}\n\n{text}")), ("email", lambda: _email(subject, text))):
        try:
            fn()
        except Exception as exc:        # never log the URL: it contains the bot token
            log.warning("%s alert failed: %s", name, type(exc).__name__)


def send(subject: str, text: str) -> None:
    now = time.time()
    while _sent and now - _sent[0] > 3600:
        _sent.popleft()
    if len(_sent) >= MAX_PER_HOUR:
        log.warning("alert skipped: more than %d in an hour", MAX_PER_HOUR)
        return
    _sent.append(now)
    threading.Thread(target=deliver, args=(subject, text), daemon=True).start()
