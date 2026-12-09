"""Direct Farmer-to-Customer messaging data access operations."""

from config.db import get_db


class MessageModel:
    """Operations for the farmer_messages table."""

    @staticmethod
    def create_message(
        farmer_id: int,
        customer_id: int | None,
        product_id: int | None,
        sender_name: str,
        sender_email: str,
        sender_phone: str,
        subject: str,
        message: str,
    ) -> int:
        db = get_db()
        cur = db.execute(
            """INSERT INTO farmer_messages
               (farmer_id, customer_id, product_id, sender_name, sender_email, sender_phone, subject, message, status)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'open')""",
            (
                farmer_id,
                customer_id,
                product_id,
                sender_name.strip(),
                sender_email.strip().lower(),
                sender_phone.strip(),
                subject.strip(),
                message.strip(),
            ),
        )
        db.commit()
        return cur.lastrowid

    @staticmethod
    def list_for_farmer(farmer_id: int):
        db = get_db()
        rows = db.execute(
            """SELECT fm.*, p.name AS product_name
               FROM farmer_messages fm
               LEFT JOIN products p ON p.id = fm.product_id
               WHERE fm.farmer_id = ?
               ORDER BY fm.created_at DESC, fm.id DESC""",
            (farmer_id,),
        ).fetchall()
        return [dict(r) for r in rows]

    @staticmethod
    def list_for_customer(customer_id: int):
        db = get_db()
        rows = db.execute(
            """SELECT fm.*, f.farm_name, f.farm_location, u.full_name AS farmer_name, u.phone AS farmer_phone,
                      p.name AS product_name
               FROM farmer_messages fm
               JOIN farmers f ON f.id = fm.farmer_id
               JOIN users u ON u.id = f.user_id
               LEFT JOIN products p ON p.id = fm.product_id
               WHERE fm.customer_id = ?
               ORDER BY fm.created_at DESC, fm.id DESC""",
            (customer_id,),
        ).fetchall()
        return [dict(r) for r in rows]

    @staticmethod
    def find_by_id(message_id: int):
        db = get_db()
        row = db.execute("SELECT * FROM farmer_messages WHERE id = ?", (message_id,)).fetchone()
        return dict(row) if row else None

    @staticmethod
    def reply_to_message(message_id: int, reply_text: str) -> None:
        db = get_db()
        db.execute(
            """UPDATE farmer_messages
               SET farmer_reply = ?, status = 'replied', replied_at = datetime('now')
               WHERE id = ?""",
            (reply_text.strip(), message_id),
        )
        db.commit()
