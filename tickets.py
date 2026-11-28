import re
import sqlite3
from contextlib import closing
from dataclasses import dataclass


CATEGORIES = ("incident", "service_request")
SEED_TICKETS = [
    ("Second-floor Wi-Fi unavailable", "Several employees on the second floor cannot join office Wi-Fi.", "incident", "open"),
    ("Payroll portal fails to load", "Several employees reported a payroll portal outage. The application team is investigating.", "incident", "in_progress"),
    ("Install approved spreadsheet software", "An employee requested a standard spreadsheet software installation.", "service_request", "resolved"),
]
SEARCH_ALIASES = {
    "wifi": ("wi", "fi", "wireless"),
    "wireless": ("wi", "fi", "wifi"),
    "2nd": ("second",),
    "second": ("2nd",),
}
STOP_WORDS = set("a an are check do for i is it me my of on or please the there to we with".split())


@dataclass(frozen=True)
class Draft:
    title: str
    description: str
    category: str


def new_database():
    with closing(connect()) as db, db:
        db.execute("""
            CREATE TABLE tickets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL, description TEXT NOT NULL,
                category TEXT NOT NULL CHECK(category IN ('incident', 'service_request')),
                status TEXT NOT NULL CHECK(status IN ('open', 'in_progress', 'resolved'))
            )
        """)
        db.executemany(
            "INSERT INTO tickets (title, description, category, status) VALUES (?, ?, ?, ?)",
            SEED_TICKETS,
        )
        db.commit()
        return db.serialize()


def connect(image=None):
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    if image is not None:
        db.deserialize(image)
    return db


def ticket(result):
    return {"id": f"IT-{result['id']:04d}", "title": result["title"],
            "description": result["description"], "category": result["category"],
            "status": result["status"]}


def list_tickets(image):
    with closing(connect(image)) as db:
        return [ticket(row) for row in db.execute("SELECT * FROM tickets ORDER BY id")]


def words(text):
    normalized = re.sub(r"\bwi[\s-]*fi\b", "wifi", text.lower())
    return set(re.findall(r"[a-z0-9]+", normalized)) - STOP_WORDS


def search_tickets(image, query):
    terms = words(query)
    if not terms:
        return []
    ranked = []
    for record in list_tickets(image):
        title_words = words(record["title"])
        description_words = words(record["description"])
        score = 0
        for term in terms:
            variants = {term, *SEARCH_ALIASES.get(term, ())}
            score += 2 * bool(variants & title_words) + bool(variants & description_words)
        if score:
            ranked.append((score, record))
    ranked.sort(key=lambda item: (-item[0], item[1]["id"]))
    return [record for _, record in ranked[:4]]


def get_ticket(image, ticket_id):
    match = re.fullmatch(r"(?:IT-)?([0-9]{1,6})", ticket_id.strip(), re.I)
    if not match:
        return None
    with closing(connect(image)) as db:
        row = db.execute("SELECT * FROM tickets WHERE id = ?", (int(match[1]),)).fetchone()
        return ticket(row) if row else None


def duplicate_ticket(db, title, category):
    return db.execute(
        """
        SELECT * FROM tickets
        WHERE lower(title) = lower(?) AND category = ? AND status != 'resolved'
        ORDER BY id LIMIT 1
        """,
        (title, category),
    ).fetchone()


def matching_draft(image, draft):
    with closing(connect(image)) as db:
        row = duplicate_ticket(db, draft.title, draft.category)
        return ticket(row) if row else None


def save_ticket(image, draft):
    """Called by the UI after approval. Return the new database image and record."""
    with closing(connect(image)) as db, db:
        duplicate = duplicate_ticket(db, draft.title, draft.category)
        if duplicate:
            return image, ticket(duplicate), False
        cur = db.execute(
            "INSERT INTO tickets (title, description, category, status) VALUES (?, ?, ?, 'open')",
            (draft.title, draft.description, draft.category),
        )
        row = db.execute("SELECT * FROM tickets WHERE id = ?", (cur.lastrowid,)).fetchone()
        db.commit()
        return db.serialize(), ticket(row), True
