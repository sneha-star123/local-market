"""Direct Farmer-to-Customer connection and messaging routes."""

from flask import Blueprint, g, jsonify, request
from middleware.authMiddleware import load_current_user, role_required
from models.farmerModel import FarmerModel
from models.messageModel import MessageModel
from utils.validators import is_valid_email

message_bp = Blueprint("messages", __name__, url_prefix="/api/messages")


@message_bp.route("/farmer", methods=["POST"])
def send_message_to_farmer():
    """Allow a customer (or marketplace visitor) to contact a specific farmer directly."""
    data = request.get_json(silent=True) or {}
    farmer_id_raw = data.get("farmer_id")
    product_id_raw = data.get("product_id")
    subject = (data.get("subject") or "").strip()
    message = (data.get("message") or "").strip()

    try:
        farmer_id = int(farmer_id_raw)
    except (TypeError, ValueError):
        return jsonify({"success": False, "error": "Please select a valid farmer."}), 400

    farmer = FarmerModel.find_by_id(farmer_id)
    if not farmer or farmer.get("approval_status") != "approved":
        return jsonify({"success": False, "error": "Farmer not found."}), 404

    user = load_current_user()
    customer_id = user.get("customer_id") if user and user["role"] == "customer" else None
    sender_name = (data.get("sender_name") or (user["full_name"] if user else "")).strip()
    sender_email = (data.get("sender_email") or (user["email"] if user else "")).strip()
    sender_phone = (data.get("sender_phone") or (user.get("phone", "") if user else "")).strip()

    if len(sender_name) < 2:
        return jsonify({"success": False, "error": "Please provide your name."}), 400
    if not is_valid_email(sender_email):
        return jsonify({"success": False, "error": "Please provide a valid email address."}), 400
    if len(subject) < 2:
        return jsonify({"success": False, "error": "Please enter a subject."}), 400
    if len(message) < 5:
        return jsonify({"success": False, "error": "Message must be at least 5 characters."}), 400

    product_id = int(product_id_raw) if product_id_raw and str(product_id_raw).isdigit() else None
    msg_id = MessageModel.create_message(
        farmer_id=farmer_id,
        customer_id=customer_id,
        product_id=product_id,
        sender_name=sender_name,
        sender_email=sender_email,
        sender_phone=sender_phone,
        subject=subject,
        message=message,
    )
    return jsonify({
        "success": True,
        "message": f"Your direct message has been sent to {farmer['farm_name']}!",
        "id": msg_id,
    }), 201


@message_bp.route("/farmer", methods=["GET"])
@role_required("farmer")
def get_farmer_messages():
    """Fetch all customer inquiries sent directly to the logged-in farmer."""
    messages = MessageModel.list_for_farmer(g.current_user["farmer_id"])
    return jsonify({"success": True, "messages": messages})


@message_bp.route("/<int:message_id>/reply", methods=["PUT"])
@role_required("farmer")
def reply_farmer_message(message_id: int):
    """Allow a farmer to reply directly to a customer's inquiry."""
    msg = MessageModel.find_by_id(message_id)
    if not msg:
        return jsonify({"success": False, "error": "Message not found."}), 404
    if msg["farmer_id"] != g.current_user["farmer_id"]:
        return jsonify({"success": False, "error": "Access denied."}), 403

    data = request.get_json(silent=True) or {}
    reply_text = (data.get("reply") or "").strip()
    if len(reply_text) < 2:
        return jsonify({"success": False, "error": "Please enter a reply message."}), 400

    MessageModel.reply_to_message(message_id, reply_text)
    return jsonify({"success": True, "message": "Reply sent to customer successfully!"})


@message_bp.route("/customer", methods=["GET"])
@role_required("customer")
def get_customer_messages():
    """Fetch all direct farmer conversations for the logged-in customer."""
    messages = MessageModel.list_for_customer(g.current_user["customer_id"])
    return jsonify({"success": True, "messages": messages})
