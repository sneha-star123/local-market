"""Customer dashboard and profile routes."""

from flask import Blueprint, g, jsonify, request
from config.db import get_db
from middleware.authMiddleware import role_required
from models.cartModel import CartModel
from models.customerModel import CustomerModel
from models.orderModel import OrderModel
from models.userModel import UserModel
from utils.validators import is_valid_phone

customer_bp = Blueprint("customer", __name__, url_prefix="/api/customer")


@customer_bp.route("/dashboard", methods=["GET"])
@role_required("customer")
def customer_dashboard():
    """Return customer summary metrics, recent orders, and cart snapshot."""
    customer_id = g.current_user["customer_id"]
    db = get_db()
    stats = db.execute(
        """SELECT COUNT(*) AS total_orders,
                  COALESCE(SUM(CASE WHEN status != 'Cancelled' THEN total_amount ELSE 0 END), 0) AS total_spent,
                  COALESCE(SUM(CASE WHEN status NOT IN ('Delivered', 'Cancelled') THEN 1 ELSE 0 END), 0) AS active_orders
           FROM orders
           WHERE customer_id = ?""",
        (customer_id,),
    ).fetchone()

    recent_orders = OrderModel.list_customer_orders(customer_id)[:5]
    cart = CartModel.get_cart_details(customer_id)

    return jsonify({
        "success": True,
        "customer": CustomerModel.find_by_id(customer_id),
        "stats": {
            "total_orders": stats["total_orders"],
            "active_orders": stats["active_orders"],
            "total_spent": round(float(stats["total_spent"]), 2),
            "cart_items": cart["item_count"],
        },
        "recent_orders": recent_orders,
    })


@customer_bp.route("/profile", methods=["GET", "PUT"])
@role_required("customer")
def customer_profile():
    """Get or update the logged-in customer's profile."""
    user = g.current_user
    if request.method == "GET":
        return jsonify({"success": True, "profile": CustomerModel.find_by_id(user["customer_id"])})

    data = request.get_json(silent=True) or {}
    full_name = (data.get("full_name") or user["full_name"]).strip()
    phone = (data.get("phone") or user["phone"]).strip()
    address = (data.get("address") or user["address"]).strip()
    city = (data.get("city") or user.get("city", "")).strip()
    state = (data.get("state") or user.get("state", "")).strip()
    postal_code = (data.get("postal_code") or user.get("postal_code", "")).strip()
    preferred_categories = (data.get("preferred_categories") or user.get("preferred_categories", "")).strip()

    if len(full_name) < 2:
        return jsonify({"success": False, "error": "Full name is required."}), 400
    if phone and not is_valid_phone(phone):
        return jsonify({"success": False, "error": "Please provide a valid phone number."}), 400

    UserModel.update_profile(user["id"], full_name, phone, address)
    CustomerModel.update_profile(user["customer_id"], city, state, postal_code, preferred_categories)

    return jsonify({
        "success": True,
        "message": "Customer profile updated successfully.",
        "profile": CustomerModel.find_by_id(user["customer_id"]),
    })
