import json
import sqlite3
from contextlib import contextmanager
from datetime import date, datetime
from pathlib import Path

from config import DEFAULT_SLOTS_PER_DAY, DEFAULT_SLOT_TIMES, DEFAULT_WORKING_DAYS

DB_PATH = Path(__file__).parent / "data" / "bot.db"


@contextmanager
def get_db():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db():
    with get_db() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS appointments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                username TEXT,
                full_name TEXT NOT NULL,
                phone TEXT NOT NULL,
                appointment_date TEXT NOT NULL,
                time_slot TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'active',
                created_at TEXT NOT NULL,
                note TEXT DEFAULT '',
                device TEXT NOT NULL DEFAULT '',
                promo_code TEXT NOT NULL DEFAULT '',
                discount_percent INTEGER NOT NULL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS questions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                username TEXT,
                full_name TEXT NOT NULL,
                text TEXT NOT NULL,
                answer TEXT DEFAULT '',
                status TEXT NOT NULL DEFAULT 'pending',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS promo_codes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                code TEXT NOT NULL UNIQUE,
                discount_percent INTEGER NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS price_list (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                price TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS service_centers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                address TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
        """)

        for column_sql in (
            "ALTER TABLE appointments ADD COLUMN device TEXT NOT NULL DEFAULT ''",
            "ALTER TABLE appointments ADD COLUMN promo_code TEXT NOT NULL DEFAULT ''",
            "ALTER TABLE appointments ADD COLUMN discount_percent "
            "INTEGER NOT NULL DEFAULT 0",
        ):
            try:
                conn.execute(column_sql)
            except sqlite3.OperationalError:
                pass  # колонка уже существует (более старая база данных)

        defaults = {
            "working_days": json.dumps(DEFAULT_WORKING_DAYS),
            "slot_times": json.dumps(DEFAULT_SLOT_TIMES),
            "slots_per_day": json.dumps(DEFAULT_SLOTS_PER_DAY),
        }
        for key, value in defaults.items():
            conn.execute(
                "INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)",
                (key, value),
            )


def get_setting(key: str, default=None):
    with get_db() as conn:
        row = conn.execute(
            "SELECT value FROM settings WHERE key = ?", (key,)
        ).fetchone()
        if row is None:
            return default
        return json.loads(row["value"])


def set_setting(key: str, value):
    with get_db() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)",
            (key, json.dumps(value)),
        )


def get_working_days() -> list[int]:
    return get_setting("working_days", DEFAULT_WORKING_DAYS)


def get_slot_times() -> list[str]:
    return get_setting("slot_times", DEFAULT_SLOT_TIMES)


def get_slots_per_day() -> int:
    return get_setting("slots_per_day", DEFAULT_SLOTS_PER_DAY)


def set_working_days(days: list[int]):
    set_setting("working_days", sorted(days))


def set_slot_times(times: list[str]):
    set_setting("slot_times", times)
    set_setting("slots_per_day", len(times))


def is_working_day(d: date) -> bool:
    return d.weekday() in get_working_days()


def get_booked_slots(appointment_date: str, exclude_id: int | None = None) -> set[str]:
    with get_db() as conn:
        if exclude_id:
            rows = conn.execute(
                """SELECT time_slot FROM appointments
                   WHERE appointment_date = ? AND status IN ('active', 'pending')
                   AND id != ?""",
                (appointment_date, exclude_id),
            ).fetchall()
        else:
            rows = conn.execute(
                """SELECT time_slot FROM appointments
                   WHERE appointment_date = ? AND status IN ('active', 'pending')""",
                (appointment_date,),
            ).fetchall()
    return {row["time_slot"] for row in rows}


def get_available_slots(appointment_date: str) -> list[str]:
    booked = get_booked_slots(appointment_date)
    return [t for t in get_slot_times() if t not in booked]


def create_appointment(
    user_id: int,
    username: str | None,
    full_name: str,
    phone: str,
    appointment_date: str,
    time_slot: str,
    device: str = "",
    promo_code: str = "",
    discount_percent: int = 0,
) -> int:
    with get_db() as conn:
        cursor = conn.execute(
            """INSERT INTO appointments
               (user_id, username, full_name, phone, appointment_date,
                time_slot, status, created_at, device, promo_code, discount_percent)
               VALUES (?, ?, ?, ?, ?, ?, 'pending', ?, ?, ?, ?)""",
            (
                user_id, username, full_name, phone,
                appointment_date, time_slot,
                datetime.now().isoformat(), device,
                promo_code, discount_percent,
            ),
        )
        return cursor.lastrowid


def get_appointment(appointment_id: int) -> dict | None:
    with get_db() as conn:
        row = conn.execute(
            "SELECT * FROM appointments WHERE id = ?", (appointment_id,)
        ).fetchone()
    return dict(row) if row else None


def get_active_appointments() -> list[dict]:
    with get_db() as conn:
        rows = conn.execute(
            """SELECT * FROM appointments WHERE status = 'active'
               ORDER BY appointment_date, time_slot"""
        ).fetchall()
    return [dict(r) for r in rows]


def get_pending_appointments() -> list[dict]:
    with get_db() as conn:
        rows = conn.execute(
            """SELECT * FROM appointments WHERE status = 'pending'
               ORDER BY created_at"""
        ).fetchall()
    return [dict(r) for r in rows]


def confirm_appointment(appointment_id: int) -> bool:
    apt = get_appointment(appointment_id)
    if not apt or apt["status"] != "pending":
        return False
    with get_db() as conn:
        conn.execute(
            "UPDATE appointments SET status = 'active' WHERE id = ?",
            (appointment_id,),
        )
    return True


def reject_appointment(appointment_id: int) -> bool:
    apt = get_appointment(appointment_id)
    if not apt or apt["status"] != "pending":
        return False
    with get_db() as conn:
        conn.execute(
            "UPDATE appointments SET status = 'rejected' WHERE id = ?",
            (appointment_id,),
        )
    return True


def reschedule_appointment(appointment_id: int, new_date: str, new_time: str) -> bool:
    apt = get_appointment(appointment_id)
    if not apt or apt["status"] != "active":
        return False
    if new_time in get_booked_slots(new_date, exclude_id=appointment_id):
        return False
    with get_db() as conn:
        conn.execute(
            """UPDATE appointments
               SET appointment_date = ?, time_slot = ?
               WHERE id = ?""",
            (new_date, new_time, appointment_id),
        )
    return True


def cancel_appointment(appointment_id: int):
    with get_db() as conn:
        conn.execute(
            "UPDATE appointments SET status = 'cancelled' WHERE id = ?",
            (appointment_id,),
        )


def create_question(
    user_id: int,
    username: str | None,
    full_name: str,
    text: str,
) -> int:
    with get_db() as conn:
        cursor = conn.execute(
            """INSERT INTO questions
               (user_id, username, full_name, text, status, created_at)
               VALUES (?, ?, ?, ?, 'pending', ?)""",
            (user_id, username, full_name, text, datetime.now().isoformat()),
        )
        return cursor.lastrowid


def get_question(question_id: int) -> dict | None:
    with get_db() as conn:
        row = conn.execute(
            "SELECT * FROM questions WHERE id = ?", (question_id,)
        ).fetchone()
    return dict(row) if row else None


def get_pending_questions() -> list[dict]:
    with get_db() as conn:
        rows = conn.execute(
            """SELECT * FROM questions WHERE status = 'pending'
               ORDER BY created_at"""
        ).fetchall()
    return [dict(r) for r in rows]


def answer_question(question_id: int, answer: str):
    with get_db() as conn:
        conn.execute(
            """UPDATE questions SET answer = ?, status = 'answered'
               WHERE id = ?""",
            (answer, question_id),
        )


def get_calendar_summary(days_ahead: int = 30) -> list[dict]:
    from datetime import timedelta

    working = get_working_days()
    slot_times = get_slot_times()
    result = []
    today = date.today()

    for i in range(days_ahead):
        d = today + timedelta(days=i)
        if d.weekday() not in working:
            continue
        date_str = d.isoformat()
        booked = get_booked_slots(date_str)
        free = len(slot_times) - len(booked)
        result.append({
            "date": date_str,
            "weekday": d.weekday(),
            "total_slots": len(slot_times),
            "free_slots": free,
            "booked_slots": sorted(booked),
            "available_slots": [t for t in slot_times if t not in booked],
        })
    return result


def create_promo_code(code: str, discount_percent: int) -> int | None:
    code = code.strip().upper()
    with get_db() as conn:
        try:
            cursor = conn.execute(
                """INSERT INTO promo_codes (code, discount_percent, created_at)
                   VALUES (?, ?, ?)""",
                (code, discount_percent, datetime.now().isoformat()),
            )
        except sqlite3.IntegrityError:
            return None
        return cursor.lastrowid


def get_promo_code(code: str) -> dict | None:
    code = code.strip().upper()
    with get_db() as conn:
        row = conn.execute(
            "SELECT * FROM promo_codes WHERE code = ?", (code,)
        ).fetchone()
    return dict(row) if row else None


def get_all_promo_codes() -> list[dict]:
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM promo_codes ORDER BY created_at DESC"
        ).fetchall()
    return [dict(r) for r in rows]


def delete_promo_code(promo_id: int):
    with get_db() as conn:
        conn.execute("DELETE FROM promo_codes WHERE id = ?", (promo_id,))


def get_price_list() -> list[dict]:
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM price_list ORDER BY id"
        ).fetchall()
    return [dict(r) for r in rows]


def add_price_item(name: str, price: str) -> int:
    with get_db() as conn:
        cursor = conn.execute(
            """INSERT INTO price_list (name, price, created_at)
               VALUES (?, ?, ?)""",
            (name, price, datetime.now().isoformat()),
        )
        return cursor.lastrowid


def delete_price_item(item_id: int):
    with get_db() as conn:
        conn.execute("DELETE FROM price_list WHERE id = ?", (item_id,))


def get_service_centers() -> list[dict]:
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM service_centers ORDER BY id"
        ).fetchall()
    return [dict(r) for r in rows]


def add_service_center(name: str, address: str) -> int:
    with get_db() as conn:
        cursor = conn.execute(
            """INSERT INTO service_centers (name, address, created_at)
               VALUES (?, ?, ?)""",
            (name, address, datetime.now().isoformat()),
        )
        return cursor.lastrowid


def delete_service_center(center_id: int):
    with get_db() as conn:
        conn.execute("DELETE FROM service_centers WHERE id = ?", (center_id,))
