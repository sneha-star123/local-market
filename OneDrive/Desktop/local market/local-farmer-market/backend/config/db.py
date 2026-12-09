"""Dual MySQL + SQLite database configuration, schema initialization, and seed data."""

import json
import os
import re
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
from flask import current_app, g
from werkzeug.security import generate_password_hash

try:
    import pymysql
    import pymysql.cursors
except ImportError:
    pymysql = None

BASE_DIR = Path(__file__).resolve().parent.parent.parent
DEFAULT_DB_PATH = BASE_DIR / "database" / "market.db"
MYSQL_SCHEMA_PATH = BASE_DIR / "database" / "mysql_schema.sql"

_ACTIVE_ENGINE_CACHE: dict[str, str] = {}


def load_env_file(env_path: Path) -> None:
    """Load key=value pairs from a .env file without requiring external packages."""
    if not env_path.exists():
        return
    try:
        from dotenv import load_dotenv
        load_dotenv(env_path)
        return
    except ImportError:
        pass

    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        os.environ.setdefault(key, value)


def resolve_db_path(db_path: str | None = None) -> Path:
    """Resolve the SQLite fallback database file path."""
    if db_path:
        path = Path(db_path)
        if not path.is_absolute():
            path = (BASE_DIR / "backend" / path).resolve()
        return path

    env_path = os.environ.get("DATABASE_PATH")
    if env_path:
        path = Path(env_path)
        if not path.is_absolute():
            path = (BASE_DIR / "backend" / path).resolve()
        return path

    return DEFAULT_DB_PATH


def _translate_sql_for_mysql(sql: str) -> str:
    """Translate portable SQLite-flavored SQL constructs into MySQL syntax."""
    translated = re.sub(r"datetime\('now'\)", "NOW()", sql, flags=re.IGNORECASE)
    translated = re.sub(
        r"strftime\('%Y-%m'\s*,\s*([^)]+)\)",
        r"DATE_FORMAT(\1, '%Y-%m')",
        translated,
        flags=re.IGNORECASE,
    )
    translated = re.sub(r"\bINSERT\s+OR\s+IGNORE\b", "INSERT IGNORE", translated, flags=re.IGNORECASE)

    # Replace ? placeholders outside single-quoted literals with %s
    out = []
    in_quote = False
    i = 0
    while i < len(translated):
        ch = translated[i]
        if ch == "'" and (i == 0 or translated[i - 1] != "\\"):
            in_quote = not in_quote
            out.append(ch)
        elif ch == "?" and not in_quote:
            out.append("%s")
        else:
            out.append(ch)
        i += 1
    return "".join(out)


class MySQLConnectionWrapper:
    """Presents a sqlite3.Connection-like interface over a PyMySQL connection."""

    def __init__(self, raw_conn):
        self._conn = raw_conn
        self.engine = "mysql"

    def execute(self, sql: str, params=()):
        mysql_sql = _translate_sql_for_mysql(sql)
        cur = self._conn.cursor()
        cur.execute(mysql_sql, tuple(params) if params else ())
        return cur

    def executescript(self, script: str) -> None:
        cur = self._conn.cursor()
        for stmt in script.split(";"):
            cleaned = "\n".join(
                line for line in stmt.splitlines() if not line.strip().startswith("--")
            ).strip()
            if cleaned:
                cur.execute(cleaned)

    def commit(self) -> None:
        self._conn.commit()

    def rollback(self) -> None:
        self._conn.rollback()

    def close(self) -> None:
        self._conn.close()


def _mysql_config() -> dict:
    return {
        "host": os.environ.get("MYSQL_HOST", "127.0.0.1"),
        "port": int(os.environ.get("MYSQL_PORT", "3306")),
        "user": os.environ.get("MYSQL_USER", "root"),
        "password": os.environ.get("MYSQL_PASSWORD", ""),
        "database": os.environ.get("MYSQL_DATABASE", "local_farmer_market"),
    }


