"""app.py - the Flask backend for SafeReach.

Run with:  python app.py   then open http://127.0.0.1:5000
"""
import os
import re
import secrets
from datetime import datetime, timedelta
from functools import wraps

from flask import (Flask, abort, flash, g, jsonify, redirect, render_template,
                   request, send_from_directory, session, url_for)
from werkzeug.datastructures import MultiDict
from werkzeug.security import check_password_hash, generate_password_hash

import sms_gateway
import sms_queue
from content import (DISASTER_TYPES, LANGUAGES, MESSAGES, SAFETY, SEVERITIES,
                     SEVERITY_LABELS, TITLES)
from database import connect, init_db, now

app = Flask(__name__)
# In real life set SAFEREACH_SECRET in .env. Never put it in frontend code.
app.secret_key = os.environ.get("SAFEREACH_SECRET", "dev-only-change-me")
app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax")

TIME_FORMAT = "%Y-%m-%d %H:%M:%S"
EXPIRY_CHOICES = [6, 12, 24, 48, 72]


# ---------- database helpers ----------
def db():
    """One database connection per request (closed automatically below)."""
    if "db" not in g:
        g.db = connect()
    return g.db


@app.teardown_appcontext
def close_db(error=None):
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


def alert_state(a):
    """Human-friendly status shown in tables: Draft / Active / Expired / Cancelled."""
    if a["status"] == "published":
        return "Active" if (a["expires_at"] and a["expires_at"] > now()) else "Expired"
    return a["status"].capitalize()


app.jinja_env.globals.update(alert_state=alert_state, mask_phone=sms_gateway.mask_phone)


# ---------- security: login checks + CSRF token ----------
def login_required(view):
    """Admin pages."""
    @wraps(view)
    def wrapper(*args, **kwargs):
        if not session.get("admin_id"):
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapper


