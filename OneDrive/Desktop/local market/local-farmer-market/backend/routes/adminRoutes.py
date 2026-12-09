"""Admin dashboard, management, approvals, reports, profile, and settings routes."""

from flask import Blueprint, g, jsonify, request
from config.db import get_db
from middleware.authMiddleware import role_required
from models.customerModel import CustomerModel
from models.farmerModel import FarmerModel
from models.orderModel import OrderModel
from models.productModel import ProductModel
from models.userModel import UserModel
from utils.validators import is_valid_phone, validate_password_strength

admin_bp = Blueprint("admin", __name__, url_prefix="/api/admin")


@admin_bp.route("/dashboard", methods=["GET"])
@role_required("admin")
def admin_dashboard():
    """Return complete Admin KPIs, charts, recent orders, and recent registrations."""
    db = get_db()

    total_farmers = db.execute("SELECT COUNT(*) AS c FROM farmers").fetchone()["c"]
    total_customers = db.execute("SELECT COUNT(*) AS c FROM customers").fetchone()["c"]
    total_products = db.execute("SELECT COUNT(*) AS c FROM products").fetchone()["c"]
    total_orders = db.execute("SELECT COUNT(*) AS c FROM orders").fetchone()["c"]
    total_sales = db.execute(
        "SELECT COALESCE(SUM(total_amount), 0) AS s FROM orders WHERE status != 'Cancelled'"
    ).fetchone()["s"]
    pending_approvals = db.execute(
        "SELECT COUNT(*) AS c FROM farmers WHERE approval_status = 'pending'"
    ).fetchone()["c"]

    recent_orders = OrderModel.list_all_orders()[:6]
    recent_registrations = [
        dict(r)
        for r in db.execute(
            """SELECT id, full_name, email, role, is_active, created_at
               FROM users
               WHERE role IN ('farmer', 'customer')
               ORDER BY created_at DESC, id DESC
               LIMIT 6"""
        ).fetchall()
    ]

    monthly_sales = [
        dict(r)
        for r in db.execute(
            """SELECT strftime('%Y-%m', created_at) AS month,
                      ROUND(SUM(total_amount), 2) AS sales,
                      COUNT(*) AS orders
               FROM orders
               WHERE status != 'Cancelled'
               GROUP BY strftime('%Y-%m', created_at)
               ORDER BY month ASC"""
        ).fetchall()
    ]

    category_chart = [
        dict(r)
        for r in db.execute(
            """SELECT c.name AS category,
                      COUNT(p.id) AS product_count,
                      COALESCE(ROUND(SUM(oi.subtotal), 2), 0) AS revenue
               FROM categories c
               LEFT JOIN products p ON p.category_id = c.id
               LEFT JOIN order_items oi ON oi.product_id = p.id
               GROUP BY c.id, c.name
               ORDER BY product_count DESC"""
        ).fetchall()
    ]

    return jsonify({
        "success": True,
        "stats": {
            "total_farmers": total_farmers,
            "total_customers": total_customers,
            "total_products": total_products,
            "total_orders": total_orders,
            "total_sales": round(float(total_sales), 2),
            "pending_approvals": pending_approvals,
        },
        "recent_orders": recent_orders,
        "recent_registrations": recent_registrations,
        "monthly_sales": monthly_sales,
        "category_chart": category_chart,
    })


@admin_bp.route("/farmers", methods=["GET"])
@role_required("admin")
def list_farmers():
    search = (request.args.get("search") or "").strip()
    approval_status = (request.args.get("approval_status") or "").strip()
    farmers = FarmerModel.list_all(search=search, approval_status=approval_status)
    return jsonify({"success": True, "farmers": farmers})


@admin_bp.route("/farmers/<int:farmer_id>/approval", methods=["PUT"])
@role_required("admin")
def update_farmer_approval(farmer_id: int):
    data = request.get_json(silent=True) or {}
    status = (data.get("status") or "").strip().lower()
    if status not in ("approved", "rejected", "pending"):
        return jsonify({"success": False, "error": "Status must be approved, rejected, or pending."}), 400

    farmer = FarmerModel.find_by_id(farmer_id)
    if not farmer:
        return jsonify({"success": False, "error": "Farmer not found."}), 404

    FarmerModel.update_approval(farmer_id, status, g.current_user["id"])
    return jsonify({
        "success": True,
        "message": f"Farmer '{farmer['farm_name']}' marked as {status}.",
        "farmer": FarmerModel.find_by_id(farmer_id),
    })


