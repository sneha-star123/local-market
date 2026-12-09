"""Farmer portal and public farmer listing routes."""

from flask import Blueprint, g, jsonify, request
from config.db import get_db
from middleware.authMiddleware import role_required
from models.farmerModel import FarmerModel
from models.orderModel import OrderModel
from models.productModel import ProductModel
from models.userModel import UserModel
from utils.validators import is_valid_phone

farmer_bp = Blueprint("farmer", __name__, url_prefix="/api/farmer")


@farmer_bp.route("/public", methods=["GET"])
def public_farmers():
    """Return approved, active farmers for the Home Page and Marketplace."""
    farmers = FarmerModel.list_public()
    return jsonify({"success": True, "farmers": farmers})


@farmer_bp.route("/dashboard", methods=["GET"])
@role_required("farmer")
def farmer_dashboard():
    """Return farmer dashboard metrics, recent orders, and top products."""
    user = g.current_user
    farmer_id = user["farmer_id"]
    db = get_db()

    total_products = db.execute(
        "SELECT COUNT(*) AS c FROM products WHERE farmer_id = ?", (farmer_id,)
    ).fetchone()["c"]
    active_products = db.execute(
        "SELECT COUNT(*) AS c FROM products WHERE farmer_id = ? AND availability_status = 'available'", (farmer_id,)
    ).fetchone()["c"]
    order_stats = db.execute(
        """SELECT COUNT(DISTINCT oi.order_id) AS total_orders,
                  COALESCE(SUM(CASE WHEN o.status != 'Cancelled' THEN oi.subtotal ELSE 0 END), 0) AS total_revenue,
                  COALESCE(SUM(CASE WHEN o.status = 'Pending' THEN 1 ELSE 0 END), 0) AS pending_items
           FROM order_items oi
           JOIN orders o ON o.id = oi.order_id
           WHERE oi.farmer_id = ?""",
        (farmer_id,),
    ).fetchone()

    recent_orders = OrderModel.list_farmer_orders(farmer_id)[:6]
    my_products = ProductModel.list_products(farmer_id=farmer_id)[:6]

    return jsonify({
        "success": True,
        "farmer": FarmerModel.find_by_id(farmer_id),
        "stats": {
            "total_products": total_products,
            "active_products": active_products,
            "total_orders": order_stats["total_orders"],
            "total_revenue": round(float(order_stats["total_revenue"]), 2),
            "pending_items": order_stats["pending_items"],
        },
        "recent_orders": recent_orders,
        "products": my_products,
    })


@farmer_bp.route("/products", methods=["GET"])
@role_required("farmer")
def my_products():
    """Return all products belonging to the logged-in farmer."""
    search = (request.args.get("search") or "").strip()
    products = ProductModel.list_products(search=search, farmer_id=g.current_user["farmer_id"])
    return jsonify({"success": True, "products": products})


@farmer_bp.route("/orders", methods=["GET"])
@role_required("farmer")
def farmer_orders():
    """Return all customer orders that include this farmer's products."""
    status_filter = (request.args.get("status") or "").strip()
    orders = OrderModel.list_farmer_orders(g.current_user["farmer_id"], status_filter=status_filter)
    return jsonify({"success": True, "orders": orders})


@farmer_bp.route("/sales", methods=["GET"])
@role_required("farmer")
def farmer_sales():
    """Return detailed sales analytics for the logged-in farmer."""
    farmer_id = g.current_user["farmer_id"]
    db = get_db()

    summary = db.execute(
        """SELECT COALESCE(SUM(CASE WHEN o.status != 'Cancelled' THEN oi.subtotal ELSE 0 END), 0) AS total_revenue,
                  COALESCE(SUM(CASE WHEN o.status != 'Cancelled' THEN oi.quantity ELSE 0 END), 0) AS total_units_sold,
                  COUNT(DISTINCT oi.order_id) AS total_orders
           FROM order_items oi
           JOIN orders o ON o.id = oi.order_id
           WHERE oi.farmer_id = ?""",
        (farmer_id,),
    ).fetchone()

    by_product = db.execute(
        """SELECT oi.product_name,
                  SUM(oi.quantity) AS units_sold,
                  ROUND(SUM(oi.subtotal), 2) AS revenue,
                  COUNT(DISTINCT oi.order_id) AS order_count
           FROM order_items oi
           JOIN orders o ON o.id = oi.order_id
           WHERE oi.farmer_id = ? AND o.status != 'Cancelled'
           GROUP BY oi.product_id, oi.product_name
           ORDER BY revenue DESC""",
        (farmer_id,),
    ).fetchall()

    monthly = db.execute(
        """SELECT strftime('%Y-%m', o.created_at) AS month,
                  ROUND(SUM(oi.subtotal), 2) AS revenue,
                  COUNT(DISTINCT o.id) AS orders
           FROM order_items oi
           JOIN orders o ON o.id = oi.order_id
           WHERE oi.farmer_id = ? AND o.status != 'Cancelled'
           GROUP BY strftime('%Y-%m', o.created_at)
           ORDER BY month ASC""",
        (farmer_id,),
    ).fetchall()

    return jsonify({
        "success": True,
        "summary": {
            "total_revenue": round(float(summary["total_revenue"]), 2),
            "total_units_sold": round(float(summary["total_units_sold"]), 2),
            "total_orders": summary["total_orders"],
        },
        "by_product": [dict(r) for r in by_product],
        "monthly_sales": [dict(r) for r in monthly],
    })


@farmer_bp.route("/profile", methods=["GET", "PUT"])
@role_required("farmer")
def farmer_profile():
    """Get or update the logged-in farmer's personal and farm profile."""
    user = g.current_user
    if request.method == "GET":
        return jsonify({"success": True, "profile": FarmerModel.find_by_id(user["farmer_id"])})

    data = request.get_json(silent=True) or {}
    full_name = (data.get("full_name") or user["full_name"]).strip()
    phone = (data.get("phone") or user["phone"]).strip()
    address = (data.get("address") or user["address"]).strip()
    farm_name = (data.get("farm_name") or user["farm_name"]).strip()
    farm_location = (data.get("farm_location") or user["farm_location"]).strip()
    farm_size = (data.get("farm_size") or user.get("farm_size", "")).strip()
    farming_type = (data.get("farming_type") or user.get("farming_type", "")).strip()
    bio = (data.get("bio") or user.get("bio", "")).strip()

    if len(full_name) < 2 or not farm_name or not farm_location:
        return jsonify({"success": False, "error": "Name, farm name, and farm location are required."}), 400
    if phone and not is_valid_phone(phone):
        return jsonify({"success": False, "error": "Please provide a valid phone number."}), 400

    UserModel.update_profile(user["id"], full_name, phone, address)
    FarmerModel.update_profile(user["farmer_id"], farm_name, farm_location, farm_size, farming_type, bio)

    return jsonify({
        "success": True,
        "message": "Farmer profile updated successfully.",
        "profile": FarmerModel.find_by_id(user["farmer_id"]),
    })
