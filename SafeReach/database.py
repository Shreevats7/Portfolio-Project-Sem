"""database.py - creates/upgrades the SQLite database and hands out connections.

init_db() is safe to run on an old safereach.db: migrate() upgrades existing tables in place
(adds missing columns), so your existing users, alerts and shelters are kept.
"""
import os
import sqlite3
from datetime import datetime
from werkzeug.security import generate_password_hash

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "safereach.db")


def now():
    """Current local time as text, e.g. 2026-12-09 14:30:00 (sorts correctly as text)."""
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def connect():
    conn = sqlite3.connect(DB_PATH, timeout=10)   # wait up to 10 s if another thread is writing
    conn.row_factory = sqlite3.Row                # lets us use row["name"]
    conn.execute("PRAGMA foreign_keys = ON")      # make FOREIGN KEY rules work
    conn.execute("PRAGMA journal_mode = WAL")     # lets the SMS worker and the website share the file
    return conn


def alerts_ddl(name="alerts"):
    return f"""
CREATE TABLE {name} (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    disaster_type   TEXT NOT NULL CHECK (disaster_type IN ('Flood','Storm','Cyclone','Landslide','Other')),
    severity        TEXT NOT NULL CHECK (severity IN ('Low','Medium','High','Critical')),
    location        TEXT NOT NULL,
    description     TEXT,
    safety_note     TEXT,
    nearest_shelter TEXT,
    status          TEXT NOT NULL DEFAULT 'draft' CHECK (status IN ('draft','published','cancelled')),
    duration_hours  INTEGER NOT NULL DEFAULT 24,
    created_by      INTEGER NOT NULL REFERENCES users(id),
    created_at      TEXT NOT NULL,
    published_at    TEXT,
    expires_at      TEXT
);"""


SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id                 INTEGER PRIMARY KEY AUTOINCREMENT,
    username           TEXT NOT NULL UNIQUE,            -- admin: 'admin'; citizens: their mobile number
    password_hash      TEXT NOT NULL,
    role               TEXT NOT NULL DEFAULT 'citizen', -- 'admin' or 'citizen'
    created_at         TEXT NOT NULL,
    name               TEXT,
    mobile_number      TEXT,
    preferred_language TEXT NOT NULL DEFAULT 'en',
    sms_opt_in         INTEGER NOT NULL DEFAULT 0       -- 1 = agreed to receive disaster SMS
);

CREATE TABLE IF NOT EXISTS alert_translations (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    alert_id            INTEGER NOT NULL REFERENCES alerts(id) ON DELETE CASCADE,
    language            TEXT NOT NULL CHECK (language IN ('en','kn','hi')),
    title               TEXT NOT NULL,
    message             TEXT NOT NULL,
    safety_instructions TEXT,
    UNIQUE (alert_id, language)
);

