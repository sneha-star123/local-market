"""Order management routes across Customer, Farmer, and Admin roles."""

from flask import Blueprint, g, jsonify, request
from middleware.authMiddleware import login_required, role_required
from models.orderModel import OrderModel
from utils.validators import is_valid_phone, VALID_ORDER_STATUSES

order_bp = Blueprint("orders", __name__, url_prefix="/api/orders")


@order_bp.route("", methods=["POST"])
@role_required("customer")
def place_order():
    """Place a new order from the logged-in customer's cart."""
    data = request.get_json(silent=True) or {}
    shipping_address = (data.get("shipping_address") or g.current_user.get("address") or "").strip()
    contact_phone = (data.get("contact_phone") or g.current_user.get("phone") or "").strip()
    payment_method = (data.get("payment_method") or "Cash on Delivery").strip()
    notes = (data.get("notes") or "").strip()

    if len(shipping_address) < 5:
        return jsonify({"success": False, "error": "Please provide a complete shipping address."}), 400
    if not is_valid_phone(contact_phone):
        return jsonify({"success": False, "error": "Please provide a valid contact phone number."}), 400

    order, err = OrderModel.place_order_from_cart(
        customer_id=g.current_user["customer_id"],
        shipping_address=shipping_address,
        contact_phone=contact_phone,
        payment_method=payment_method,
        notes=notes,
    )
    if err:
        return jsonify({"success": False, "error": err}), 400

    return jsonify({
        "success": True,
        "message": f"Order {order['order_number']} placed successfully!",
        "order": order,
    }), 201


@order_bp.route("/my", methods=["GET"])
@role_required("customer")
def my_orders():
    """Return all orders for the logged-in customer."""
    orders = OrderModel.list_customer_orders(g.current_user["customer_id"])
    return jsonify({"success": True, "orders": orders})


@order_bp.route("/<int:order_id>", methods=["GET"])
@login_required
def get_order(order_id: int):
    """Fetch order details with ownership/role verification."""
    order = OrderModel.get_order_by_id(order_id)
    if not order:
        return jsonify({"success": False, "error": "Order not found."}), 404

    user = g.current_user
    if user["role"] == "customer" and order["customer_id"] != user.get("customer_id"):
        return jsonify({"success": False, "error": "Access denied."}), 403
    if user["role"] == "farmer":
        farmer_ids = {item["farmer_id"] for item in order["items"]}
        if user.get("farmer_id") not in farmer_ids:
            return jsonify({"success": False, "error": "Access denied."}), 403

    return jsonify({"success": True, "order": order})


@order_bp.route("/<int:order_id>/status", methods=["PUT"])
@role_required("farmer", "admin")
def update_order_status(order_id: int):
    """Allow an authorized farmer or admin to update order status."""
    data = request.get_json(silent=True) or {}
    new_status = (data.get("status") or "").strip()
    notes = (data.get("notes") or "").strip()

    if new_status not in VALID_ORDER_STATUSES:
        return jsonify({"success": False, "error": f"Invalid status. Allowed: {', '.join(VALID_ORDER_STATUSES)}"}), 400

    order = OrderModel.get_order_by_id(order_id)
    if not order:
        return jsonify({"success": False, "error": "Order not found."}), 404

    user = g.current_user
    if user["role"] == "farmer":
        farmer_ids = {item["farmer_id"] for item in order["items"]}
        if user.get("farmer_id") not in farmer_ids:
            return jsonify({"success": False, "error": "You can only update orders containing your products."}), 403

    ok, msg = OrderModel.update_status(order_id, new_status, notes)
    if not ok:
        return jsonify({"success": False, "error": msg}), 400

    return jsonify({
        "success": True,
        "message": msg,
        "order": OrderModel.get_order_by_id(order_id),
    })
