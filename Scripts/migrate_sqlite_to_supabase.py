"""Optional one-time import of an existing flashcards.db into the signed-in account.
Run from the project root after configuring .env:
    python Scripts/migrate_sqlite_to_supabase.py
"""
import os
import sqlite3
from datetime import datetime
from pathlib import Path
from getpass import getpass
from dotenv import load_dotenv
from supabase import create_client

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "flashcards.db"
load_dotenv(ROOT / ".env")
URL = os.getenv("SUPABASE_URL")
KEY = os.getenv("SUPABASE_PUBLISHABLE_KEY")


def rows(conn, table):
    try:
        cur = conn.execute(f"SELECT * FROM {table}")
        names = [d[0] for d in cur.description]
        return [dict(zip(names, row)) for row in cur.fetchall()]
    except sqlite3.Error:
        return []


def main():
    if not URL or not KEY:
        raise SystemExit("Missing SUPABASE_URL or SUPABASE_PUBLISHABLE_KEY in .env")
    if not DB_PATH.exists():
        raise SystemExit(f"No local database found at {DB_PATH}")

    email = input("Supabase account email: ").strip()
    password = getpass("Supabase account password: ")
    client = create_client(URL, KEY)
    auth = client.auth.sign_in_with_password({"email": email, "password": password})
    if not auth.session:
        raise SystemExit("Login failed; no active session was returned.")
    user_id = auth.user.id

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cards = rows(conn, "flashcards")
    history = rows(conn, "practice_history")
    mistakes = rows(conn, "mistake_notebook")
    conn.close()

    print(f"Found {len(cards)} flashcards, {len(history)} practice sessions, {len(mistakes)} mistakes.")
    confirm = input("Import these records into the signed-in Supabase account? Type IMPORT to continue: ")
    if confirm != "IMPORT":
        print("Cancelled. No records were uploaded.")
        return

    def send(table, records):
        count = 0
        for offset in range(0, len(records), 100):
            batch = records[offset:offset + 100]
            for record in batch:
                record["user_id"] = user_id
            if batch:
                client.table(table).insert(batch).execute()
                count += len(batch)
        return count

    card_payload = []
    for r in cards:
        card_payload.append({
            "topic": r.get("topic") or "General",
            "question": r.get("question") or "",
            "answer": r.get("answer") or "",
            "created_at": r.get("created_at") or datetime.now().isoformat(timespec="seconds"),
            "difficulty": r.get("difficulty") if r.get("difficulty") in ("Easy", "Medium", "Hard") else "Medium",
            "is_favorite": bool(r.get("is_favorite", False)),
            "category": r.get("category") or "General",
            "next_review": r.get("next_review") or None,
            "interval_days": int(r.get("interval_days") or 0),
            "repetitions": int(r.get("repetitions") or 0),
            "last_reviewed": r.get("last_reviewed") or None,
        })
    history_payload = [{
        "topic": r.get("topic") or "General",
        "total_questions": int(r.get("total_questions") or 0),
        "correct_answers": int(r.get("correct_answers") or 0),
        "accuracy": float(r.get("accuracy") or 0),
        "completed_at": r.get("completed_at") or datetime.now().isoformat(timespec="seconds"),
    } for r in history]
    mistake_payload = [{
        "topic": r.get("topic") or "General",
        "question": r.get("question") or "",
        "correct_answer": r.get("correct_answer") or "",
        "user_answer": r.get("user_answer") or "",
        "source": r.get("source") or "Imported",
        "created_at": r.get("created_at") or datetime.now().isoformat(timespec="seconds"),
        "mastered": bool(r.get("mastered", False)),
    } for r in mistakes]

    print("Uploading records...")
    total_cards = send("fcg_flashcards", card_payload)
    total_history = send("fcg_practice_history", history_payload)
    total_mistakes = send("fcg_mistake_notebook", mistake_payload)
    print("Migration complete:")
    print(f"  Flashcards: {total_cards}")
    print(f"  Practice sessions: {total_history}")
    print(f"  Mistakes: {total_mistakes}")
    print("Your local flashcards.db was not changed or deleted.")
    client.auth.sign_out()


if __name__ == "__main__":
    main()
