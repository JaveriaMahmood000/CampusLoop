"""SQLite database setup for CampusLoop.

This module is responsible for:
  * opening database connections (one per request),
  * creating the tables when the application starts,
  * inserting a small set of demonstration records on first run.
"""

import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DB_PATH = DATA_DIR / "campusloop.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS items (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    title         TEXT NOT NULL,
    description   TEXT NOT NULL,
    category      TEXT NOT NULL,
    location      TEXT NOT NULL,
    report_type   TEXT NOT NULL CHECK (report_type IN ('Lost', 'Found')),
    report_date   TEXT NOT NULL,            -- date the item was lost or found (YYYY-MM-DD)
    contact_name  TEXT NOT NULL,
    contact_email TEXT NOT NULL,
    reported_by   TEXT NOT NULL CHECK (reported_by IN ('Student', 'Faculty')),
    status        TEXT NOT NULL DEFAULT 'Open'
                  CHECK (status IN ('Open', 'Claimed', 'Returned')),
    created_at    TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS claims (
    id                   INTEGER PRIMARY KEY AUTOINCREMENT,
    item_id              INTEGER NOT NULL,
    claimant_name        TEXT NOT NULL,
    claimant_email       TEXT NOT NULL,
    explanation          TEXT NOT NULL,
    identifying_details  TEXT NOT NULL,
    status               TEXT NOT NULL DEFAULT 'Pending'
                         CHECK (status IN ('Pending', 'Approved', 'Rejected')),
    created_at           TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    FOREIGN KEY (item_id) REFERENCES items (id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_claims_item ON claims (item_id);

-- A person cannot have two pending claims for the same item.
CREATE UNIQUE INDEX IF NOT EXISTS idx_one_pending_claim
    ON claims (item_id, lower(claimant_email))
    WHERE status = 'Pending';
"""


@contextmanager
def get_connection():
    """Open a connection, commit on success, roll back on error, always close."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")  # enforce referential integrity
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db():
    """Create tables if needed and add demonstration data to an empty database."""
    with get_connection() as conn:
        conn.executescript(SCHEMA)
        count = conn.execute("SELECT COUNT(*) FROM items").fetchone()[0]
        if count == 0:
            insert_demo_data(conn)


def _days_ago(days, hour=10):
    moment = datetime.now().replace(hour=hour, minute=0, second=0, microsecond=0)
    return moment - timedelta(days=days)


def insert_demo_data(conn):
    """Fictional records used to demonstrate the application."""
    # (title, description, category, location, type, days ago, name, email, reporter, status)
    items = [
        ("Black wireless earbuds case",
         "Black charging case with a small scratch on the lid. Found on a desk near the window "
         "on the second floor. Earbuds are inside.",
         "Electronics", "Central Library", "Found", 1,
         "Hamza Iqbal", "hamza.iqbal@campus.example", "Student", "Open"),
        ("Navy blue hoodie",
         "Navy hoodie with a white drawstring, size M. Left in the cafeteria after lunch on "
         "Tuesday. Has a small ink mark on the left cuff.",
         "Clothing", "Cafeteria", "Lost", 2,
         "Maryam Siddiqui", "maryam.siddiqui@campus.example", "Student", "Open"),
        ("Student ID card",
         "University student card found near the notice board outside the Business Department. "
         "Holder's name is printed on the front.",
         "Documents", "Business Department", "Found", 3,
         "Dr. Imran Haider", "imran.haider@campus.example", "Faculty", "Open"),
        ("Scientific calculator (Casio fx-991)",
         "Grey scientific calculator with the initials 'S.A.' written on the back cover. "
         "Probably left behind after a statistics lab session.",
         "Electronics", "Computer Laboratories", "Lost", 4,
         "Sana Anwar", "sana.anwar@campus.example", "Student", "Open"),
        ("Silver wristwatch",
         "Silver analogue wristwatch with a brown leather strap. Found beside the running "
         "track after the evening session.",
         "Accessories", "Sports Complex", "Found", 5,
         "Bilal Khan", "bilal.khan@campus.example", "Student", "Open"),
        ("Business Statistics notebook",
         "Blue A4 spiral notebook with handwritten lecture notes for Business Statistics, "
         "chapters 4 to 7. Name written inside the cover.",
         "Books and Notes", "Business Department", "Lost", 6,
         "Ayesha Farooq", "ayesha.farooq@campus.example", "Student", "Open"),
        ("Green insulated water bottle",
         "Dark green steel bottle with a dent near the base and a faded sticker of a mountain. "
         "Found under a seat at the auditorium.",
         "Other", "Main Auditorium", "Found", 7,
         "Prof. Nadia Rauf", "nadia.rauf@campus.example", "Faculty", "Open"),
        ("32 GB USB flash drive",
         "Red USB flash drive on a keyring with a small silver tag. Found plugged into a "
         "computer in Lab 3.",
         "Electronics", "Computer Laboratories", "Found", 9,
         "Usman Tariq", "usman.tariq@campus.example", "Student", "Claimed"),
        ("Black folding umbrella",
         "Compact black umbrella with a wooden handle. Found at the parking area entrance "
         "on a rainy morning.",
         "Accessories", "Parking Area", "Found", 14,
         "Farhan Malik", "farhan.malik@campus.example", "Student", "Returned"),
    ]
    for (title, desc, cat, loc, rtype, ago, name, email, by, status) in items:
        created = _days_ago(ago)
        report_day = (created - timedelta(days=1 if rtype == "Lost" else 0)).strftime("%Y-%m-%d")
        conn.execute(
            """INSERT INTO items (title, description, category, location, report_type,
                                  report_date, contact_name, contact_email, reported_by,
                                  status, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (title, desc, cat, loc, rtype, report_day, name, email, by, status,
             created.strftime("%Y-%m-%d %H:%M:%S")),
        )

    # (item_id, name, email, explanation, identifying details, status, days ago)
    claims = [
        (1, "Zainab Ali", "zainab.ali@campus.example",
         "I lost my earbuds case on Monday afternoon while studying on the second floor of the "
         "library. I left it next to the window desk.",
         "Black case, scratch on the lid, left earbud has a small piece of blue tape.",
         "Pending", 1),
        (1, "Omar Sheikh", "omar.sheikh@campus.example",
         "I think this is my case. I was in the library on Monday and noticed it was missing "
         "when I got home.",
         "Black case. I am not sure about other marks.",
         "Pending", 0),
        (3, "Hassan Raza", "hassan.raza@campus.example",
         "This is my student card. I realised it was missing after I left the Business "
         "Department on Wednesday.",
         "Card has my name and my registration number ending in 2047.",
         "Pending", 2),
        (5, "Kiran Javed", "kiran.javed@campus.example",
         "The watch belongs to me. I took it off before my run and forgot to pick it up.",
         "Silver face with Roman numerals, brown strap with a hand-punched extra hole.",
         "Pending", 3),
        (8, "Talha Mehmood", "talha.mehmood@campus.example",
         "I saved my project report on this drive and left it in Lab 3 last week.",
         "Red drive with a silver tag engraved 'TM'. Contains a folder named FinalReport.",
         "Approved", 6),
        (9, "Rabia Noor", "rabia.noor@campus.example",
         "I left my umbrella at the parking area gate after getting off the shuttle.",
         "Black, wooden handle, with a small knot of red thread tied to the strap.",
         "Approved", 12),
    ]
    for (item_id, name, email, explanation, details, status, ago) in claims:
        conn.execute(
            """INSERT INTO claims (item_id, claimant_name, claimant_email, explanation,
                                   identifying_details, status, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (item_id, name, email, explanation, details, status,
             _days_ago(ago, hour=14).strftime("%Y-%m-%d %H:%M:%S")),
        )
