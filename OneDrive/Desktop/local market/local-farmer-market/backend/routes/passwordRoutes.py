"""Forgot Password and Reset Password routes for Admin, Farmer, and Customer accounts."""

import os
from flask import Blueprint, current_app, jsonify, request
from models.userModel import UserModel
from services.emailService import EmailService
from services.passwordService import PasswordService
from utils.validators import is_valid_email

password_bp = Blueprint("password", __name__, url_prefix="/api/password")

ROLE_LOGIN_URLS = {
    "admin": "/pages/auth/admin-login.html",
    "farmer": "/pages/auth/farmer-login.html",
    "customer": "/pages/auth/customer-login.html",
}


@password_bp.route("/forgot", methods=["POST"])
def forgot_password():
    """Generate a hashed reset token and send a password reset link via SMTP."""
    data = request.get_json(silent=True) or {}
    email = (data.get("email") or "").strip().lower()

    if not is_valid_email(email):
        return jsonify({"success": False, "error": "Please enter a valid registered email address."}), 400

    user = UserModel.find_by_email(email)
    if not user or not user["is_active"]:
        # Generic response prevents email enumeration while informing user cleanly
        return jsonify({
            "success": True,
            "email_sent": True,
            "message": "If an active account exists for this email, a password reset link has been sent.",
        })

    raw_token, expiry_minutes = PasswordService.create_reset_token(user["id"])
    base_url = os.environ.get("APP_BASE_URL", request.host_url.rstrip("/")).rstrip("/")
    reset_link = f"{base_url}/pages/auth/verify-reset-token.html?token={raw_token}"

    sent, mail_msg = EmailService.send_password_reset_email(
        to_email=user["email"],
        full_name=user["full_name"],
        reset_link=reset_link,
        token=raw_token,
        expiry_minutes=expiry_minutes,
    )

    response = {
        "success": True,
        "email_sent": sent,
        "expires_in_minutes": expiry_minutes,
        "message": (
            "Password reset instructions have been sent to your registered email address."
            if sent
            else "Password reset token generated. SMTP is not configured in .env; see server setup to enable email delivery."
        ),
    }

    # In local development when SMTP is not configured, expose preview link for testing without storing plain-text token in DB
    if not sent and current_app.config.get("ENV") == "development" and not current_app.config.get("TESTING"):
        response["dev_reset_link"] = f"/pages/auth/verify-reset-token.html?token={raw_token}"
        response["dev_note"] = mail_msg

    return jsonify(response)


@password_bp.route("/verify-token", methods=["POST"])
def verify_reset_token():
    """Verify whether a password reset token is valid, unused, and unexpired."""
    data = request.get_json(silent=True) or {}
    token = (data.get("token") or "").strip()

    valid, info, msg = PasswordService.verify_reset_token(token)
    if not valid or not info:
        return jsonify({"success": False, "valid": False, "error": msg}), 400

    return jsonify({
        "success": True,
        "valid": True,
        "message": msg,
        "email": info["email"],
        "role": info["role"],
        "expires_at": info["expires_at"],
    })


@password_bp.route("/reset", methods=["POST"])
def reset_password():
    """Reset the user's password and invalidate the token."""
    data = request.get_json(silent=True) or {}
    token = (data.get("token") or "").strip()
    new_password = data.get("new_password") or ""
    confirm_password = data.get("confirm_password") or ""

    ok, msg, role = PasswordService.reset_password(token, new_password, confirm_password)
    if not ok:
        return jsonify({"success": False, "error": msg}), 400

    return jsonify({
        "success": True,
        "message": msg,
        "role": role,
        "login_url": ROLE_LOGIN_URLS.get(role, "/pages/auth/customer-login.html"),
    })