CREATE TABLE IF NOT EXISTS shelters (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    name       TEXT NOT NULL,
    address    TEXT NOT NULL,
    latitude   REAL NOT NULL,
    longitude  REAL NOT NULL,
    capacity   INTEGER NOT NULL,
    facilities TEXT,
    contact    TEXT,
    status     TEXT NOT NULL DEFAULT 'available' CHECK (status IN ('available','full')),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

-- One row per SMS we still have to send / have sent. UNIQUE(alert_id, user_id) is what
-- guarantees a person can never be queued twice for the same alert.
CREATE TABLE IF NOT EXISTS sms_queue (
    id                 INTEGER PRIMARY KEY AUTOINCREMENT,
    alert_id           INTEGER NOT NULL REFERENCES alerts(id) ON DELETE CASCADE,
    user_id            INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    phone_number       TEXT NOT NULL,
    message            TEXT NOT NULL,
    status             TEXT NOT NULL DEFAULT 'PENDING',  -- PENDING SENDING ACCEPTED DELIVERED FAILED SKIPPED
    attempts           INTEGER NOT NULL DEFAULT 0,
    next_attempt_at    TEXT NOT NULL,
    gateway_message_id TEXT,
    last_response      TEXT,
    created_at         TEXT NOT NULL,
    updated_at         TEXT NOT NULL,
    UNIQUE (alert_id, user_id)
);

-- History of every attempt / status change (for the admin report).
CREATE TABLE IF NOT EXISTS delivery_logs (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    alert_id     INTEGER REFERENCES alerts(id) ON DELETE CASCADE,
    user_id      INTEGER REFERENCES users(id) ON DELETE SET NULL,
    phone_number TEXT,
    channel      TEXT NOT NULL DEFAULT 'SMS',
    status       TEXT NOT NULL,
    response     TEXT,
    attempts     INTEGER NOT NULL DEFAULT 0,
    created_at   TEXT NOT NULL
);
"""

INDEXES = """
CREATE UNIQUE INDEX IF NOT EXISTS idx_users_mobile ON users(mobile_number) WHERE mobile_number IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_alerts_status_expiry ON alerts(status, expires_at);
CREATE INDEX IF NOT EXISTS idx_queue_due ON sms_queue(status, next_attempt_at);
CREATE INDEX IF NOT EXISTS idx_queue_alert ON sms_queue(alert_id);
CREATE INDEX IF NOT EXISTS idx_logs_alert ON delivery_logs(alert_id);
"""

SAMPLE_SHELTERS = [
    ("Koramangala Govt. School Relief Centre", "4th Block, Koramangala, Bengaluru", 12.9352, 77.6245, 300, "Drinking water, Food, Medical aid, Toilets", "+91 90000 00001"),
    ("Indiranagar Community Hall", "100 Feet Road, Indiranagar, Bengaluru", 12.9784, 77.6408, 200, "Drinking water, Toilets, Power backup", "+91 90000 00002"),
    ("Jayanagar Municipal Relief Centre", "4th Block, Jayanagar, Bengaluru", 12.9250, 77.5938, 250, "Food, Drinking water, First aid", "+91 90000 00003"),
    ("Yelahanka Sports Complex Shelter", "Yelahanka New Town, Bengaluru", 13.1007, 77.5963, 500, "Medical aid, Food, Toilets, Parking", "+91 90000 00004"),
    ("Whitefield Community Centre", "ITPL Main Road, Whitefield, Bengaluru", 12.9698, 77.7500, 220, "Drinking water, Toilets", "+91 90000 00005"),
    ("Rajajinagar College Hall", "West of Chord Road, Rajajinagar, Bengaluru", 12.9915, 77.5520, 350, "Food, Drinking water, Medical aid, Power backup", "+91 90000 00006"),
]


# ---------- migrations: upgrade an OLD database without losing data ----------
def _table_exists(conn, table):
    return conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone() is not None


def _columns(conn, table):
    return [r["name"] for r in conn.execute(f"PRAGMA table_info({table})")]


def migrate(conn):
    # users: new columns for citizens
    if _table_exists(conn, "users"):
        cols = _columns(conn, "users")
        for col, ddl in [("name", "TEXT"), ("mobile_number", "TEXT"),
                         ("preferred_language", "TEXT NOT NULL DEFAULT 'en'"),
                         ("sms_opt_in", "INTEGER NOT NULL DEFAULT 0")]:
            if col not in cols:
                conn.execute(f"ALTER TABLE users ADD COLUMN {col} {ddl}")

    # alerts: the old table did not allow the 'Other' disaster type. SQLite cannot change a
    # CHECK rule, so we rebuild the table (create new, copy rows, drop old, rename new).
    if _table_exists(conn, "alerts"):
        sql = conn.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='alerts'").fetchone()[0]
        if "'Other'" not in sql:
            old_cols = _columns(conn, "alerts")
            conn.commit()
            conn.executescript(
                "PRAGMA foreign_keys = OFF; BEGIN;" + alerts_ddl("alerts_new") +
                f"INSERT INTO alerts_new ({','.join(old_cols)}) SELECT {','.join(old_cols)} FROM alerts;"
                "DROP TABLE alerts; ALTER TABLE alerts_new RENAME TO alerts; COMMIT; PRAGMA foreign_keys = ON;")

    if _table_exists(conn, "alert_translations") and "safety_instructions" not in _columns(conn, "alert_translations"):
        conn.execute("ALTER TABLE alert_translations ADD COLUMN safety_instructions TEXT")

    # delivery_logs: the first version only held fake (simulated) SMS rows. Keep them under another name.
    if _table_exists(conn, "delivery_logs") and "user_id" not in _columns(conn, "delivery_logs"):
        conn.execute("ALTER TABLE delivery_logs RENAME TO delivery_logs_simulated_old")
    conn.commit()


def init_db():
    """Create / upgrade tables, then add the first admin and sample shelters if missing."""
    conn = connect()
    migrate(conn)
    if not _table_exists(conn, "alerts"):
        conn.executescript(alerts_ddl("alerts").replace("CREATE TABLE alerts", "CREATE TABLE IF NOT EXISTS alerts"))
    conn.executescript(SCHEMA)
    conn.executescript(INDEXES)

    if conn.execute("SELECT COUNT(*) FROM users WHERE role='admin'").fetchone()[0] == 0:
        password = os.environ.get("SAFEREACH_ADMIN_PASSWORD", "Admin@123")
        conn.execute("INSERT OR IGNORE INTO users (username, password_hash, role, created_at, name) VALUES (?,?,?,?,?)",
                     ("admin", generate_password_hash(password), "admin", now(), "Administrator"))

    if conn.execute("SELECT COUNT(*) FROM shelters").fetchone()[0] == 0:
        conn.executemany(
            "INSERT INTO shelters (name,address,latitude,longitude,capacity,facilities,contact,status,created_at,updated_at)"
            " VALUES (?,?,?,?,?,?,?,'available',?,?)",
            [s + (now(), now()) for s in SAMPLE_SHELTERS])
    conn.commit()
    conn.close()


if __name__ == "__main__":
    init_db()
    print("Database ready:", DB_PATH)
