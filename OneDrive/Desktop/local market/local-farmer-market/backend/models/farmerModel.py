"""Farmer data access operations."""

from config.db import get_db


class FarmerModel:
    """Operations for the farmers table."""

    @staticmethod
    def create_farmer(user_id: int, farm_name: str, farm_location: str, farm_size: str = "", farming_type: str = "Traditional", bio: str = "", approval_status: str = "pending") -> int:
        db = get_db()
        cur = db.execute(
            """INSERT INTO farmers (user_id, farm_name, farm_location, farm_size, farming_type, bio, approval_status)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (user_id, farm_name.strip(), farm_location.strip(), farm_size.strip(), farming_type.strip(), bio.strip(), approval_status),
        )
        db.commit()
        return cur.lastrowid

    @staticmethod
    def find_by_user_id(user_id: int):
        db = get_db()
        row = db.execute(
            """SELECT f.*, u.full_name, u.email, u.phone, u.address, u.is_active, u.created_at AS user_created_at
               FROM farmers f
               JOIN users u ON u.id = f.user_id
               WHERE f.user_id = ?""",
            (user_id,),
        ).fetchone()
        return dict(row) if row else None

    @staticmethod
    def find_by_id(farmer_id: int):
        db = get_db()
        row = db.execute(
            """SELECT f.*, u.full_name, u.email, u.phone, u.address, u.is_active, u.created_at AS user_created_at
               FROM farmers f
               JOIN users u ON u.id = f.user_id
               WHERE f.id = ?""",
            (farmer_id,),
        ).fetchone()
        return dict(row) if row else None

    @staticmethod
    def list_all(search: str = "", approval_status: str = ""):
        db = get_db()
        query = """
            SELECT f.*, u.full_name, u.email, u.phone, u.address, u.is_active, u.created_at AS user_created_at,
                   (SELECT COUNT(*) FROM products p WHERE p.farmer_id = f.id) AS product_count
            FROM farmers f
            JOIN users u ON u.id = f.user_id
            WHERE 1=1
        """
        params = []
        if search:
            like = f"%{search.strip()}%"
            query += " AND (u.full_name LIKE ? OR u.email LIKE ? OR f.farm_name LIKE ? OR f.farm_location LIKE ?)"
            params.extend([like, like, like, like])
        if approval_status:
            query += " AND f.approval_status = ?"
            params.append(approval_status)
        query += " ORDER BY f.created_at DESC"
        rows = db.execute(query, params).fetchall()
        return [dict(r) for r in rows]

    @staticmethod
    def list_public():
        db = get_db()
        rows = db.execute(
            """SELECT f.id, f.farm_name, f.farm_location, f.farm_size, f.farming_type, f.bio,
                      u.full_name, u.phone,
                      (SELECT COUNT(*) FROM products p WHERE p.farmer_id = f.id AND p.availability_status = 'available') AS product_count
               FROM farmers f
               JOIN users u ON u.id = f.user_id
               WHERE f.approval_status = 'approved' AND u.is_active = 1
               ORDER BY f.farm_name ASC"""
        ).fetchall()
        return [dict(r) for r in rows]

    @staticmethod
    def update_approval(farmer_id: int, status: str, admin_user_id: int) -> None:
        db = get_db()
        db.execute(
            """UPDATE farmers
               SET approval_status = ?, approved_by = ?, approved_at = datetime('now')
               WHERE id = ?""",
            (status, admin_user_id, farmer_id),
        )
        db.commit()

    @staticmethod
    def update_profile(farmer_id: int, farm_name: str, farm_location: str, farm_size: str, farming_type: str, bio: str) -> None:
        db = get_db()
        db.execute(
            """UPDATE farmers
               SET farm_name = ?, farm_location = ?, farm_size = ?, farming_type = ?, bio = ?
               WHERE id = ?""",
            (farm_name.strip(), farm_location.strip(), farm_size.strip(), farming_type.strip(), bio.strip(), farmer_id),
        )
        db.commit()