def _try_open_mysql(create_db: bool = True) -> MySQLConnectionWrapper | None:
    if pymysql is None:
        return None
    cfg = _mysql_config()
    try:
        if create_db:
            admin_conn = pymysql.connect(
                host=cfg["host"],
                port=cfg["port"],
                user=cfg["user"],
                password=cfg["password"],
                charset="utf8mb4",
                connect_timeout=2,
                cursorclass=pymysql.cursors.DictCursor,
                autocommit=True,
            )
            with admin_conn.cursor() as cur:
                cur.execute(
                    f"CREATE DATABASE IF NOT EXISTS `{cfg['database']}` "
                    "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
                )
            admin_conn.close()

        conn = pymysql.connect(
            host=cfg["host"],
            port=cfg["port"],
            user=cfg["user"],
            password=cfg["password"],
            database=cfg["database"],
            charset="utf8mb4",
            connect_timeout=2,
            cursorclass=pymysql.cursors.DictCursor,
            autocommit=False,
        )
        return MySQLConnectionWrapper(conn)
    except Exception:
        return None


def resolve_db_engine(explicit_engine: str | None = None) -> str:
    """Determine whether to use 'mysql' or 'sqlite'."""
    engine = (explicit_engine or os.environ.get("DB_ENGINE", "auto")).strip().lower()
    if engine == "sqlite":
        return "sqlite"
    if engine == "mysql":
        return "mysql"

    if "auto" in _ACTIVE_ENGINE_CACHE:
        return _ACTIVE_ENGINE_CACHE["auto"]

    mysql_conn = _try_open_mysql(create_db=False)
    if mysql_conn is not None:
        mysql_conn.close()
        _ACTIVE_ENGINE_CACHE["auto"] = "mysql"
        return "mysql"

    _ACTIVE_ENGINE_CACHE["auto"] = "sqlite"
    return "sqlite"


def get_active_db_engine() -> str:
    try:
        return current_app.config.get("DB_ENGINE_ACTIVE", resolve_db_engine())
    except RuntimeError:
        return resolve_db_engine()


def open_connection(db_path: str | None = None, engine: str | None = None):
    """Open a MySQL or SQLite connection with unified dictionary-row behavior."""
    chosen = resolve_db_engine(engine)
    if chosen == "mysql":
        wrapper = _try_open_mysql(create_db=True)
        if wrapper is not None:
            return wrapper
        if (engine or os.environ.get("DB_ENGINE", "auto")).strip().lower() == "mysql":
            raise RuntimeError("MySQL connection failed. Check MYSQL_* settings in .env.")

    path = resolve_db_path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), detect_types=sqlite3.PARSE_DECLTYPES)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def get_db():
    """Get or create a per-request database connection stored on Flask's g object."""
    if "db" not in g:
        db_path = current_app.config.get("DATABASE_PATH")
        engine = current_app.config.get("DB_ENGINE_ACTIVE")
        g.db = open_connection(db_path, engine=engine)
    return g.db


