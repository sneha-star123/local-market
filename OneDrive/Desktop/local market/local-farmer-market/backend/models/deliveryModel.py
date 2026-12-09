"""Delivery tracking data access operations."""

from config.db import get_db


class DeliveryModel:
    """Operations for the deliveries table."""

    @staticmethod
    def list_all(status_filter: str = "", search: str = ""):
        db = get_db()
        query = """
            SELECT d.*, o.order_number, o.total_amount, o.shipping_address, o.contact_phone,
                   o.status AS order_status, o.created_at AS order_date,
                   u.full_name AS customer_name, u.email AS customer_email
            FROM deliveries d
            JOIN orders o ON o.id = d.order_id
            JOIN customers c ON c.id = o.customer_id
            JOIN users u ON u.id = c.user_id
            WHERE 1=1
        """
        params = []
        if status_filter:
            query += " AND d.delivery_status = ?"
            params.append(status_filter)
        if search:
            like = f"%{search.strip()}%"
            query += " AND (d.tracking_number LIKE ? OR o.order_number LIKE ? OR u.full_name LIKE ?)"
            params.extend([like, like, like])
        query += " ORDER BY d.updated_at DESC"
        return [dict(r) for r in db.execute(query, params).fetchall()]

    @staticmethod
    def find_by_order_or_tracking(query_str: str):
        db = get_db()
        row = db.execute(
            """SELECT d.*, o.order_number, o.total_amount, o.shipping_address, o.contact_phone,
                      o.status AS order_status, o.created_at AS order_date, o.customer_id,
                      u.full_name AS customer_name
               FROM deliveries d
               JOIN orders o ON o.id = d.order_id
               JOIN customers c ON c.id = o.customer_id
               JOIN users u ON u.id = c.user_id
               WHERE UPPER(d.tracking_number) = UPPER(?) OR UPPER(o.order_number) = UPPER(?)""",
            (query_str.strip(), query_str.strip()),
        ).fetchone()
        return dict(row) if row else None

    @staticmethod
    def update_delivery(delivery_id: int, delivery_status: str, driver_name: str, driver_phone: str, estimated_delivery: str, delivery_notes: str) -> bool:
        db = get_db()
        delivery = db.execute("SELECT order_id FROM deliveries WHERE id = ?", (delivery_id,)).fetchone()
        if not delivery:
            return False
        db.execute(
            """UPDATE deliveries
               SET delivery_status = ?, driver_name = ?, driver_phone = ?,
                   estimated_delivery = ?, delivery_notes = ?, updated_at = datetime('now')
               WHERE id = ?""",
            (
                delivery_status,
                driver_name.strip(),
                driver_phone.strip(),
                estimated_delivery.strip(),
                delivery_notes.strip(),
                delivery_id,
            ),
        )
        db.execute(
            "UPDATE orders SET status = ?, updated_at = datetime('now') WHERE id = ?",
            (delivery_status, delivery["order_id"]),
        )
        db.execute(
            "UPDATE order_items SET item_status = ? WHERE order_id = ?",
            (delivery_status, delivery["order_id"]),
        )
        db.commit()
        return True