@admin_bp.route("/customers", methods=["GET"])
@role_required("admin")
def list_customers():
    search = (request.args.get("search") or "").strip()
    customers = CustomerModel.list_all(search=search)
    return jsonify({"success": True, "customers": customers})


@admin_bp.route("/users/<int:user_id>/status", methods=["PUT"])
@role_required("admin")
def toggle_user_status(user_id: int):
    data = request.get_json(silent=True) or {}
    if user_id == g.current_user["id"]:
        return jsonify({"success": False, "error": "You cannot deactivate your own admin account."}), 400

    target = UserModel.find_by_id(user_id)
    if not target:
        return jsonify({"success": False, "error": "User not found."}), 404

    is_active = bool(data.get("is_active", not bool(target["is_active"])))
    UserModel.set_active_status(user_id, is_active)
    state_label = "activated" if is_active else "deactivated"
    return jsonify({
        "success": True,
        "message": f"Account for {target['full_name']} has been {state_label}.",
        "is_active": is_active,
    })


@admin_bp.route("/categories", methods=["GET", "POST"])
@role_required("admin")
def manage_categories():
    if request.method == "GET":
        return jsonify({"success": True, "categories": ProductModel.list_categories(active_only=False)})

    data = request.get_json(silent=True) or {}
    name = (data.get("name") or "").strip()
    description = (data.get("description") or "").strip()
    icon = (data.get("icon") or "🌱").strip()
    if len(name) < 2:
        return jsonify({"success": False, "error": "Category name is required."}), 400

    try:
        cat_id = ProductModel.create_category(name, description, icon)
    except Exception:
        return jsonify({"success": False, "error": "A category with this name already exists."}), 409

    return jsonify({"success": True, "message": "Category created.", "id": cat_id}), 201


@admin_bp.route("/categories/<int:category_id>", methods=["PUT", "DELETE"])
@role_required("admin")
def modify_category(category_id: int):
    if request.method == "DELETE":
        try:
            ProductModel.delete_category(category_id)
            return jsonify({"success": True, "message": "Category deleted."})
        except Exception:
            return jsonify({"success": False, "error": "Cannot delete category that still has products assigned."}), 400

    data = request.get_json(silent=True) or {}
    name = (data.get("name") or "").strip()
    description = (data.get("description") or "").strip()
    icon = (data.get("icon") or "🌱").strip()
    is_active = bool(data.get("is_active", True))
    if len(name) < 2:
        return jsonify({"success": False, "error": "Category name is required."}), 400

    ProductModel.update_category(category_id, name, description, icon, is_active)
    return jsonify({"success": True, "message": "Category updated."})


@admin_bp.route("/orders", methods=["GET"])
@role_required("admin")
def list_all_orders():
    search = (request.args.get("search") or "").strip()
    status = (request.args.get("status") or "").strip()
    orders = OrderModel.list_all_orders(search=search, status_filter=status)
    return jsonify({"success": True, "orders": orders})