def close_db(_exception=None) -> None:
    """Close the per-request database connection at teardown."""
    db = g.pop("db", None)
    if db is not None:
        db.close()


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    full_name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE COLLATE NOCASE,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL CHECK(role IN ('admin', 'farmer', 'customer')),
    phone TEXT DEFAULT '',
    address TEXT DEFAULT '',
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS farmers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL UNIQUE,
    farm_name TEXT NOT NULL,
    farm_location TEXT NOT NULL,
    farm_size TEXT DEFAULT '',
    farming_type TEXT DEFAULT 'Organic & Traditional',
    bio TEXT DEFAULT '',
    approval_status TEXT NOT NULL DEFAULT 'pending' CHECK(approval_status IN ('pending', 'approved', 'rejected')),
    approved_by INTEGER,
    approved_at TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (approved_by) REFERENCES users(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS customers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL UNIQUE,
    city TEXT DEFAULT '',
    state TEXT DEFAULT '',
    postal_code TEXT DEFAULT '',
    preferred_categories TEXT DEFAULT '',
    browsing_history TEXT DEFAULT '[]',
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS categories (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    slug TEXT NOT NULL UNIQUE,
    description TEXT DEFAULT '',
    icon TEXT DEFAULT '🌱',
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS products (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    farmer_id INTEGER NOT NULL,
    category_id INTEGER NOT NULL,
    name TEXT NOT NULL,
    description TEXT NOT NULL,
    image_url TEXT NOT NULL,
    price REAL NOT NULL CHECK(price >= 0),
    quantity REAL NOT NULL DEFAULT 0 CHECK(quantity >= 0),
    unit TEXT NOT NULL DEFAULT 'kg',
    availability_status TEXT NOT NULL DEFAULT 'available' CHECK(availability_status IN ('available', 'out_of_stock', 'inactive')),
    is_featured INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (farmer_id) REFERENCES farmers(id) ON DELETE CASCADE,
    FOREIGN KEY (category_id) REFERENCES categories(id) ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS carts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    customer_id INTEGER NOT NULL UNIQUE,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (customer_id) REFERENCES customers(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS cart_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    cart_id INTEGER NOT NULL,
    product_id INTEGER NOT NULL,
    quantity REAL NOT NULL CHECK(quantity > 0),
    added_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(cart_id, product_id),
    FOREIGN KEY (cart_id) REFERENCES carts(id) ON DELETE CASCADE,
    FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_number TEXT NOT NULL UNIQUE,
    customer_id INTEGER NOT NULL,
    total_amount REAL NOT NULL CHECK(total_amount >= 0),
    status TEXT NOT NULL DEFAULT 'Pending' CHECK(status IN ('Pending', 'Confirmed', 'Processing', 'Shipped', 'Out for Delivery', 'Delivered', 'Cancelled')),
    shipping_address TEXT NOT NULL,
    contact_phone TEXT NOT NULL,
    payment_method TEXT NOT NULL DEFAULT 'Cash on Delivery',
    notes TEXT DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (customer_id) REFERENCES customers(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS order_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id INTEGER NOT NULL,
    product_id INTEGER NOT NULL,
    farmer_id INTEGER NOT NULL,
    product_name TEXT NOT NULL,
    quantity REAL NOT NULL CHECK(quantity > 0),
    unit_price REAL NOT NULL CHECK(unit_price >= 0),
    subtotal REAL NOT NULL CHECK(subtotal >= 0),
    item_status TEXT NOT NULL DEFAULT 'Pending' CHECK(item_status IN ('Pending', 'Confirmed', 'Processing', 'Shipped', 'Out for Delivery', 'Delivered', 'Cancelled')),
    FOREIGN KEY (order_id) REFERENCES orders(id) ON DELETE CASCADE,
    FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE RESTRICT,
    FOREIGN KEY (farmer_id) REFERENCES farmers(id) ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS deliveries (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id INTEGER NOT NULL UNIQUE,
    tracking_number TEXT NOT NULL UNIQUE,
    delivery_status TEXT NOT NULL DEFAULT 'Pending' CHECK(delivery_status IN ('Pending', 'Confirmed', 'Processing', 'Shipped', 'Out for Delivery', 'Delivered', 'Cancelled')),
    driver_name TEXT DEFAULT 'Local Farm Express',
    driver_phone TEXT DEFAULT '+1-555-0199',
    estimated_delivery TEXT DEFAULT '',
    delivery_notes TEXT DEFAULT '',
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (order_id) REFERENCES orders(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS password_reset_tokens (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    token_hash TEXT NOT NULL UNIQUE,
    expires_at TEXT NOT NULL,
    used_at TEXT,
    is_used INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS predictions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    prediction_type TEXT NOT NULL CHECK(prediction_type IN ('price', 'demand', 'recommendation')),
    product_name TEXT DEFAULT '',
    category TEXT DEFAULT '',
    input_payload TEXT NOT NULL,
    result_payload TEXT NOT NULL,
    model_used TEXT DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS contact_messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    email TEXT NOT NULL,
    subject TEXT NOT NULL,
    message TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'new' CHECK(status IN ('new', 'read', 'resolved')),
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS farmer_messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    farmer_id INTEGER NOT NULL,
    customer_id INTEGER,
    product_id INTEGER,
    sender_name TEXT NOT NULL,
    sender_email TEXT NOT NULL,
    sender_phone TEXT DEFAULT '',
    subject TEXT NOT NULL,
    message TEXT NOT NULL,
    farmer_reply TEXT DEFAULT '',
    status TEXT NOT NULL DEFAULT 'open' CHECK(status IN ('open', 'replied', 'closed')),
    replied_at TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (farmer_id) REFERENCES farmers(id) ON DELETE CASCADE,
    FOREIGN KEY (customer_id) REFERENCES customers(id) ON DELETE SET NULL,
    FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS site_settings (
    setting_key TEXT PRIMARY KEY,
    setting_value TEXT NOT NULL,
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);
"""


def _ensure_mysql_schema(conn: MySQLConnectionWrapper) -> None:
    """Create MySQL tables from database/mysql_schema.sql."""
    if MYSQL_SCHEMA_PATH.exists():
        raw_sql = MYSQL_SCHEMA_PATH.read_text(encoding="utf-8")
        statements = []
        for stmt in raw_sql.split(";"):
            cleaned = "\n".join(
                line for line in stmt.splitlines() if not line.strip().startswith("--")
            ).strip()
            if not cleaned:
                continue
            upper = cleaned.upper()
            if upper.startswith("CREATE DATABASE") or upper.startswith("USE "):
                continue
            if upper.startswith("CREATE TABLE"):
                statements.append(cleaned)
        for stmt in statements:
            conn.execute(stmt)
        conn.commit()


def init_db(db_path: str | None = None, seed: bool = True, engine: str | None = None) -> None:
    """Create tables and optionally seed initial admin, categories, farmers, customers, and products."""
    conn = open_connection(db_path, engine=engine)
    try:
        if getattr(conn, "engine", "sqlite") == "mysql":
            _ensure_mysql_schema(conn)
        else:
            conn.executescript(SCHEMA_SQL)
            conn.commit()
        if seed:
            seed_initial_data(conn)
    finally:
        conn.close()


def seed_initial_data(conn) -> None:
    """Seed initial records when database has no users, and ensure sample farmer_messages exist."""
    user_count = conn.execute("SELECT COUNT(*) AS c FROM users").fetchone()["c"]
    if user_count == 0:
        _seed_core_records(conn)

    # Ensure sample farmer-to-customer messages exist even on existing databases
    try:
        fm_count = conn.execute("SELECT COUNT(*) AS c FROM farmer_messages").fetchone()["c"]
        if fm_count == 0:
            farmer_row = conn.execute("SELECT id FROM farmers WHERE approval_status = 'approved' ORDER BY id ASC LIMIT 1").fetchone()
            cust_row = conn.execute(
                "SELECT c.id, u.full_name, u.email, u.phone FROM customers c JOIN users u ON u.id = c.user_id ORDER BY c.id ASC LIMIT 1"
            ).fetchone()
            prod_row = conn.execute("SELECT id, name FROM products ORDER BY id ASC LIMIT 1").fetchone()
            if farmer_row and cust_row:
                now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
                conn.execute(
                    """INSERT INTO farmer_messages
                       (farmer_id, customer_id, product_id, sender_name, sender_email, sender_phone, subject, message, farmer_reply, status, replied_at, created_at)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'replied', ?, ?)""",
                    (
                        farmer_row["id"],
                        cust_row["id"],
                        prod_row["id"] if prod_row else None,
                        cust_row["full_name"],
                        cust_row["email"],
                        cust_row["phone"] or "+1-555-0201",
                        f"Bulk order inquiry for {prod_row['name'] if prod_row else 'Fresh Produce'}",
                        "Hi! Are these harvested early morning on delivery days, and can I request 10 kg weekly for our neighborhood co-op?",
                        "Hello! Yes, we harvest at 5:30 AM before morning dispatch. We would be happy to reserve 10 kg weekly for your co-op!",
                        now_str,
                        now_str,
                    ),
                )
                conn.commit()
    except Exception:
        pass


def _seed_core_records(conn) -> None:
    admin_name = os.environ.get("ADMIN_NAME", "System Administrator")
    admin_email = os.environ.get("ADMIN_EMAIL", "admin@localfarmermarket.com")
    admin_password = os.environ.get("ADMIN_PASSWORD", "Admin@12345")

    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")

    # 1. Admin User
    cur = conn.execute(
        """INSERT INTO users (full_name, email, password_hash, role, phone, address, is_active, created_at, updated_at)
           VALUES (?, ?, ?, 'admin', ?, ?, 1, ?, ?)""",
        (
            admin_name,
            admin_email,
            generate_password_hash(admin_password),
            "+1-555-0100",
            "100 Market Plaza, Greenfield",
            now_str,
            now_str,
        ),
    )
    admin_id = cur.lastrowid

    # 2. Seed Farmers (2 approved, 1 pending approval)
    farmer_pw = generate_password_hash("Farmer@123")
    f1_user = conn.execute(
        """INSERT INTO users (full_name, email, password_hash, role, phone, address, is_active)
           VALUES (?, ?, ?, 'farmer', ?, ?, 1)""",
        ("Rajesh Patel", "rajesh@greenvalleyfarm.com", farmer_pw, "+1-555-0111", "45 Orchard Lane, Meadowville"),
    ).lastrowid
    f1_id = conn.execute(
        """INSERT INTO farmers (user_id, farm_name, farm_location, farm_size, farming_type, bio, approval_status, approved_by, approved_at)
           VALUES (?, ?, ?, ?, ?, ?, 'approved', ?, ?)""",
        (
            f1_user,
            "Green Valley Organic Farm",
            "Meadowville County",
            "18 Acres",
            "Certified Organic",
            "Family-run organic farm growing heirloom tomatoes, leafy greens, and seasonal root crops without synthetic pesticides.",
            admin_id,
            now_str,
        ),
    ).lastrowid

    f2_user = conn.execute(
        """INSERT INTO users (full_name, email, password_hash, role, phone, address, is_active)
           VALUES (?, ?, ?, 'farmer', ?, ?, 1)""",
        ("Maria Gonzalez", "maria@sunriseorchard.com", farmer_pw, "+1-555-0112", "82 Sunnyside Road, Oakridge"),
    ).lastrowid
    f2_id = conn.execute(
        """INSERT INTO farmers (user_id, farm_name, farm_location, farm_size, farming_type, bio, approval_status, approved_by, approved_at)
           VALUES (?, ?, ?, ?, ?, ?, 'approved', ?, ?)""",
        (
            f2_user,
            "Sunrise Harvest Orchard",
            "Oakridge Valley",
            "25 Acres",
            "Sustainable Orchard & Apiary",
            "Sun-ripened orchard fruits, raw wildflower honey, and traditional whole grains harvested fresh every week.",
            admin_id,
            now_str,
        ),
    ).lastrowid

    f3_user = conn.execute(
        """INSERT INTO users (full_name, email, password_hash, role, phone, address, is_active)
           VALUES (?, ?, ?, 'farmer', ?, ?, 1)""",
        ("David Miller", "david@riverbendgrains.com", farmer_pw, "+1-555-0113", "19 Riverbend Way, Brookfield"),
    ).lastrowid
    conn.execute(
        """INSERT INTO farmers (user_id, farm_name, farm_location, farm_size, farming_type, bio, approval_status)
           VALUES (?, ?, ?, ?, ?, ?, 'pending')""",
        (
            f3_user,
            "Riverbend Grains & Pulses",
            "Brookfield",
            "40 Acres",
            "Regenerative Agriculture",
            "Specializing in heritage wheat, chickpeas, and stone-ground lentils.",
        ),
    )

    # 3. Seed Customers
    customer_pw = generate_password_hash("Customer@123")
    c1_user = conn.execute(
        """INSERT INTO users (full_name, email, password_hash, role, phone, address, is_active)
           VALUES (?, ?, ?, 'customer', ?, ?, 1)""",
        ("Emily Carter", "emily@example.com", customer_pw, "+1-555-0201", "214 Maple Street, Greenfield"),
    ).lastrowid
    c1_id = conn.execute(
        """INSERT INTO customers (user_id, city, state, postal_code, preferred_categories, browsing_history)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (c1_user, "Greenfield", "CA", "95001", "Fresh Vegetables,Organic Products", json.dumps(["Heirloom Vine Tomatoes", "Fresh Baby Spinach"])),
    ).lastrowid
    conn.execute("INSERT INTO carts (customer_id) VALUES (?)", (c1_id,))

    c2_user = conn.execute(
        """INSERT INTO users (full_name, email, password_hash, role, phone, address, is_active)
           VALUES (?, ?, ?, 'customer', ?, ?, 1)""",
        ("Michael Brooks", "michael@example.com", customer_pw, "+1-555-0202", "78 Cedar Avenue, Oakridge"),
    ).lastrowid
    c2_id = conn.execute(
        """INSERT INTO customers (user_id, city, state, postal_code, preferred_categories, browsing_history)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (c2_user, "Oakridge", "CA", "95004", "Fresh Fruits,Grains", json.dumps(["Honeycrisp Orchard Apples"])),
    ).lastrowid
    conn.execute("INSERT INTO carts (customer_id) VALUES (?)", (c2_id,))

    # 4. Seed Categories
    categories_data = [
        ("Fresh Vegetables", "fresh-vegetables", "Farm-fresh seasonal vegetables picked at peak ripeness.", "🥬"),
        ("Fresh Fruits", "fresh-fruits", "Juicy orchard fruits harvested naturally without artificial wax.", "🍎"),
        ("Grains", "grains", "Whole grains, heritage rice, wheat, and millets directly from farms.", "🌾"),
        ("Pulses", "pulses", "Protein-rich lentils, chickpeas, and dried beans.", "🫘"),
        ("Organic Products", "organic-products", "Certified chemical-free organic produce and natural farm goods.", "🌿"),
        ("Other Agricultural Products", "other-agricultural-products", "Raw honey, cold-pressed oils, farm spices, and dairy essentials.", "🍯"),
    ]
    cat_ids = {}
    for name, slug, desc, icon in categories_data:
        cid = conn.execute(
            "INSERT INTO categories (name, slug, description, icon, is_active) VALUES (?, ?, ?, ?, 1)",
            (name, slug, desc, icon),
        ).lastrowid
        cat_ids[name] = cid

    # 5. Seed Products
    products_data = [
        (f1_id, cat_ids["Fresh Vegetables"], "Heirloom Vine Tomatoes", "Sun-ripened red heirloom tomatoes bursting with rich, sweet flavor. Harvested daily.", "/images/products/tomatoes.svg", 3.49, 120, "kg", "available", 1),
        (f1_id, cat_ids["Fresh Vegetables"], "Fresh Baby Spinach", "Tender, crisp organic baby spinach leaves washed in cold spring water.", "/images/products/spinach.svg", 2.99, 85, "bunch", "available", 1),
        (f1_id, cat_ids["Fresh Vegetables"], "Sweet Organic Carrots", "Crunchy rainbow and orange carrots freshly pulled from mineral-rich soil.", "/images/products/carrots.svg", 2.49, 150, "kg", "available", 1),
        (f2_id, cat_ids["Fresh Fruits"], "Honeycrisp Orchard Apples", "Crisp, sweet, and juicy mountain-grown apples ideal for snacking and baking.", "/images/products/apples.svg", 4.25, 200, "kg", "available", 1),
        (f2_id, cat_ids["Fresh Fruits"], "Golden Farm Mangoes", "Naturally tree-ripened aromatic mangoes with smooth, fiber-free pulp.", "/images/products/mangoes.svg", 5.50, 95, "kg", "available", 1),
        (f2_id, cat_ids["Grains"], "Heritage Basmati Rice", "Aged long-grain aromatic basmati rice cultivated using traditional irrigation.", "/images/products/rice.svg", 3.90, 300, "kg", "available", 1),
        (f1_id, cat_ids["Pulses"], "Organic Red Lentils", "Split red masoor lentils packed with plant protein and fast-cooking nutrition.", "/images/products/lentils.svg", 3.20, 180, "kg", "available", 1),
        (f2_id, cat_ids["Organic Products"], "Organic Turmeric & Herb Bundle", "Freshly cured organic turmeric roots paired with farm-grown culinary herbs.", "/images/products/spinach.svg", 4.75, 60, "pack", "available", 1),
        (f2_id, cat_ids["Other Agricultural Products"], "Raw Wildflower Farm Honey", "Unfiltered raw honey harvested from our orchard wildflowers. Rich in natural enzymes.", "/images/products/honey.svg", 8.99, 75, "jar", "available", 1),
    ]
    prod_ids = []
    for p in products_data:
        pid = conn.execute(
            """INSERT INTO products (farmer_id, category_id, name, description, image_url, price, quantity, unit, availability_status, is_featured)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            p,
        ).lastrowid
        prod_ids.append(pid)

    # 6. Seed Sample Orders & Deliveries across recent dates for analytics
    now = datetime.now(timezone.utc)
    sample_orders = [
        ("ORD-2026-1001", c1_id, 24.44, "Delivered", "214 Maple Street, Greenfield", "+1-555-0201", "Cash on Delivery", (now - timedelta(days=35)).strftime("%Y-%m-%d %H:%M:%S"), [(prod_ids[0], f1_id, "Heirloom Vine Tomatoes", 4, 3.49, "Delivered"), (prod_ids[3], f2_id, "Honeycrisp Orchard Apples", 2, 4.25, "Delivered"), (prod_ids[8], f2_id, "Raw Wildflower Farm Honey", 1, 8.99, "Delivered")]),
        ("ORD-2026-1002", c2_id, 19.65, "Out for Delivery", "78 Cedar Avenue, Oakridge", "+1-555-0202", "Online Payment", (now - timedelta(days=3)).strftime("%Y-%m-%d %H:%M:%S"), [(prod_ids[5], f2_id, "Heritage Basmati Rice", 3, 3.90, "Out for Delivery"), (prod_ids[6], f1_id, "Organic Red Lentils", 2, 3.20, "Out for Delivery")]),
        ("ORD-2026-1003", c1_id, 14.96, "Processing", "214 Maple Street, Greenfield", "+1-555-0201", "Cash on Delivery", (now - timedelta(days=1)).strftime("%Y-%m-%d %H:%M:%S"), [(prod_ids[1], f1_id, "Fresh Baby Spinach", 3, 2.99, "Processing"), (prod_ids[2], f1_id, "Sweet Organic Carrots", 2, 2.49, "Processing")]),
    ]
    for idx, (order_num, cid, total, status, addr, phone, pmethod, created, items) in enumerate(sample_orders, start=1):
        exact_total = round(sum(qty * price for _, _, _, qty, price, _ in items), 2)
        oid = conn.execute(
            """INSERT INTO orders (order_number, customer_id, total_amount, status, shipping_address, contact_phone, payment_method, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (order_num, cid, exact_total, status, addr, phone, pmethod, created, created),
        ).lastrowid
        for prod_id, farm_id, pname, qty, unit_price, item_st in items:
            conn.execute(
                """INSERT INTO order_items (order_id, product_id, farmer_id, product_name, quantity, unit_price, subtotal, item_status)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (oid, prod_id, farm_id, pname, qty, unit_price, round(qty * unit_price, 2), item_st),
            )
        est_date = (datetime.strptime(created, "%Y-%m-%d %H:%M:%S") + timedelta(days=2)).strftime("%Y-%m-%d")
        conn.execute(
            """INSERT INTO deliveries (order_id, tracking_number, delivery_status, driver_name, driver_phone, estimated_delivery, delivery_notes, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                oid,
                f"TRK-LFM-{1000 + idx}",
                status,
                "GreenFleet Courier",
                "+1-555-0199",
                est_date,
                f"Current stage: {status}",
                created,
            ),
        )

    # 7. Default Site Settings
    default_settings = {
        "site_name": "Local Farmer Market",
        "support_email": "support@localfarmermarket.com",
        "support_phone": "+1-555-0140",
        "delivery_fee": "0.00",
        "currency_symbol": "$",
        "auto_approve_farmers": "false",
        "maintenance_mode": "false",
    }
    for k, v in default_settings.items():
        conn.execute(
            "INSERT INTO site_settings (setting_key, setting_value) VALUES (?, ?)",
            (k, v),
        )

    # 8. Sample Contact Message
    conn.execute(
        """INSERT INTO contact_messages (name, email, subject, message, status)
           VALUES (?, ?, ?, ?, 'new')""",
        (
            "Sarah Jenkins",
            "sarah.j@example.com",
            "Weekly Community Produce Box",
            "Hello! Do your local farmers offer recurring weekly vegetable baskets for families?",
        ),
    )

    conn.commit()
