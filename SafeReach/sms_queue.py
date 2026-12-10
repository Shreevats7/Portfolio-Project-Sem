"""sms_queue.py - the SMS queue, the background worker, retries and delivery logs.

Flow:  admin publishes an alert  ->  enqueue_alert() adds one row per opted-in citizen
       background worker thread  ->  process_due() sends the rows one by one through sms_gateway
Everything is stored in SQLite, so nothing is lost if the phone is off or the app restarts.
"""
import threading
import time
from datetime import datetime, timedelta

import sms_gateway
from content import ACTIONS, LANGUAGES, SEVERITY_LABELS, SMS_LABELS, TITLES
from database import connect, now

MAX_ATTEMPTS = 3          # automatic attempts per message before an admin must press "Retry"
RETRY_WAIT_SECONDS = 60   # wait this long x attempt number before trying again
PAUSE_BETWEEN_SMS = 1.0   # be gentle with the phone / mobile operator

DEMO_LABEL = " (DEMO)"    # college demo: remove this if you do not want it in the SMS text
_worker_started = False


def _later(seconds):
    return (datetime.now() + timedelta(seconds=seconds)).strftime("%Y-%m-%d %H:%M:%S")


def _log(conn, row, status, response):
    conn.execute("INSERT INTO delivery_logs (alert_id,user_id,phone_number,channel,status,response,attempts,created_at)"
                 " VALUES (?,?,?,?,?,?,?,?)",
                 (row["alert_id"], row["user_id"], row["phone_number"], "SMS", status, (response or "")[:300],
                  row["attempts"], now()))


# ---------- 1. building the SMS text (reviewed, ready-made sentences only) ----------
def build_sms(alert, lang):
    lang = lang if lang in LANGUAGES else "en"
    dtype = alert["disaster_type"]
    title = TITLES[dtype][lang]
    severity = SEVERITY_LABELS[alert["severity"]][lang]
    if lang == "en":
        title, severity = title.upper(), severity.upper()
    lines = ["SAFEREACH ALERT" + DEMO_LABEL,
             "%s - %s" % (title, severity),
             "%s: %s" % (SMS_LABELS["area"][lang], alert["location"]),
             ACTIONS[dtype][lang]]
    if alert["nearest_shelter"]:
        lines.append("%s: %s" % (SMS_LABELS["shelter"][lang], alert["nearest_shelter"]))
    return "\n".join(lines)


# ---------- 2. adding messages to the queue (called once, when an alert is published) ----------
def enqueue_alert(conn, alert_id):
    """Queue one SMS per opted-in citizen. Returns how many NEW rows were added.

    INSERT OR IGNORE + UNIQUE(alert_id, user_id) means calling this twice can never duplicate.
    """
    alert = conn.execute("SELECT * FROM alerts WHERE id=? AND status='published'", (alert_id,)).fetchone()
    if alert is None:
        return 0
    users = conn.execute("SELECT id, mobile_number, preferred_language FROM users "
                         "WHERE role='citizen' AND sms_opt_in=1 AND mobile_number IS NOT NULL").fetchall()
    added = 0
    for u in users:
        phone = sms_gateway.normalize_phone(u["mobile_number"])
        if phone is None:
            continue
        cur = conn.execute("INSERT OR IGNORE INTO sms_queue (alert_id,user_id,phone_number,message,status,attempts,"
                           "next_attempt_at,created_at,updated_at) VALUES (?,?,?,?, 'PENDING',0,?,?,?)",
                           (alert_id, u["id"], phone, build_sms(alert, u["preferred_language"]), now(), now(), now()))
        added += cur.rowcount
    conn.commit()
    return added


# ---------- 3. sending ----------
def skip_expired_queued(conn):
    """Mark queued SMS for expired or non-published alerts as SKIPPED even when the gateway is off."""
    ts = now()
    cur = conn.execute(
        "UPDATE sms_queue SET status='SKIPPED', last_response='Alert expired or withdrawn before sending', updated_at=? "
        "WHERE status='PENDING' AND alert_id IN ("
        "  SELECT id FROM alerts WHERE status != 'published' OR expires_at IS NULL OR expires_at <= ?)",
        (ts, ts),
    )
    if cur.rowcount:
        conn.commit()
    return cur.rowcount


