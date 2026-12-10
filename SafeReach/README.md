# SafeReach – Multilingual Disaster Alert System (with real SMS via an Android phone)

Flask + SQLite + Leaflet/OpenStreetMap + Speech Synthesis + Service Worker/IndexedDB + **Android SMS Gateway**.

## What is new in this version
- Citizens register (name, mobile, language, **SMS consent**) and log in.
- Publishing an alert **queues one SMS per opted-in citizen**; a background worker sends them through your Android phone's SIM.
- The alert is always saved first. If the phone is off or unreachable, SMS wait in the queue and can be retried. Nothing crashes.
- Admin: SMS Notification Reports, retry failed, delivery-report check, registered citizens, edit / expire alerts, nearest shelter + safety note, disaster type "Other".
- Your old `safereach.db` is upgraded automatically (data kept). The old fake "SMS simulation" was replaced by the real queue.

## Files
```
app.py            routes (citizens, admin, alerts, SMS reports)
database.py       tables + automatic migrations
sms_gateway.py    talks to the Android app (send, status, connection test, phone validation)
sms_queue.py      queue, background worker, retries, duplicate prevention, delivery logs
content.py        reviewed English/Kannada/Hindi text
.env.example      copy to .env and fill in
templates/ static/
```

## 1. Install and run (Windows + VS Code)
```
py -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
python app.py
```
Open http://127.0.0.1:5000. Admin: `/admin/login` (`admin` / `Admin@123`; set `SAFEREACH_ADMIN_PASSWORD` in `.env` before the first run to change it).

**Upgrading from the previous version?** Keep a backup copy of your old `safereach.db`, put the original next to `app.py`, and run as above. Tables are upgraded in place.

Run with `python app.py` (not `flask run`) so the SMS worker starts. You will see `[sms-worker] started`.

## 2. Set up the Android SMS gateway
1. On the phone open https://github.com/capcom6/android-sms-gateway/releases and download the latest APK. Allow "install unknown apps" for your browser/file manager and install it.
2. Open the app and grant the **SMS (send)** permission when asked. Use a SIM that has SMS credit.
3. Turn **Local Server** ON, then tap **Start Service**. (Switch changes only apply after the service is restarted.)
4. The app shows the phone's **local IP address**, the **username** and **password**. The port is 8080.
5. Connect the phone and the computer to the **same Wi-Fi** (or connect the computer to the phone's hotspot).
6. Edit `.env`:
```
SMS_GATEWAY_URL=http://192.168.1.50:8080      <- your phone's IP
SMS_GATEWAY_USERNAME=<shown in the app>
SMS_GATEWAY_PASSWORD=<shown in the app>
```
7. Restart `python app.py`. Log in as admin > **SMS reports** > **Test connection**, then send a **test SMS** to your own number.

The real endpoints of your installed version are listed at `http://PHONE_IP:8080/docs`. `sms_gateway.py` uses `POST /message` (documented in the project README), also tries `/messages` (newer versions), and checks status with `GET /messages/{id}`.

**Keep it running:** keep the phone on charge, turn off battery optimisation for the app (Settings > Apps > SMS Gateway > Battery > Unrestricted), keep Wi-Fi on, do not swipe the app away, and avoid changing the phone's IP (reserve it in the router if you can).

**Troubleshooting**
- *Cannot reach the phone*: open `http://PHONE_IP:8080/health` in the computer's browser. If it fails: different Wi-Fi, router "client isolation"/guest Wi-Fi (use the phone's hotspot instead), wrong IP, or the service is not started.
- *Username/password wrong (401)*: copy them again from the app; restart Flask after editing `.env`.
- *Accepted but no SMS arrives*: SIM has no credit or signal, wrong default SIM, or the operator blocked it. Check the app's message list on the phone.
- *Alerts queued but never sent*: `.env` missing/incomplete (the dashboard shows a warning) or the worker is not running (start with `python app.py`).

## 3. Demo script
1. Start Flask and the Android app. 2. Register 2+ citizens with real numbers and tick SMS consent (leave one unticked to show it is skipped).
3. Admin: create **Flood / Critical / Bengaluru**, choose a nearest shelter, **Publish**. 4. Phones receive the SMS in each person's language.
5. Citizens open SafeReach, switch language, press Listen, open the Shelter Map. 6. Go offline (DevTools > Network > Offline) and reload `/` and `/map`.
7. Reconnect and show **Admin > SMS reports**.

## 4. How the SMS design avoids problems
- **No duplicates:** `sms_queue` has `UNIQUE(alert_id, user_id)`; editing an alert never queues SMS; Retry only touches FAILED rows.
- **Consent:** only `sms_opt_in = 1` citizens with a valid number are queued.
- **Honest status:** `ACCEPTED` = the phone took the request. `DELIVERED` only after the phone's own delivery report. Many networks give no reports, so "Not confirmed" is normal.
- **Gateway down:** the worker stops after the first failure, retries up to 3 times (1 and 2 minutes apart), then waits for an admin "Retry".
- **Alert ended before sending:** unsent SMS become SKIPPED.
- **Secrets:** gateway URL/password live only in `.env` (git-ignored), never in HTML/JS. Admin pages need login, forms have CSRF tokens, SQL is parameterised, passwords are hashed, phone numbers are masked on report pages.

## 5. Limits and compliance (say these in your viva)
- The software is free but **your SIM operator may charge for SMS**. Kannada/Hindi SMS use Unicode, so each part holds only about 70 characters and longer messages are split into several SMS.
- The phone must stay powered, with signal, and reachable from the computer. Local Wi-Fi works only while both devices share the network. Do **not** expose the phone's port 8080 to the internet.
- The gateway project advises against bulk sending because operators may throttle it. TRAI rules on bulk/commercial SMS may apply beyond a small, consented demo.
- This is a **college demonstration, not a certified government emergency alert system.** SMS texts are labelled "(DEMO)" (change `DEMO_LABEL` in `sms_queue.py`).
- Offline devices cannot receive new website alerts; SMS can still arrive if the mobile network works.
- The Kannada/Hindi wording is ready-made text that native speakers should review. Sample shelters and numbers are fictional.

## 6. Test checklist
| # | Test | How |
|---|------|-----|
| 1 | Connection | Admin > SMS reports > Test connection |
| 2 | Single SMS | Send test SMS |
| 3 | Several recipients | Register 2+ opted-in citizens, publish |
| 4 | Consent | A citizen without the tick receives nothing |
| 5 | Gateway offline | Stop the Android service, publish: alert is live, SMS stay pending/failed |
| 6 | No duplicates | Edit the live alert: no new SMS |
| 7 | Retry | Start the gateway, press Retry failed: only failed ones are sent |
| 8 | Languages | Citizens with en/kn/hi get their language |
| 9 | Offline website | DevTools offline after one online visit |
| 10 | Report | Admin > SMS reports |
