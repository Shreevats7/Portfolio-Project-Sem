"""sms_gateway.py - talks to the "SMS Gateway for Android" app (capcom6/android-sms-gateway).

How it works: the app runs a small web server on the phone (Local Server mode). We send it
an HTTP request with HTTP Basic authentication, and the phone sends the SMS with its SIM.

Documented API used here (official README + API docs):
  POST /message              body {"textMessage": {"text": "..."}, "phoneNumbers": ["+91..."]}
  GET  /messages/{id}        message state: Pending -> Processed -> Sent -> Delivered (or Failed)
  GET  /health               readiness check
Newer app versions use /messages for sending, older ones use /message, so we try both.
The exact endpoints of YOUR installed version are listed at  http://PHONE_IP:8080/docs
"""
import os
import re
from urllib.parse import quote

import requests
from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env"))

TIMEOUT = (3, 10)   # (seconds to connect, seconds to wait for a reply) - never wait forever


# ---------- configuration (read from .env, never hard-coded) ----------
def _config():
    url = os.environ.get("SMS_GATEWAY_URL", "").strip().rstrip("/")
    return url, os.environ.get("SMS_GATEWAY_USERNAME", ""), os.environ.get("SMS_GATEWAY_PASSWORD", "")


def _optional_send_options():
    """Optional Android SMS Gateway fields from .env (dual-SIM slot, delivery report toggle)."""
    opts = {}
    sim = os.environ.get("SMS_GATEWAY_SIM_NUMBER", "").strip()
    if sim.isdigit() and int(sim) >= 1:
        opts["simNumber"] = int(sim)
    dr = os.environ.get("SMS_GATEWAY_DELIVERY_REPORT", "").strip().lower()
    if dr in ("true", "1", "yes"):
        opts["withDeliveryReport"] = True
    elif dr in ("false", "0", "no"):
        opts["withDeliveryReport"] = False
    return opts


def is_configured():
    url, user, password = _config()
    return url.startswith(("http://", "https://")) and "ANDROID_PHONE_IP" not in url and bool(user and password)


# ---------- phone numbers ----------
def normalize_phone(raw):
    """Return the number as +<country code><digits>, or None if it is not valid.

    Accepts: 9876543210, 09876543210, 919876543210, +91 98765-43210 ...
    Indian numbers must be 10 digits starting with 6-9. Other countries: +<8 to 15 digits>.
    """
    if not raw:
        return None
    s = re.sub(r"[\s\-().]", "", str(raw))
    if re.fullmatch(r"0?[6-9]\d{9}", s):
        return "+91" + s[-10:]
    if re.fullmatch(r"91[6-9]\d{9}", s):
        return "+" + s
    if re.fullmatch(r"\+91[6-9]\d{9}", s):
        return s
    if re.fullmatch(r"\+(?!91)[1-9]\d{7,14}", s):
        return s
    return None


def mask_phone(phone):
    """+919876543210 -> +91******3210 (used on report pages)."""
    p = phone or ""
    return p[:3] + "*" * max(len(p) - 7, 0) + p[-4:] if len(p) > 7 else p


# ---------- HTTP helper ----------
def _request(method, paths, **kwargs):
    """Try each path in turn; move on only when the phone answers 404 (older/newer app version)."""
    url, user, password = _config()
    response = None
    for path in paths:
        response = requests.request(method, url + path, auth=(user, password), timeout=TIMEOUT, **kwargs)
        if response.status_code != 404:
            break
    return response


def _fail(detail, stop):
    return {"ok": False, "message_id": None, "detail": detail, "stop": stop}


def _extract_gateway_error(data):
    """Extract recipient-level or top-level error text from GET /messages/{id} JSON."""
    if not isinstance(data, dict):
        return ""
    errors = []
    if data.get("error"):
        errors.append(str(data["error"]))
    for rec in data.get("recipients") or []:
        if isinstance(rec, dict) and rec.get("error"):
            errors.append(str(rec["error"]))
    return "; ".join(dict.fromkeys(errors))


# ---------- public functions ----------
def send_sms(phone, text):
    """Ask the phone to send one SMS.

    Returns {"ok", "message_id", "detail", "stop"}. ok=True only means the PHONE ACCEPTED the
    request - it does NOT mean the SMS was delivered. "stop" = the whole batch should pause
    (phone unreachable or wrong password).
    """
    if not is_configured():
        return _fail("Gateway not configured (check the .env file)", True)
    body = {"textMessage": {"text": text}, "phoneNumbers": [phone], **_optional_send_options()}
    try:
        r = _request("POST", ["/message", "/messages"], json=body)
    except requests.exceptions.RequestException as err:
        return _fail("Gateway unreachable (%s)" % type(err).__name__, True)
    if 200 <= r.status_code < 300:
        try:
            message_id = r.json().get("id")
        except ValueError:
            message_id = None
        return {"ok": True, "message_id": message_id, "detail": "Accepted by phone (HTTP %d)" % r.status_code, "stop": False}
    if r.status_code in (401, 403):
        return _fail("Gateway rejected the username/password (HTTP %d)" % r.status_code, True)
    return _fail("Gateway error HTTP %d: %s" % (r.status_code, r.text[:120].replace("\n", " ")), r.status_code >= 500)


def get_message_state(message_id):
    """Ask the phone what happened to a message. Returns {"ok", "state", "detail", "stop"}."""
    try:
        r = _request("GET", ["/messages/" + quote(str(message_id), safe=""), "/message/" + quote(str(message_id), safe="")])
    except requests.exceptions.RequestException as err:
        return {"ok": False, "state": None, "detail": "Gateway unreachable (%s)" % type(err).__name__, "stop": True}
    if r.status_code == 200:
        try:
            data = r.json()
            return {"ok": True, "state": data.get("state"), "detail": _extract_gateway_error(data), "stop": False}
        except ValueError:
            pass
    return {"ok": False, "state": None, "detail": "Status check failed (HTTP %d)" % r.status_code, "stop": r.status_code in (401, 403)}


def test_connection():
    """Used by the admin 'Test connection' button. Returns (ok, human readable text)."""
    if not is_configured():
        return False, "Not configured. Copy .env.example to .env and fill in SMS_GATEWAY_URL, USERNAME and PASSWORD."
    try:
        health = _request("GET", ["/health"])
        reached = "Phone reachable"
        if health.status_code == 404:
            reached += " (this app version has no /health page)"
        auth = _request("GET", ["/messages", "/message", "/device"], params={"limit": 1})
    except requests.exceptions.RequestException as err:
        return False, "Cannot reach the phone (%s). Check the IP address, Wi-Fi and that the app's Local Server is running." % type(err).__name__
    if auth.status_code in (401, 403):
        return False, reached + ", but the username or password is wrong."
    if auth.status_code == 200:
        return True, reached + " and the credentials are accepted."
    return True, reached + ". Could not verify credentials on this app version (HTTP %d) - send a test SMS to confirm." % auth.status_code