def citizen_required(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        if not session.get("user_id"):
            return redirect(url_for("citizen_login"))
        return view(*args, **kwargs)
    return wrapper


@app.before_request
def csrf_protect():
    """Every POST form must carry the secret token we put in the session."""
    if request.method == "POST":
        if not session.get("csrf") or request.form.get("csrf_token") != session["csrf"]:
            abort(400, "Invalid or missing form token. Go back and reload the page.")


@app.context_processor
def inject_globals():
    if "csrf" not in session:
        session["csrf"] = secrets.token_hex(16)
    return {"csrf_token": session["csrf"], "LANGUAGES": LANGUAGES, "SEVERITY_LABELS": SEVERITY_LABELS}


# ---------- citizen pages (public) ----------
@app.route("/")
def home():
    return render_template("index.html")


@app.route("/alert")
def alert_page():          # /alert?id=3  (the page itself is filled in by JavaScript)
    return render_template("alert_detail.html")


@app.route("/map")
def shelter_map():
    return render_template("map.html")


@app.route("/history")
def public_history():
    """Past alerts for citizens (active and expired), shown in the chosen language."""
    lang = request.args.get("lang") or session.get("pref_lang") or "en"
    lang = lang if lang in LANGUAGES else "en"
    items = []
    for a in db().execute("SELECT * FROM alerts WHERE status='published' ORDER BY published_at DESC LIMIT 50"):
        tr = {t["language"]: t for t in db().execute("SELECT * FROM alert_translations WHERE alert_id=?", (a["id"],))}
        chosen = tr.get(lang) or tr.get("en") or (next(iter(tr.values())) if tr else None)
        items.append({"alert": a, "tr": chosen, "state": alert_state(a)})
    return render_template("user_history.html", items=items, lang=lang)


@app.route("/sw.js")
def service_worker():
    """Served from the site root so the service worker can control every page."""
    resp = send_from_directory(app.static_folder, "sw.js", mimetype="application/javascript")
    resp.headers["Cache-Control"] = "no-cache"
    return resp


@app.route("/api/sync")
def api_sync():
    """Everything a citizen's phone needs to save for offline use."""
    conn = db()
    alerts = []
    rows = conn.execute("SELECT * FROM alerts WHERE status='published' AND expires_at > ? "
                        "ORDER BY published_at DESC", (now(),)).fetchall()
    for a in rows:
        translations = {t["language"]: {"title": t["title"], "message": t["message"],
                                        "safety": [x for x in (t["safety_instructions"] or "").split("\n") if x]}
                        for t in conn.execute("SELECT * FROM alert_translations WHERE alert_id=?", (a["id"],))}
        alerts.append({"id": a["id"], "disaster_type": a["disaster_type"], "severity": a["severity"],
                       "location": a["location"], "nearest_shelter": a["nearest_shelter"],
                       "published_at": a["published_at"], "expires_at": a["expires_at"],
                       "translations": translations})
    shelters = [dict(s) for s in conn.execute("SELECT * FROM shelters ORDER BY name")]
    safety = {k: {"titles": TITLES[k], "tips": SAFETY[k]} for k in DISASTER_TYPES}
    resp = jsonify(alerts=alerts, shelters=shelters, safety=safety, synced_at=now())
    resp.headers["Cache-Control"] = "no-store"
    return resp


# ---------- citizens: register / login / account ----------
def start_citizen_session(user):
    session.clear()
    session["user_id"] = user["id"]
    session["user_name"] = user["name"] or "Citizen"
    session["pref_lang"] = user["preferred_language"]


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        f = request.form
        name = f.get("name", "").strip()
        phone = sms_gateway.normalize_phone(f.get("mobile", ""))
        password = f.get("password", "")
        language = f.get("language", "en")
        opt_in = 1 if f.get("sms_opt_in") == "1" else 0
        errors = []
        if not 2 <= len(name) <= 60: errors.append("Name must be 2 to 60 characters.")
        if phone is None: errors.append("Enter a valid mobile number, e.g. 9876543210 or +919876543210.")
        if len(password) < 8: errors.append("Password must be at least 8 characters.")
        if language not in LANGUAGES: errors.append("Choose a valid language.")
        if phone and db().execute("SELECT 1 FROM users WHERE mobile_number=? OR username=?", (phone, phone)).fetchone():
            errors.append("This mobile number is already registered. Please log in.")
        if errors:
            for e in errors:
                flash(e, "error")
            return render_template("register.html", form=f), 400
        cur = db().execute("INSERT INTO users (username,password_hash,role,created_at,name,mobile_number,"
                           "preferred_language,sms_opt_in) VALUES (?,?,?,?,?,?,?,?)",
                           (phone, generate_password_hash(password), "citizen", now(), name, phone, language, opt_in))
        db().commit()
        start_citizen_session(db().execute("SELECT * FROM users WHERE id=?", (cur.lastrowid,)).fetchone())
        flash("Registration complete. " + ("You will receive disaster SMS alerts." if opt_in else "SMS alerts are switched off."), "ok")
        return redirect(url_for("home"))
    return render_template("register.html", form={})


@app.route("/login", methods=["GET", "POST"])
def citizen_login():
    if request.method == "POST":
        phone = sms_gateway.normalize_phone(request.form.get("mobile", ""))
        user = db().execute("SELECT * FROM users WHERE mobile_number=? AND role='citizen'", (phone,)).fetchone() if phone else None
        if user and check_password_hash(user["password_hash"], request.form.get("password", "")):
            start_citizen_session(user)
            return redirect(url_for("home"))
        flash("Wrong mobile number or password.", "error")
    return render_template("citizen_login.html")


@app.route("/account", methods=["GET", "POST"])
@citizen_required
def account():
    user = db().execute("SELECT * FROM users WHERE id=?", (session["user_id"],)).fetchone()
    if user is None:
        session.clear()
        return redirect(url_for("citizen_login"))
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        language = request.form.get("language", "en")
        opt_in = 1 if request.form.get("sms_opt_in") == "1" else 0
        if not 2 <= len(name) <= 60 or language not in LANGUAGES:
            flash("Please enter a valid name and language.", "error")
        else:
            db().execute("UPDATE users SET name=?, preferred_language=?, sms_opt_in=? WHERE id=?",
                         (name, language, opt_in, user["id"]))
            db().commit()
            session["user_name"], session["pref_lang"] = name, language
            flash("Settings saved.", "ok")
        return redirect(url_for("account"))
    return render_template("account.html", user=user)


# ---------- admin: login / logout ----------
@app.route("/admin/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        user = db().execute("SELECT * FROM users WHERE username=? AND role='admin'", (username,)).fetchone()
        if user and check_password_hash(user["password_hash"], password):
            session.clear()                       # fresh session after login
            session["admin_id"] = user["id"]
            session["admin_name"] = user["username"]
            return redirect(url_for("dashboard"))
        flash("Wrong username or password.", "error")
    return render_template("login.html")


@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return redirect(url_for("home"))


# ---------- admin: dashboard ----------
@app.route("/admin")
@login_required
def dashboard():
    conn = db()
    active = conn.execute("SELECT * FROM alerts WHERE status='published' AND expires_at > ? "
                          "ORDER BY published_at DESC", (now(),)).fetchall()
    drafts = conn.execute("SELECT * FROM alerts WHERE status='draft' ORDER BY created_at DESC").fetchall()
    stats = {
        "active": len(active),
        "shelters": conn.execute("SELECT COUNT(*) FROM shelters").fetchone()[0],
        "citizens": conn.execute("SELECT COUNT(*) FROM users WHERE role='citizen'").fetchone()[0],
        "optin": conn.execute("SELECT COUNT(*) FROM users WHERE role='citizen' AND sms_opt_in=1").fetchone()[0],
        "pending": conn.execute("SELECT COUNT(*) FROM sms_queue WHERE status IN ('PENDING','SENDING')").fetchone()[0],
        "failed": conn.execute("SELECT COUNT(*) FROM sms_queue WHERE status='FAILED'").fetchone()[0],
    }
    return render_template("dashboard.html", active=active, drafts=drafts, stats=stats,
                           gateway_ok=sms_gateway.is_configured())


@app.route("/admin/users")
@login_required
def admin_users():
    users = db().execute("SELECT * FROM users WHERE role='citizen' ORDER BY created_at DESC").fetchall()
    return render_template("users_admin.html", users=users)


# ---------- admin: create / edit / publish / expire alerts ----------
def is_duplicate(conn, dtype, location, exclude_id=0):
    row = conn.execute("SELECT id FROM alerts WHERE status='published' AND expires_at > ? "
                       "AND disaster_type=? AND lower(location)=lower(?) AND id != ?",
                       (now(), dtype, location, exclude_id)).fetchone()
    return row is not None


def publish(conn, alert):
    start = datetime.now()
    end = start + timedelta(hours=alert["duration_hours"])
    conn.execute("UPDATE alerts SET status='published', published_at=?, expires_at=? WHERE id=?",
                 (start.strftime(TIME_FORMAT), end.strftime(TIME_FORMAT), alert["id"]))


def queue_sms_after_publish(alert_id):
    """Runs AFTER the alert is saved and committed. A problem here can never undo the alert."""
    try:
        count = sms_queue.enqueue_alert(db(), alert_id)
    except Exception as err:                       # keep the alert published whatever happens
        app.logger.exception("Could not queue SMS")
        flash("Alert published, but queuing SMS failed: %s" % err, "error")
        return
    msg = "Alert published. SMS queued for %d opted-in citizen(s); they are sent in the background." % count
    if count and not sms_gateway.is_configured():
        msg += " The SMS gateway is not configured yet, so they will wait in the queue."
    flash(msg, "ok")


def parse_alert_form(f):
    """Validate the create/edit form. Returns (clean_data, errors)."""
    d = {
        "disaster_type": f.get("disaster_type"),
        "severity": f.get("severity"),
        "location": f.get("location", "").strip(),
        "description": f.get("description", "").strip(),
        "safety_note": f.get("safety_note", "").strip(),
        "nearest_shelter": f.get("nearest_shelter", "").strip(),
        "languages": [l for l in f.getlist("languages") if l in LANGUAGES],
    }
    try:
        d["hours"] = int(f.get("expiry_hours", "24"))
    except ValueError:
        d["hours"] = 0
    errors = []
    if d["disaster_type"] not in DISASTER_TYPES: errors.append("Choose a valid disaster type.")
    if d["severity"] not in SEVERITIES: errors.append("Choose a valid severity.")
    if not 3 <= len(d["location"]) <= 100: errors.append("Location must be 3 to 100 characters.")
    if len(d["description"]) > 500: errors.append("Details must be 500 characters or fewer.")
    if len(d["safety_note"]) > 300: errors.append("Safety note must be 300 characters or fewer.")
    if not d["languages"]: errors.append("Select at least one language.")
    if d["hours"] not in EXPIRY_CHOICES: errors.append("Choose a valid expiry time.")
    if d["nearest_shelter"] and not db().execute("SELECT 1 FROM shelters WHERE name=?", (d["nearest_shelter"],)).fetchone():
        errors.append("Choose a shelter from the list.")
    return d, errors


def write_translations(conn, alert_id, d):
    """Fill alert_translations from the reviewed templates in content.py (no machine translation)."""
    conn.execute("DELETE FROM alert_translations WHERE alert_id=?", (alert_id,))
    for lang in d["languages"]:
        message = MESSAGES[d["disaster_type"]][lang].format(location=d["location"])
        tips = list(SAFETY[d["disaster_type"]][lang])
        if lang == "en":                 # the admin's own extra text is English only
            if d["description"]: message += " " + d["description"]
            if d["safety_note"]: tips.append(d["safety_note"])
        conn.execute("INSERT INTO alert_translations (alert_id,language,title,message,safety_instructions) VALUES (?,?,?,?,?)",
                     (alert_id, lang, TITLES[d["disaster_type"]][lang], message, "\n".join(tips)))


def alert_form_page(form, edit=None, status=400):
    shelters = db().execute("SELECT name FROM shelters ORDER BY name").fetchall()
    return render_template("create_alert.html", form=form, edit=edit, types=DISASTER_TYPES, severities=SEVERITIES,
                           expiry=EXPIRY_CHOICES, shelters=shelters), status


@app.route("/admin/alerts/new", methods=["GET", "POST"])
@login_required
def create_alert():
    if request.method == "GET":
        return alert_form_page(MultiDict(), status=200)

    d, errors = parse_alert_form(request.form)
    action = request.form.get("action")
    if action not in ("draft", "publish"): errors.append("Unknown action.")
    conn = db()
    if not errors and action == "publish" and is_duplicate(conn, d["disaster_type"], d["location"]):
        errors.append("An active %s alert for this location already exists. Expire it first." % d["disaster_type"])
    if errors:
        for e in errors:
            flash(e, "error")
        return alert_form_page(request.form)

    cur = conn.execute("INSERT INTO alerts (disaster_type,severity,location,description,safety_note,nearest_shelter,"
                       "duration_hours,created_by,created_at) VALUES (?,?,?,?,?,?,?,?,?)",
                       (d["disaster_type"], d["severity"], d["location"], d["description"], d["safety_note"],
                        d["nearest_shelter"] or None, d["hours"], session["admin_id"], now()))
    alert_id = cur.lastrowid
    write_translations(conn, alert_id, d)
    if action == "publish":
        publish(conn, {"id": alert_id, "duration_hours": d["hours"]})
    conn.commit()                                   # 1. the alert is saved first ...
    if action == "publish":
        queue_sms_after_publish(alert_id)           # 2. ... only then do we queue SMS
    else:
        flash("Draft saved.", "ok")
    return redirect(url_for("dashboard"))


def get_alert_or_404(alert_id):
    a = db().execute("SELECT * FROM alerts WHERE id=?", (alert_id,)).fetchone()
    if a is None:
        abort(404)
    return a


@app.route("/admin/alerts/<int:alert_id>/edit", methods=["GET", "POST"])
@login_required
def edit_alert(alert_id):
    """Edit a draft or an active alert. Editing NEVER sends SMS (SMS are queued only when publishing)."""
    a = get_alert_or_404(alert_id)
    if alert_state(a) not in ("Draft", "Active"):
        flash("Only drafts and active alerts can be edited.", "error")
        return redirect(url_for("history"))
    conn = db()
    if request.method == "GET":
        langs = [t["language"] for t in conn.execute("SELECT language FROM alert_translations WHERE alert_id=?", (alert_id,))]
        form = MultiDict([("disaster_type", a["disaster_type"]), ("severity", a["severity"]), ("location", a["location"]),
                          ("description", a["description"] or ""), ("safety_note", a["safety_note"] or ""),
                          ("nearest_shelter", a["nearest_shelter"] or ""), ("expiry_hours", str(a["duration_hours"]))]
                         + [("languages", l) for l in langs])
        return alert_form_page(form, edit=a, status=200)

    d, errors = parse_alert_form(request.form)
    if not errors and a["status"] == "published" and is_duplicate(conn, d["disaster_type"], d["location"], a["id"]):
        errors.append("Another active %s alert for this location already exists." % d["disaster_type"])
    if errors:
        for e in errors:
            flash(e, "error")
        return alert_form_page(request.form, edit=a)
    conn.execute("UPDATE alerts SET disaster_type=?,severity=?,location=?,description=?,safety_note=?,nearest_shelter=?,"
                 "duration_hours=? WHERE id=?", (d["disaster_type"], d["severity"], d["location"], d["description"],
                                                  d["safety_note"], d["nearest_shelter"] or None, d["hours"], alert_id))
    if a["status"] == "published":     # for a live alert the hours count from now
        conn.execute("UPDATE alerts SET expires_at=? WHERE id=?",
                     ((datetime.now() + timedelta(hours=d["hours"])).strftime(TIME_FORMAT), alert_id))
    write_translations(conn, alert_id, d)
    conn.commit()
    flash("Alert updated. No new SMS were sent. To warn people about a change, publish a new alert.", "ok")
    return redirect(url_for("dashboard"))


@app.route("/admin/alerts/<int:alert_id>/publish", methods=["POST"])
@login_required
def publish_alert(alert_id):
    a = get_alert_or_404(alert_id)
    if a["status"] != "draft":
        flash("Only drafts can be published.", "error")
    elif is_duplicate(db(), a["disaster_type"], a["location"], a["id"]):
        flash("An active alert of this type for this location already exists.", "error")
    else:
        publish(db(), a)
        db().commit()
        queue_sms_after_publish(alert_id)
    return redirect(url_for("dashboard"))


@app.route("/admin/alerts/<int:alert_id>/expire", methods=["POST"])
@login_required
def expire_alert(alert_id):
    a = get_alert_or_404(alert_id)
    if alert_state(a) == "Active":
        ts = now()
        db().execute("UPDATE alerts SET expires_at=? WHERE id=?", (ts, alert_id))
        db().execute(
            "UPDATE sms_queue SET status='SKIPPED', last_response='Alert expired before sending', updated_at=? "
            "WHERE alert_id=? AND status='PENDING'",
            (ts, alert_id),
        )
        db().commit()
        flash("Alert expired. Citizens stop seeing it the next time they sync; unsent SMS for it are skipped.", "ok")
    return redirect(url_for("dashboard"))


@app.route("/admin/alerts/<int:alert_id>/delete", methods=["POST"])
@login_required
def delete_alert(alert_id):
    a = get_alert_or_404(alert_id)
    if a["status"] == "draft":
        db().execute("DELETE FROM alerts WHERE id=?", (alert_id,))
        db().commit()
        flash("Draft deleted.", "ok")
    return redirect(url_for("dashboard"))


@app.route("/admin/alerts/<int:alert_id>")
@login_required
def alert_admin(alert_id):
    a = get_alert_or_404(alert_id)
    translations = db().execute("SELECT * FROM alert_translations WHERE alert_id=?", (alert_id,)).fetchall()
    counts = {r["status"]: r["c"] for r in db().execute(
        "SELECT status, COUNT(*) c FROM sms_queue WHERE alert_id=? GROUP BY status", (alert_id,))}
    return render_template("alert_admin.html", a=a, translations=translations, counts=counts)


@app.route("/admin/history")
@login_required
def history():
    alerts = db().execute("SELECT a.*, u.username FROM alerts a JOIN users u ON u.id=a.created_by "
                          "ORDER BY a.created_at DESC").fetchall()
    return render_template("history.html", alerts=alerts)


# ---------- admin: SMS reports ----------
@app.route("/admin/sms")
@login_required
def sms_reports():
    conn = db()
    summary = conn.execute("""
        SELECT a.id, a.disaster_type, a.location, a.severity, a.published_at, COUNT(q.id) AS total,
               COALESCE(SUM(q.status IN ('PENDING','SENDING')), 0) AS pending,
               COALESCE(SUM(q.status='ACCEPTED'), 0) AS accepted,
               COALESCE(SUM(q.status='FAILED'), 0) AS failed,
               COALESCE(SUM(q.status='DELIVERED'), 0) AS delivered,
               COALESCE(SUM(q.status='SKIPPED'), 0) AS skipped
        FROM alerts a JOIN sms_queue q ON q.alert_id = a.id
        GROUP BY a.id ORDER BY a.id DESC LIMIT 20""").fetchall()
    details = {}
    if summary:
        ids = [s["id"] for s in summary]
        placeholders = ",".join("?" * len(ids))
        for q in conn.execute(
            f"SELECT q.*, u.name FROM sms_queue q JOIN users u ON u.id=q.user_id "
            f"WHERE q.alert_id IN ({placeholders}) ORDER BY q.id",
            ids,
        ):
            details.setdefault(q["alert_id"], []).append(q)
    return render_template("sms_reports.html", summary=summary, details=details,
                           configured=sms_gateway.is_configured(), worker=sms_queue.worker_running(),
                           gateway_url=os.environ.get("SMS_GATEWAY_URL", ""))


@app.route("/admin/sms/test-connection", methods=["POST"])
@login_required
def sms_test_connection():
    ok, message = sms_gateway.test_connection()
    flash(message, "ok" if ok else "error")
    return redirect(url_for("sms_reports"))


@app.route("/admin/sms/test-send", methods=["POST"])
@login_required
def sms_test_send():
    phone = sms_gateway.normalize_phone(request.form.get("phone", ""))
    if phone is None:
        flash("Enter a valid mobile number for the test SMS.", "error")
    else:
        res = sms_gateway.send_sms(phone, "SafeReach test message. If you can read this, the SMS gateway works.")
        flash("The phone accepted the test SMS. Check that it arrives." if res["ok"] else "Test SMS failed: " + res["detail"],
              "ok" if res["ok"] else "error")
    return redirect(url_for("sms_reports"))


@app.route("/admin/sms/<int:alert_id>/retry", methods=["POST"])
@login_required
def sms_retry(alert_id):
    n = sms_queue.retry_failed(db(), alert_id)
    flash("%d failed message(s) put back in the queue. Accepted/delivered ones are never re-sent." % n, "ok")
    return redirect(url_for("sms_reports"))


@app.route("/admin/sms/<int:alert_id>/check", methods=["POST"])
@login_required
def sms_check(alert_id):
    changed = sms_queue.refresh_delivery_status(alert_id)
    flash("Asked the phone for delivery reports: %d message(s) changed status." % changed, "ok")
    return redirect(url_for("sms_reports"))


# ---------- admin: shelters ----------
def clean_shelter(f):
    errors = []
    name, address = f.get("name", "").strip(), f.get("address", "").strip()
    facilities, contact = f.get("facilities", "").strip(), f.get("contact", "").strip()
    status = f.get("status", "available")
    if not 3 <= len(name) <= 100: errors.append("Name must be 3 to 100 characters.")
    if not 3 <= len(address) <= 200: errors.append("Address must be 3 to 200 characters.")
    if len(facilities) > 200: errors.append("Facilities must be 200 characters or fewer.")
    if contact and not re.fullmatch(r"[0-9+\-\s()]{6,20}", contact): errors.append("Contact must look like a phone number.")
    if status not in ("available", "full"): errors.append("Invalid status.")
    lat = lng = None
    try:
        lat, lng = float(f.get("latitude", "")), float(f.get("longitude", ""))
        if not (-90 <= lat <= 90 and -180 <= lng <= 180): errors.append("Latitude/longitude out of range.")
    except ValueError:
        errors.append("Latitude and longitude must be numbers.")
    try:
        capacity = int(f.get("capacity", ""))
        if capacity < 0: errors.append("Capacity cannot be negative.")
    except ValueError:
        capacity = 0
        errors.append("Capacity must be a whole number.")
    return (name, address, lat, lng, capacity, facilities, contact, status), errors


@app.route("/admin/shelters")
@login_required
def admin_shelters():
    shelters = db().execute("SELECT * FROM shelters ORDER BY name").fetchall()
    edit = None
    if request.args.get("edit", "").isdigit():
        edit = db().execute("SELECT * FROM shelters WHERE id=?", (int(request.args["edit"]),)).fetchone()
    return render_template("shelters_admin.html", shelters=shelters, edit=edit)


@app.route("/admin/shelters/save", methods=["POST"])
@login_required
def save_shelter():
    sid = request.form.get("id", "")
    data, errors = clean_shelter(request.form)
    if errors:
        for e in errors:
            flash(e, "error")
        return redirect(url_for("admin_shelters", edit=sid or None))
    if sid.isdigit():
        db().execute("UPDATE shelters SET name=?,address=?,latitude=?,longitude=?,capacity=?,facilities=?,"
                     "contact=?,status=?,updated_at=? WHERE id=?", data + (now(), int(sid)))
        flash("Shelter updated.", "ok")
    else:
        db().execute("INSERT INTO shelters (name,address,latitude,longitude,capacity,facilities,contact,"
                     "status,created_at,updated_at) VALUES (?,?,?,?,?,?,?,?,?,?)", data + (now(), now()))
        flash("Shelter added.", "ok")
    db().commit()
    return redirect(url_for("admin_shelters"))


@app.route("/admin/shelters/<int:shelter_id>/delete", methods=["POST"])
@login_required
def delete_shelter(shelter_id):
    db().execute("DELETE FROM shelters WHERE id=?", (shelter_id,))
    db().commit()
    flash("Shelter deleted.", "ok")
    return redirect(url_for("admin_shelters"))


init_db()                  # creates / upgrades safereach.db every time the app starts
sms_queue.start_worker()   # background thread that sends queued SMS (works under Gunicorn too)

if __name__ == "__main__":
    app.run(
        host=os.environ.get("SAFEREACH_HOST", "127.0.0.1"),
        port=int(os.environ.get("SAFEREACH_PORT", "5000")),
        debug=True,
        use_reloader=False,                        # no reloader, so only ONE worker thread exists
    )