@admin_bp.route("/reports", methods=["GET"])
@role_required("admin")
def admin_reports():
    """Return sales, top products, top farmers, order statuses, and contact messages."""
    db = get_db()

    top_products = [
        dict(r)
        for r in db.execute(
            """SELECT oi.product_name, SUM(oi.quantity) AS units_sold,
                      ROUND(SUM(oi.subtotal), 2) AS total_revenue
               FROM order_items oi
               JOIN orders o ON o.id = oi.order_id
               WHERE o.status != 'Cancelled'
               GROUP BY oi.product_id, oi.product_name
               ORDER BY total_revenue DESC
               LIMIT 10"""
        ).fetchall()
    ]

    top_farmers = [
        dict(r)
        for r in db.execute(
            """SELECT f.farm_name, u.full_name,
                      COUNT(DISTINCT oi.order_id) AS orders_fulfilled,
                      ROUND(COALESCE(SUM(oi.subtotal), 0), 2) AS total_sales
               FROM farmers f
               JOIN users u ON u.id = f.user_id
               LEFT JOIN order_items oi ON oi.farmer_id = f.id
               LEFT JOIN orders o ON o.id = oi.order_id AND o.status != 'Cancelled'
               GROUP BY f.id, f.farm_name, u.full_name
               ORDER BY total_sales DESC
               LIMIT 10"""
        ).fetchall()
    ]

    status_breakdown = [
        dict(r)
        for r in db.execute(
            "SELECT status, COUNT(*) AS count, ROUND(SUM(total_amount), 2) AS amount FROM orders GROUP BY status"
        ).fetchall()
    ]

    messages = [
        dict(r)
        for r in db.execute(
            "SELECT * FROM contact_messages ORDER BY created_at DESC LIMIT 20"
        ).fetchall()
    ]

    return jsonify({
        "success": True,
        "top_products": top_products,
        "top_farmers": top_farmers,
        "status_breakdown": status_breakdown,
        "contact_messages": messages,
    })


@admin_bp.route("/contact-messages/<int:msg_id>", methods=["PUT"])
@role_required("admin")
def update_contact_status(msg_id: int):
    data = request.get_json(silent=True) or {}
    status = (data.get("status") or "resolved").strip()
    if status not in ("new", "read", "resolved"):
        return jsonify({"success": False, "error": "Invalid message status."}), 400
    db = get_db()
    db.execute("UPDATE contact_messages SET status = ? WHERE id = ?", (status, msg_id))
    db.commit()
    return jsonify({"success": True, "message": "Message status updated."})


@admin_bp.route("/profile", methods=["GET", "PUT"])
@role_required("admin")
def admin_profile():
    user = g.current_user
    if request.method == "GET":
        return jsonify({"success": True, "profile": UserModel.find_by_id(user["id"])})

    data = request.get_json(silent=True) or {}
    full_name = (data.get("full_name") or user["full_name"]).strip()
    phone = (data.get("phone") or user["phone"]).strip()
    address = (data.get("address") or user["address"]).strip()

    if len(full_name) < 2:
        return jsonify({"success": False, "error": "Full name is required."}), 400
    if phone and not is_valid_phone(phone):
        return jsonify({"success": False, "error": "Invalid phone number."}), 400

    UserModel.update_profile(user["id"], full_name, phone, address)

    new_password = data.get("new_password") or ""
    if new_password:
        ok_pw, pw_err = validate_password_strength(new_password)
        if not ok_pw:
            return jsonify({"success": False, "error": pw_err}), 400
        UserModel.update_password(user["id"], new_password)

    return jsonify({"success": True, "message": "Admin profile updated.", "profile": UserModel.find_by_id(user["id"])})


@admin_bp.route("/settings", methods=["GET", "PUT"])
@role_required("admin")
def admin_settings():
    db = get_db()
    if request.method == "GET":
        rows = db.execute("SELECT setting_key, setting_value FROM site_settings").fetchall()
        return jsonify({"success": True, "settings": {r["setting_key"]: r["setting_value"] for r in rows}})

    data = request.get_json(silent=True) or {}
    allowed_keys = {
        "site_name",
        "support_email",
        "support_phone",
        "delivery_fee",
        "currency_symbol",
        "auto_approve_farmers",
        "maintenance_mode",
    }
    for key, val in data.items():
        if key in allowed_keys:
            str_val = str(val).strip()
            existing_row = db.execute(
                "SELECT setting_key FROM site_settings WHERE setting_key = ?", (key,)
            ).fetchone()
            if existing_row:
                db.execute(
                    "UPDATE site_settings SET setting_value = ?, updated_at = datetime('now') WHERE setting_key = ?",
                    (str_val, key),
                )
            else:
                db.execute(
                    "INSERT INTO site_settings (setting_key, setting_value, updated_at) VALUES (?, ?, datetime('now'))",
                    (key, str_val),
                )
    db.commit()
    rows = db.execute("SELECT setting_key, setting_value FROM site_settings").fetchall()
    return jsonify({
        "success": True,
        "message": "System settings saved successfully.",
        "settings": {r["setting_key"]: r["setting_value"] for r in rows},
    })
