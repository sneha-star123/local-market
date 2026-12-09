"""Shopping cart routes for authenticated customers."""

from flask import Blueprint, g, jsonify, request
from middleware.authMiddleware import role_required
from models.cartModel import CartModel
from utils.validators import parse_non_negative_float, parse_positive_float

cart_bp = Blueprint("cart", __name__, url_prefix="/api/cart")


@cart_bp.route("", methods=["GET"])
@role_required("customer")
def view_cart():
    customer_id = g.current_user["customer_id"]
    cart = CartModel.get_cart_details(customer_id)
    return jsonify({"success": True, "cart": cart})


@cart_bp.route("/items", methods=["POST"])
@role_required("customer")
def add_to_cart():
    data = request.get_json(silent=True) or {}
    try:
        product_id = int(data.get("product_id"))
    except (TypeError, ValueError):
        return jsonify({"success": False, "error": "Valid product_id is required."}), 400

    qty, err = parse_positive_float(data.get("quantity", 1), "Quantity")
    if err:
        return jsonify({"success": False, "error": err}), 400

    customer_id = g.current_user["customer_id"]
    ok, msg = CartModel.add_item(customer_id, product_id, qty)
    if not ok:
        return jsonify({"success": False, "error": msg}), 400

    cart = CartModel.get_cart_details(customer_id)
    return jsonify({"success": True, "message": msg, "cart": cart})


@cart_bp.route("/items/<int:cart_item_id>", methods=["PUT"])
@role_required("customer")
def update_cart_item(cart_item_id: int):
    data = request.get_json(silent=True) or {}
    qty, err = parse_non_negative_float(data.get("quantity"), "Quantity")
    if err:
        return jsonify({"success": False, "error": err}), 400

    customer_id = g.current_user["customer_id"]
    ok, msg = CartModel.update_item_quantity(customer_id, cart_item_id, qty)
    if not ok:
        return jsonify({"success": False, "error": msg}), 400

    cart = CartModel.get_cart_details(customer_id)
    return jsonify({"success": True, "message": msg, "cart": cart})


@cart_bp.route("/items/<int:cart_item_id>", methods=["DELETE"])
@role_required("customer")
def remove_cart_item(cart_item_id: int):
    customer_id = g.current_user["customer_id"]
    removed = CartModel.remove_item(customer_id, cart_item_id)
    if not removed:
        return jsonify({"success": False, "error": "Cart item not found."}), 404

    cart = CartModel.get_cart_details(customer_id)
    return jsonify({"success": True, "message": "Item removed from cart.", "cart": cart})


@cart_bp.route("", methods=["DELETE"])
@role_required("customer")
def clear_cart():
    customer_id = g.current_user["customer_id"]
    CartModel.clear_cart(customer_id)
    return jsonify({"success": True, "message": "Cart cleared.", "cart": CartModel.get_cart_details(customer_id)})
