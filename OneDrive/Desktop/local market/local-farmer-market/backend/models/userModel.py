"""User data access operations."""

from werkzeug.security import check_password_hash, generate_password_hash
from config.db import get_db


class UserModel:
    """Operations for the users table."""

    @staticmethod
    def find_by_email(email: str):
        db = get_db()
        row = db.execute("SELECT * FROM users WHERE email = ?", (email.strip().lower(),)).fetchone()
        return dict(row) if row else None

    @staticmethod
    def find_by_id(user_id: int):
        db = get_db()
        row = db.execute(
            """SELECT id, full_name, email, role, phone, address, is_active, created_at, updated_at
               FROM users WHERE id = ?""",
            (user_id,),
        ).fetchone()
        return dict(row) if row else None

    @staticmethod
    def create_user(full_name: str, email: str, password: str, role: str, phone: str = "", address: str = "") -> int:
        db = get_db()
        pw_hash = generate_password_hash(password)
        cur = db.execute(
            """INSERT INTO users (full_name, email, password_hash, role, phone, address, is_active)
               VALUES (?, ?, ?, ?, ?, ?, 1)""",
            (full_name.strip(), email.strip().lower(), pw_hash, role, phone.strip(), address.strip()),
        )
        db.commit()
        return cur.lastrowid

    @staticmethod
    def verify_password(user_row: dict, password: str) -> bool:
        return check_password_hash(user_row["password_hash"], password)

    @staticmethod
    def update_profile(user_id: int, full_name: str, phone: str, address: str) -> None:
        db = get_db()
        db.execute(
            """UPDATE users
               SET full_name = ?, phone = ?, address = ?, updated_at = datetime('now')
               WHERE id = ?""",
            (full_name.strip(), phone.strip(), address.strip(), user_id),
        )
        db.commit()

    @staticmethod
    def update_password(user_id: int, new_password: str) -> None:
        db = get_db()
        pw_hash = generate_password_hash(new_password)
        db.execute(
            "UPDATE users SET password_hash = ?, updated_at = datetime('now') WHERE id = ?",
            (pw_hash, user_id),
        )
        db.commit()

    @staticmethod
    def set_active_status(user_id: int, is_active: bool) -> None:
        db = get_db()
        db.execute(
            "UPDATE users SET is_active = ?, updated_at = datetime('now') WHERE id = ?",
            (1 if is_active else 0, user_id),
        )
        db.commit()
