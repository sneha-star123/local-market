"""Customer data access operations."""

import json
from config.db import get_db


class CustomerModel:
    """Operations for the customers table."""

    @staticmethod
    def create_customer(user_id: int, city: str = "", state: str = "", postal_code: str = "", preferred_categories: str = "") -> int:
        db = get_db()
        cur = db.execute(
            """INSERT INTO customers (user_id, city, state, postal_code, preferred_categories, browsing_history)
               VALUES (?, ?, ?, ?, ?, '[]')""",
            (user_id, city.strip(), state.strip(), postal_code.strip(), preferred_categories.strip()),
        )
        customer_id = cur.lastrowid
        db.execute("INSERT OR IGNORE INTO carts (customer_id) VALUES (?)", (customer_id,))
        db.commit()
        return customer_id

    @staticmethod
    def find_by_user_id(user_id: int):
        db = get_db()
        row = db.execute(
            """SELECT c.*, u.full_name, u.email, u.phone, u.address, u.is_active, u.created_at AS user_created_at
               FROM customers c
               JOIN users u ON u.id = c.user_id
               WHERE c.user_id = ?""",
            (user_id,),
        ).fetchone()
        return dict(row) if row else None

    @staticmethod
    def find_by_id(customer_id: int):
        db = get_db()
        row = db.execute(
            """SELECT c.*, u.full_name, u.email, u.phone, u.address, u.is_active
               FROM customers c
               JOIN users u ON u.id = c.user_id
               WHERE c.id = ?""",
            (customer_id,),
        ).fetchone()
        return dict(row) if row else None

    @staticmethod
    def list_all(search: str = ""):
        db = get_db()
        query = """
            SELECT c.*, u.full_name, u.email, u.phone, u.address, u.is_active, u.created_at AS user_created_at,
                   (SELECT COUNT(*) FROM orders o WHERE o.customer_id = c.id) AS order_count,
                   (SELECT COALESCE(SUM(o.total_amount), 0) FROM orders o WHERE o.customer_id = c.id AND o.status != 'Cancelled') AS total_spent
            FROM customers c
            JOIN users u ON u.id = c.user_id
            WHERE 1=1
        """
        params = []
        if search:
            like = f"%{search.strip()}%"
            query += " AND (u.full_name LIKE ? OR u.email LIKE ? OR c.city LIKE ?)"
            params.extend([like, like, like])
        query += " ORDER BY c.created_at DESC"
        rows = db.execute(query, params).fetchall()
        return [dict(r) for r in rows]

    @staticmethod
    def update_profile(customer_id: int, city: str, state: str, postal_code: str, preferred_categories: str) -> None:
        db = get_db()
        db.execute(
            """UPDATE customers
               SET city = ?, state = ?, postal_code = ?, preferred_categories = ?
               WHERE id = ?""",
            (city.strip(), state.strip(), postal_code.strip(), preferred_categories.strip(), customer_id),
        )
        db.commit()

    @staticmethod
    def record_browsing_item(customer_id: int, product_name: str) -> None:
        db = get_db()
        row = db.execute("SELECT browsing_history FROM customers WHERE id = ?", (customer_id,)).fetchone()
        if not row:
            return
        try:
            history = json.loads(row["browsing_history"] or "[]")
        except json.JSONDecodeError:
            history = []
        if product_name in history:
            history.remove(product_name)
        history.insert(0, product_name)
        history = history[:15]
        db.execute(
            "UPDATE customers SET browsing_history = ? WHERE id = ?",
            (json.dumps(history), customer_id),
        )
        db.commit()
