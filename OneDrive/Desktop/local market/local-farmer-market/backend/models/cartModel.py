"""Shopping cart data access operations."""

from config.db import get_db


class CartModel:
    """Operations for carts and cart_items tables."""

    @staticmethod
    def get_or_create_cart(customer_id: int) -> int:
        db = get_db()
        row = db.execute("SELECT id FROM carts WHERE customer_id = ?", (customer_id,)).fetchone()
        if row:
            return row["id"]
        cur = db.execute("INSERT INTO carts (customer_id) VALUES (?)", (customer_id,))
        db.commit()
        return cur.lastrowid

    @staticmethod
    def get_cart_details(customer_id: int) -> dict:
        db = get_db()
        cart_id = CartModel.get_or_create_cart(customer_id)
        rows = db.execute(
            """SELECT ci.id AS cart_item_id, ci.quantity, ci.added_at,
                      p.id AS product_id, p.name, p.price, p.quantity AS available_quantity,
                      p.unit, p.image_url, p.availability_status,
                      c.name AS category_name,
                      f.id AS farmer_id, f.farm_name
               FROM cart_items ci
               JOIN products p ON p.id = ci.product_id
               JOIN categories c ON c.id = p.category_id
               JOIN farmers f ON f.id = p.farmer_id
               WHERE ci.cart_id = ?
               ORDER BY ci.added_at DESC""",
            (cart_id,),
        ).fetchall()

        items = []
        subtotal = 0.0
        total_items = 0
        for r in rows:
            item = dict(r)
            line_total = round(item["price"] * item["quantity"], 2)
            item["subtotal"] = line_total
            subtotal += line_total
            total_items += 1
            items.append(item)

        subtotal = round(subtotal, 2)
        return {
            "cart_id": cart_id,
            "items": items,
            "item_count": total_items,
            "subtotal": subtotal,
            "delivery_fee": 0.0,
            "total": subtotal,
        }

    @staticmethod
    def add_item(customer_id: int, product_id: int, quantity: float) -> tuple[bool, str]:
        db = get_db()
        product = db.execute(
            """SELECT p.*, f.approval_status
               FROM products p
               JOIN farmers f ON f.id = p.farmer_id
               WHERE p.id = ?""",
            (product_id,),
        ).fetchone()
        if not product:
            return False, "Product not found."
        if product["availability_status"] != "available" or product["approval_status"] != "approved":
            return False, "This product is currently unavailable."

        cart_id = CartModel.get_or_create_cart(customer_id)
        existing = db.execute(
            "SELECT id, quantity FROM cart_items WHERE cart_id = ? AND product_id = ?",
            (cart_id, product_id),
        ).fetchone()

        new_qty = quantity + (existing["quantity"] if existing else 0)
        if new_qty > product["quantity"]:
            return False, f"Only {product['quantity']} {product['unit']} available in stock."

        if existing:
            db.execute("UPDATE cart_items SET quantity = ? WHERE id = ?", (new_qty, existing["id"]))
        else:
            db.execute(
                "INSERT INTO cart_items (cart_id, product_id, quantity) VALUES (?, ?, ?)",
                (cart_id, product_id, quantity),
            )
        db.execute("UPDATE carts SET updated_at = datetime('now') WHERE id = ?", (cart_id,))
        db.commit()
        return True, "Added to cart."

    @staticmethod
    def update_item_quantity(customer_id: int, cart_item_id: int, quantity: float) -> tuple[bool, str]:
        db = get_db()
        cart_id = CartModel.get_or_create_cart(customer_id)
        item = db.execute(
            """SELECT ci.id, ci.product_id, p.quantity AS available_quantity, p.unit, p.availability_status
               FROM cart_items ci
               JOIN products p ON p.id = ci.product_id
               WHERE ci.id = ? AND ci.cart_id = ?""",
            (cart_item_id, cart_id),
        ).fetchone()
        if not item:
            return False, "Cart item not found."
        if quantity <= 0:
            db.execute("DELETE FROM cart_items WHERE id = ?", (cart_item_id,))
            db.commit()
            return True, "Item removed from cart."
        if item["availability_status"] != "available" or quantity > item["available_quantity"]:
            return False, f"Requested quantity exceeds available stock ({item['available_quantity']} {item['unit']})."

        db.execute("UPDATE cart_items SET quantity = ? WHERE id = ?", (quantity, cart_item_id))
        db.execute("UPDATE carts SET updated_at = datetime('now') WHERE id = ?", (cart_id,))
        db.commit()
        return True, "Cart updated."

    @staticmethod
    def remove_item(customer_id: int, cart_item_id: int) -> bool:
        db = get_db()
        cart_id = CartModel.get_or_create_cart(customer_id)
        cur = db.execute("DELETE FROM cart_items WHERE id = ? AND cart_id = ?", (cart_item_id, cart_id))
        db.commit()
        return cur.rowcount > 0

    @staticmethod
    def clear_cart(customer_id: int) -> None:
        db = get_db()
        cart_id = CartModel.get_or_create_cart(customer_id)
        db.execute("DELETE FROM cart_items WHERE cart_id = ?", (cart_id,))
        db.commit()
