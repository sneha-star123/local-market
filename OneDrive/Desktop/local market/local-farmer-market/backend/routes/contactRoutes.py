"""Contact form routes."""

from flask import Blueprint, jsonify, request
from config.db import get_db
from utils.validators import is_valid_email

contact_bp = Blueprint("contact", __name__, url_prefix="/api/contact")


@contact_bp.route("", methods=["POST"])
def submit_contact_message():
    """Save a public Contact Us message into SQLite."""
    data = request.get_json(silent=True) or {}
    name = (data.get("name") or "").strip()
    email = (data.get("email") or "").strip()
    subject = (data.get("subject") or "").strip()
    message = (data.get("message") or "").strip()

    if len(name) < 2:
        return jsonify({"success": False, "error": "Please enter your name."}), 400
    if not is_valid_email(email):
        return jsonify({"success": False, "error": "Please enter a valid email address."}), 400
    if len(subject) < 3:
        return jsonify({"success": False, "error": "Please enter a subject."}), 400
    if len(message) < 10:
        return jsonify({"success": False, "error": "Message must be at least 10 characters long."}), 400

    db = get_db()
    cur = db.execute(
        "INSERT INTO contact_messages (name, email, subject, message, status) VALUES (?, ?, ?, ?, 'new')",
        (name, email, subject, message),
    )
    db.commit()
    return jsonify({
        "success": True,
        "message": "Thank you for contacting Local Farmer Market! Our team will reply shortly.",
        "id": cur.lastrowid,
    }), 201
