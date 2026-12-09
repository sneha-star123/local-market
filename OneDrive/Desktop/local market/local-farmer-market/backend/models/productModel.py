"""Product and Category data access operations."""

from config.db import get_db
from utils.validators import slugify


class ProductModel:
    """Operations for products and categories tables."""

    @staticmethod
    def list_categories(active_only: bool = False):
        db = get_db()
        query = """
            SELECT c.*, (SELECT COUNT(*) FROM products p WHERE p.category_id = c.id) AS product_count
            FROM categories c
        """
        if active_only:
            query += " WHERE c.is_active = 1"
        query += " ORDER BY c.id ASC"
        return [dict(r) for r in db.execute(query).fetchall()]

    @staticmethod
    def create_category(name: str, description: str = "", icon: str = "🌱") -> int:
        db = get_db()
        slug = slugify(name)
        cur = db.execute(
            "INSERT INTO categories (name, slug, description, icon, is_active) VALUES (?, ?, ?, ?, 1)",
            (name.strip(), slug, description.strip(), icon.strip() or "🌱"),
        )
        db.commit()
        return cur.lastrowid

    @staticmethod
    def update_category(category_id: int, name: str, description: str, icon: str, is_active: bool) -> None:
        db = get_db()
        slug = slugify(name)
        db.execute(
            """UPDATE categories
               SET name = ?, slug = ?, description = ?, icon = ?, is_active = ?
               WHERE id = ?""",
            (name.strip(), slug, description.strip(), icon.strip() or "🌱", 1 if is_active else 0, category_id),
        )
        db.commit()

    @staticmethod
    def delete_category(category_id: int) -> None:
        db = get_db()
        db.execute("DELETE FROM categories WHERE id = ?", (category_id,))
        db.commit()

    @staticmethod
    def list_products(
        search: str = "",
        category_id: int | None = None,
        category_name: str = "",
        min_price: float | None = None,
        max_price: float | None = None,
        farmer_id: int | None = None,
        only_available: bool = False,
        featured_only: bool = False,
        sort: str = "newest",
    ):
        db = get_db()
        query = """
            SELECT p.*,
                   c.name AS category_name, c.slug AS category_slug, c.icon AS category_icon,
                   f.farm_name, f.farm_location, f.farming_type, f.approval_status,
                   u.full_name AS farmer_name, u.phone AS farmer_phone
            FROM products p
            JOIN categories c ON c.id = p.category_id
            JOIN farmers f ON f.id = p.farmer_id
            JOIN users u ON u.id = f.user_id
            WHERE 1=1
        """
        params = []
        if only_available:
            query += " AND p.availability_status = 'available' AND p.quantity > 0 AND f.approval_status = 'approved' AND u.is_active = 1"
        if featured_only:
            query += " AND p.is_featured = 1"
        if search:
            like = f"%{search.strip()}%"
            query += " AND (p.name LIKE ? OR p.description LIKE ? OR f.farm_name LIKE ? OR c.name LIKE ?)"
            params.extend([like, like, like, like])
        if category_id:
            query += " AND p.category_id = ?"
            params.append(category_id)
        if category_name:
            query += " AND LOWER(c.name) = LOWER(?)"
            params.append(category_name.strip())
        if min_price is not None:
            query += " AND p.price >= ?"
            params.append(min_price)
        if max_price is not None:
            query += " AND p.price <= ?"
            params.append(max_price)
        if farmer_id is not None:
            query += " AND p.farmer_id = ?"
            params.append(farmer_id)

        sort_map = {
            "newest": "p.created_at DESC, p.id DESC",
            "price_asc": "p.price ASC",
            "price_desc": "p.price DESC",
            "name_asc": "p.name ASC",
        }
        query += f" ORDER BY {sort_map.get(sort, 'p.created_at DESC, p.id DESC')}"
        return [dict(r) for r in db.execute(query, params).fetchall()]

    @staticmethod
    def find_by_id(product_id: int):
        db = get_db()
        row = db.execute(
            """SELECT p.*,
                      c.name AS category_name, c.slug AS category_slug, c.icon AS category_icon,
                      f.farm_name, f.farm_location, f.farming_type, f.bio AS farm_bio, f.approval_status,
                      u.full_name AS farmer_name, u.email AS farmer_email, u.phone AS farmer_phone
               FROM products p
               JOIN categories c ON c.id = p.category_id
               JOIN farmers f ON f.id = p.farmer_id
               JOIN users u ON u.id = f.user_id
               WHERE p.id = ?""",
            (product_id,),
        ).fetchone()
        return dict(row) if row else None

    @staticmethod
    def create_product(
        farmer_id: int,
        category_id: int,
        name: str,
        description: str,
        image_url: str,
        price: float,
        quantity: float,
        unit: str = "kg",
        availability_status: str = "available",
        is_featured: int = 0,
    ) -> int:
        db = get_db()
        if quantity <= 0 and availability_status == "available":
            availability_status = "out_of_stock"
        cur = db.execute(
            """INSERT INTO products
               (farmer_id, category_id, name, description, image_url, price, quantity, unit, availability_status, is_featured)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                farmer_id,
                category_id,
                name.strip(),
                description.strip(),
                image_url.strip(),
                price,
                quantity,
                unit.strip(),
                availability_status,
                is_featured,
            ),
        )
        db.commit()
        return cur.lastrowid

    @staticmethod
    def update_product(
        product_id: int,
        category_id: int,
        name: str,
        description: str,
        image_url: str,
        price: float,
        quantity: float,
        unit: str,
        availability_status: str,
        is_featured: int = 0,
    ) -> None:
        db = get_db()
        if quantity <= 0 and availability_status == "available":
            availability_status = "out_of_stock"
        db.execute(
            """UPDATE products
               SET category_id = ?, name = ?, description = ?, image_url = ?, price = ?,
                   quantity = ?, unit = ?, availability_status = ?, is_featured = ?, updated_at = datetime('now')
               WHERE id = ?""",
            (
                category_id,
                name.strip(),
                description.strip(),
                image_url.strip(),
                price,
                quantity,
                unit.strip(),
                availability_status,
                is_featured,
                product_id,
            ),
        )
        db.commit()

    @staticmethod
    def delete_product(product_id: int) -> None:
        db = get_db()
        db.execute("DELETE FROM products WHERE id = ?", (product_id,))
        db.commit()