def process_due(limit=20):
    """Send queued messages that are due. Never raises for gateway problems."""
    conn = connect()
    try:
        skip_expired_queued(conn)
        if not sms_gateway.is_configured():
            return 0
        rows = conn.execute("SELECT * FROM sms_queue WHERE status IN ('PENDING','FAILED') AND attempts < ? "
                            "AND next_attempt_at <= ? ORDER BY id LIMIT ?", (MAX_ATTEMPTS, now(), limit)).fetchall()
        sent = 0
        for row in rows:
            # Claim the row so two workers can never send the same SMS.
            claimed = conn.execute("UPDATE sms_queue SET status='SENDING', updated_at=? WHERE id=? "
                                   "AND status IN ('PENDING','FAILED')", (now(), row["id"]))
            conn.commit()
            if claimed.rowcount != 1:
                continue
            alert = conn.execute("SELECT status, expires_at FROM alerts WHERE id=?", (row["alert_id"],)).fetchone()
            if alert is None or alert["status"] != "published" or not alert["expires_at"] or alert["expires_at"] <= now():
                conn.execute("UPDATE sms_queue SET status='SKIPPED', last_response='Alert expired or withdrawn before sending',"
                             " updated_at=? WHERE id=?", (now(), row["id"]))
                conn.commit()
                continue

            result = sms_gateway.send_sms(row["phone_number"], row["message"])
            attempts = row["attempts"] + 1
            if result["ok"]:
                conn.execute("UPDATE sms_queue SET status='ACCEPTED', attempts=?, gateway_message_id=?, last_response=?,"
                             " updated_at=? WHERE id=?", (attempts, result["message_id"], result["detail"], now(), row["id"]))
                status = "ACCEPTED"
            else:
                conn.execute("UPDATE sms_queue SET status='FAILED', attempts=?, next_attempt_at=?, last_response=?,"
                             " updated_at=? WHERE id=?", (attempts, _later(RETRY_WAIT_SECONDS * attempts), result["detail"], now(), row["id"]))
                status = "FAILED"
            _log(conn, {**dict(row), "attempts": attempts}, status, result["detail"])
            conn.commit()
            sent += 1
            if result["stop"]:
                break                      # phone unreachable / wrong password: try again next round
            time.sleep(PAUSE_BETWEEN_SMS)
        return sent
    finally:
        conn.close()


def refresh_delivery_status(alert_id=None, limit=30):
    """Ask the phone about ACCEPTED messages. Only the phone's own report can make a row DELIVERED."""
    conn = connect()
    changed = 0
    try:
        if not sms_gateway.is_configured():
            return 0
        sql = "SELECT * FROM sms_queue WHERE status='ACCEPTED' AND gateway_message_id IS NOT NULL"
        args = []
        if alert_id:
            sql += " AND alert_id=?"
            args.append(alert_id)
        for row in conn.execute(sql + " ORDER BY id LIMIT ?", args + [limit]).fetchall():
            res = sms_gateway.get_message_state(row["gateway_message_id"])
            if not res["ok"]:
                if res["stop"]:
                    break
                continue
            state = (res["state"] or "").lower()
            if state == "delivered":
                conn.execute("UPDATE sms_queue SET status='DELIVERED', last_response='Delivery report received', updated_at=? WHERE id=?", (now(), row["id"]))
                _log(conn, row, "DELIVERED", "Delivery report received from phone")
                changed += 1
            elif state == "failed":
                reason = "Phone reported: failed to send"
                if res.get("detail"):
                    reason += " (%s)" % res["detail"]
                # attempts = MAX so it is NOT re-sent automatically; the admin decides via Retry
                conn.execute("UPDATE sms_queue SET status='FAILED', attempts=?, last_response=?, updated_at=? WHERE id=?",
                             (MAX_ATTEMPTS, reason[:300], now(), row["id"]))
                _log(conn, {**dict(row), "attempts": MAX_ATTEMPTS}, "FAILED", reason)
                changed += 1
            else:
                conn.execute("UPDATE sms_queue SET last_response=?, updated_at=? WHERE id=?",
                             ("Phone state: %s" % (res["state"] or "unknown"), now(), row["id"]))
            conn.commit()
        return changed
    finally:
        conn.close()


def retry_failed(conn, alert_id):
    """Put FAILED rows back to PENDING. ACCEPTED / DELIVERED rows are never touched, so no duplicates."""
    cur = conn.execute("UPDATE sms_queue SET status='PENDING', attempts=0, gateway_message_id=NULL, next_attempt_at=?, updated_at=? "
                       "WHERE alert_id=? AND status='FAILED'", (now(), now(), alert_id))
    conn.commit()
    return cur.rowcount


def recover_interrupted():
    """If the app was closed while sending, we cannot know whether the SMS left the phone.
    Mark such rows FAILED and require a manual Retry, so we never risk a silent duplicate."""
    conn = connect()
    conn.execute("UPDATE sms_queue SET status='FAILED', attempts=?, last_response='Interrupted while sending - check the phone before retrying' "
                 "WHERE status='SENDING'", (MAX_ATTEMPTS,))
    conn.commit()
    conn.close()


# ---------- 4. background worker ----------
def _loop():
    tick = 0
    while True:
        try:
            process_due()
            if tick % 10 == 0:
                refresh_delivery_status()
        except Exception as err:            # the worker must never die
            print("[sms-worker] error:", err)
        tick += 1
        time.sleep(3)


def start_worker():
    global _worker_started
    if _worker_started:
        return
    _worker_started = True
    recover_interrupted()
    threading.Thread(target=_loop, daemon=True, name="sms-worker").start()
    print("[sms-worker] started (gateway configured: %s)" % sms_gateway.is_configured())


def worker_running():
    return _worker_started
