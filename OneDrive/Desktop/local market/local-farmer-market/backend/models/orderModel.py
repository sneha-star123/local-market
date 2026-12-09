"""Order and order items data access operations."""

import secrets
from datetime import datetime, timedelta, timezone
from config.db import get_db


class OrderModel:
    """Operations for orders and order_items tables."""

    @staticmethod
    def generate_order_number() -> str:
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d")
        suffix = secrets.token_hex(3).upper()
        return f"ORD-{stamp}-{suffix}"

    @staticmethod
    def generate_tracking_number() -> str:
        suffix = secrets.token_hex(4).upper()
        return f"TRK-LFM-{suffix}"

    @staticmethod
    def place_order_from_cart(
        customer_id: int,
        shipping_address: str,
        contact_phone: str,
        payment_method: str = "Cash on Delivery",
        notes: str = "",
    ) -> tuple[dict | None, str | None]:
        db = get_db()
        cart = db.execute("SELECT id FROM carts WHERE customer_id = ?", (customer_id,)).fetchone()
        if not cart:
            return None, "Your shopping cart is empty."

        cart_items = db.execute(
            """SELECT ci.product_id, ci.quantity,
                      p.name, p.price, p.quantity AS available_quantity, p.unit,
                      p.availability_status, p.farmer_id
               FROM cart_items ci
               JOIN products p ON p.id = ci.product_id
               WHERE ci.cart_id = ?""",
            (cart["id"],),
        ).fetchall()

        if not cart_items:
            return None, "Your shopping cart is empty."

        # Validate stock availability for every item
        total_amount = 0.0
        validated_items = []
        for row in cart_items:
            if row["availability_status"] != "available":
                return None, f"Product '{row['name']}' is no longer available."
            if row["quantity"] > row["available_quantity"]:
                return None, f"Insufficient stock for '{row['name']}'. Available: {row['available_quantity']} {row['unit']}."
            subtotal = round(row["price"] * row["quantity"], 2)
            total_amount += subtotal
            validated_items.append((row, subtotal))

        total_amount = round(total_amount, 2)
        order_number = OrderModel.generate_order_number()
        tracking_number = OrderModel.generate_tracking_number()
        est_delivery = (datetime.now(timezone.utc) + timedelta(days=2)).strftime("%Y-%m-%d")

        try:
            cur = db.execute(
                """INSERT INTO orders (order_number, customer_id, total_amount, status, shipping_address, contact_phone, payment_method, notes)
                   VALUES (?, ?, ?, 'Pending', ?, ?, ?, ?)""",
                (order_number, customer_id, total_amount, shipping_address.strip(), contact_phone.strip(), payment_method.strip(), notes.strip()),
            )
            order_id = cur.lastrowid

            for row, subtotal in validated_items:
                db.execute(
                    """INSERT INTO order_items (order_id, product_id, farmer_id, product_name, quantity, unit_price, subtotal, item_status)
                       VALUES (?, ?, ?, ?, ?, ?, ?, 'Pending')""",
                    (order_id, row["product_id"], row["farmer_id"], row["name"], row["quantity"], row["price"], subtotal),
                )
                new_stock = round(row["available_quantity"] - row["quantity"], 2)
                new_status = "out_of_stock" if new_stock <= 0 else "available"
                db.execute(
                    """UPDATE products
                       SET quantity = ?, availability_status = ?, updated_at = datetime('now')
                       WHERE id = ?""",
                    (max(new_stock, 0), new_status, row["product_id"]),
                )

            db.execute(
                """INSERT INTO deliveries (order_id, tracking_number, delivery_status, estimated_delivery, delivery_notes)
                   VALUES (?, ?, 'Pending', ?, 'Order placed and awaiting farmer confirmation.')""",
                (order_id, tracking_number, est_delivery),
            )
            db.execute("DELETE FROM cart_items WHERE cart_id = ?", (cart["id"],))
            db.commit()
        except Exception as exc:
            db.rollback()
            return None, f"Could not place order: {exc}"

        return OrderModel.get_order_by_id(order_id), None

    @staticmethod
    def get_order_by_id(order_id: int):
        db = get_db()
        order = db.execute(
            """SELECT o.*, u.full_name AS customer_name, u.email AS customer_email,
                      d.tracking_number, d.delivery_status, d.driver_name, d.driver_phone,
                      d.estimated_delivery, d.delivery_notes, d.updated_at AS delivery_updated_at
               FROM orders o
               JOIN customers c ON c.id = o.customer_id
               JOIN users u ON u.id = c.user_id
               LEFT JOIN deliveries d ON d.order_id = o.id
               WHERE o.id = ?""",
            (order_id,),
        ).fetchone()
        if not order:
            return None
        order_dict = dict(order)
        items = db.execute(
            """SELECT oi.*, p.image_url, p.unit, f.farm_name
               FROM order_items oi
               JOIN products p ON p.id = oi.product_id
               JOIN farmers f ON f.id = oi.farmer_id
               WHERE oi.order_id = ?""",
            (order_id,),
        ).fetchall()
        order_dict["items"] = [dict(i) for i in items]
        return order_dict

    @staticmethod
    def find_by_order_number(order_number: str):
        db = get_db()
        row = db.execute("SELECT id FROM orders WHERE UPPER(order_number) = UPPER(?)", (order_number.strip(),)).fetchone()
        if not row:
            return None
        return OrderModel.get_order_by_id(row["id"])

    @staticmethod
    def list_customer_orders(customer_id: int):
        db = get_db()
        rows = db.execute(
            """SELECT o.*, d.tracking_number, d.delivery_status, d.estimated_delivery,
                      (SELECT COUNT(*) FROM order_items oi WHERE oi.order_id = o.id) AS item_count
               FROM orders o
               LEFT JOIN deliveries d ON d.order_id = o.id
               WHERE o.customer_id = ?
               ORDER BY o.created_at DESC, o.id DESC""",
            (customer_id,),
        ).fetchall()
        orders = []
        for r in rows:
            od = dict(r)
            items = db.execute(
                """SELECT oi.*, p.image_url, p.unit, f.farm_name
                   FROM order_items oi
                   JOIN products p ON p.id = oi.product_id
                   JOIN farmers f ON f.id = oi.farmer_id
                   WHERE oi.order_id = ?""",
                (od["id"],),
            ).fetchall()
            od["items"] = [dict(i) for i in items]
            orders.append(od)
        return orders

    @staticmethod
    def list_farmer_orders(farmer_id: int, status_filter: str = ""):
        db = get_db()
        query = """
            SELECT DISTINCT o.id, o.order_number, o.status, o.shipping_address, o.contact_phone,
                            o.payment_method, o.created_at,
                            u.full_name AS customer_name, u.email AS customer_email,
                            d.tracking_number, d.delivery_status, d.estimated_delivery
            FROM orders o
            JOIN order_items oi ON oi.order_id = o.id
            JOIN customers c ON c.id = o.customer_id
            JOIN users u ON u.id = c.user_id
            LEFT JOIN deliveries d ON d.order_id = o.id
            WHERE oi.farmer_id = ?
        """
        params = [farmer_id]
        if status_filter:
            query += " AND o.status = ?"
            params.append(status_filter)
        query += " ORDER BY o.created_at DESC, o.id DESC"
        rows = db.execute(query, params).fetchall()
        results = []
        for r in rows:
            od = dict(r)
            items = db.execute(
                """SELECT oi.*, p.image_url, p.unit
                   FROM order_items oi
                   JOIN products p ON p.id = oi.product_id
                   WHERE oi.order_id = ? AND oi.farmer_id = ?""",
                (od["id"], farmer_id),
            ).fetchall()
            od["items"] = [dict(i) for i in items]
            od["farmer_subtotal"] = round(sum(i["subtotal"] for i in od["items"]), 2)
            results.append(od)
        return results

    @staticmethod
    def list_all_orders(search: str = "", status_filter: str = ""):
        db = get_db()
        query = """
            SELECT o.*, u.full_name AS customer_name, u.email AS customer_email,
                   d.tracking_number, d.delivery_status, d.estimated_delivery,
                   (SELECT COUNT(*) FROM order_items oi WHERE oi.order_id = o.id) AS item_count
            FROM orders o
            JOIN customers c ON c.id = o.customer_id
            JOIN users u ON u.id = c.user_id
            LEFT JOIN deliveries d ON d.order_id = o.id
            WHERE 1=1
        """
        params = []
        if search:
            like = f"%{search.strip()}%"
            query += " AND (o.order_number LIKE ? OR u.full_name LIKE ? OR u.email LIKE ?)"
            params.extend([like, like, like])
        if status_filter:
            query += " AND o.status = ?"
            params.append(status_filter)
        query += " ORDER BY o.created_at DESC, o.id DESC"
        return [dict(r) for r in db.execute(query, params).fetchall()]

    @staticmethod
    def update_status(order_id: int, new_status: str, notes: str = "") -> tuple[bool, str]:
        db = get_db()
        order = db.execute("SELECT id, status FROM orders WHERE id = ?", (order_id,)).fetchone()
        if not order:
            return False, "Order not found."

        previous_status = order["status"]
        # Restore stock when transitioning into Cancelled from a non-cancelled state
        if new_status == "Cancelled" and previous_status != "Cancelled":
            items = db.execute("SELECT product_id, quantity FROM order_items WHERE order_id = ?", (order_id,)).fetchall()
            for item in items:
                db.execute(
                    """UPDATE products
                       SET quantity = quantity + ?, availability_status = 'available', updated_at = datetime('now')
                       WHERE id = ?""",
                    (item["quantity"], item["product_id"]),
                )

        db.execute(
            "UPDATE orders SET status = ?, updated_at = datetime('now') WHERE id = ?",
            (new_status, order_id),
        )
        db.execute(
            "UPDATE order_items SET item_status = ? WHERE order_id = ?",
            (new_status, order_id),
        )
        note_text = notes.strip() if notes else f"Order status updated to {new_status}."
        db.execute(
            """UPDATE deliveries
               SET delivery_status = ?, delivery_notes = ?, updated_at = datetime('now')
               WHERE order_id = ?""",
            (new_status, note_text, order_id),
        )
        db.commit()
        return True, f"Order status updated to {new_status}."
