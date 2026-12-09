"""Delivery and order tracking routes."""

from flask import Blueprint, g, jsonify, request
from middleware.authMiddleware import login_required, role_required
from models.deliveryModel import DeliveryModel
from models.orderModel import OrderModel
from utils.validators import VALID_ORDER_STATUSES

delivery_bp = Blueprint("deliveries", __name__, url_prefix="/api/deliveries")


@delivery_bp.route("/track/<query>", methods=["GET"])
@login_required
def track_order(query: str):
    """Allow customers, farmers, and admins to track an order by order number or tracking number."""
    delivery = DeliveryModel.find_by_order_or_tracking(query)
    if not delivery:
        return jsonify({"success": False, "error": "No order or tracking record found for that ID."}), 404

    user = g.current_user
    if user["role"] == "customer" and delivery["customer_id"] != user.get("customer_id"):
        return jsonify({"success": False, "error": "You can only track your own orders."}), 403

    order = OrderModel.get_order_by_id(delivery["order_id"])
    return jsonify({"success": True, "delivery": delivery, "order": order})


@delivery_bp.route("", methods=["GET"])
@role_required("admin")
def list_deliveries():
    """Admin view of all deliveries with search and status filters."""
    status_filter = (request.args.get("status") or "").strip()
    search = (request.args.get("search") or "").strip()
    deliveries = DeliveryModel.list_all(status_filter=status_filter, search=search)
    return jsonify({"success": True, "deliveries": deliveries})


@delivery_bp.route("/<int:delivery_id>", methods=["PUT"])
@role_required("admin")
def update_delivery(delivery_id: int):
    """Admin update for delivery status, driver info, ETA, and notes."""
    data = request.get_json(silent=True) or {}
    delivery_status = (data.get("delivery_status") or "").strip()
    if delivery_status not in VALID_ORDER_STATUSES:
        return jsonify({"success": False, "error": f"Invalid status. Choose one of: {', '.join(VALID_ORDER_STATUSES)}"}), 400

    driver_name = data.get("driver_name") or "GreenFleet Courier"
    driver_phone = data.get("driver_phone") or "+1-555-0199"
    estimated_delivery = data.get("estimated_delivery") or ""
    delivery_notes = data.get("delivery_notes") or f"Updated to {delivery_status}"

    ok = DeliveryModel.update_delivery(
        delivery_id, delivery_status, driver_name, driver_phone, estimated_delivery, delivery_notes
    )
    if not ok:
        return jsonify({"success": False, "error": "Delivery record not found."}), 404

    return jsonify({"success": True, "message": "Delivery details updated."})
