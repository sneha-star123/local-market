"""Authentication, role-based access control, and CSRF protection middleware."""

import hmac
import secrets
from functools import wraps
from flask import current_app, g, jsonify, request, session
from config.db import get_db


def ensure_csrf_token() -> str:
    """Return the session's CSRF token, generating one if missing."""
    token = session.get("csrf_token")
    if not token:
        token = secrets.token_urlsafe(32)
        session["csrf_token"] = token
    return token


def verify_csrf_request() -> bool:
    """Verify the CSRF token on state-changing API requests."""
    if current_app.config.get("DISABLE_CSRF", False):
        return True

    expected = session.get("csrf_token")
    if not expected:
        return False

    provided = request.headers.get("X-CSRF-Token")
    if not provided:
        provided = request.form.get("csrf_token")
    if not provided and request.is_json:
        body = request.get_json(silent=True) or {}
        if isinstance(body, dict):
            provided = body.get("csrf_token")

    if not provided or not isinstance(provided, str):
        return False

    return hmac.compare_digest(expected, provided)


def load_current_user():
    """Load the authenticated user and role-specific profile into flask.g."""
    user_id = session.get("user_id")
    if not user_id:
        g.current_user = None
        return None

    db = get_db()
    user = db.execute(
        """SELECT id, full_name, email, role, phone, address, is_active, created_at, updated_at
           FROM users WHERE id = ?""",
        (user_id,),
    ).fetchone()

    if not user or not user["is_active"]:
        session.pop("user_id", None)
        session.pop("role", None)
        g.current_user = None
        return None

    user_dict = dict(user)
    if user_dict["role"] == "farmer":
        farmer = db.execute(
            """SELECT id AS farmer_id, farm_name, farm_location, farm_size, farming_type, bio, approval_status
               FROM farmers WHERE user_id = ?""",
            (user_dict["id"],),
        ).fetchone()
        if farmer:
            user_dict.update(dict(farmer))
    elif user_dict["role"] == "customer":
        customer = db.execute(
            """SELECT id AS customer_id, city, state, postal_code, preferred_categories, browsing_history
               FROM customers WHERE user_id = ?""",
            (user_dict["id"],),
        ).fetchone()
        if customer:
            user_dict.update(dict(customer))

    g.current_user = user_dict
    return user_dict


def login_required(fn):
    """Require an authenticated active user."""
    @wraps(fn)
    def wrapper(*args, **kwargs):
        user = getattr(g, "current_user", None) or load_current_user()
        if not user:
            return jsonify({"success": False, "error": "Authentication required. Please log in."}), 401
        return fn(*args, **kwargs)
    return wrapper


def role_required(*allowed_roles):
    """Require an authenticated user whose role is in allowed_roles."""
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            user = getattr(g, "current_user", None) or load_current_user()
            if not user:
                return jsonify({"success": False, "error": "Authentication required. Please log in."}), 401
            if user["role"] not in allowed_roles:
                return jsonify({"success": False, "error": "Access denied. Insufficient permissions."}), 403
            return fn(*args, **kwargs)
        return wrapper
    return decorator


def approved_farmer_required(fn):
    """Require an authenticated farmer whose registration has been approved by an admin."""
    @wraps(fn)
    def wrapper(*args, **kwargs):
        user = getattr(g, "current_user", None) or load_current_user()
        if not user:
            return jsonify({"success": False, "error": "Authentication required."}), 401
        if user["role"] != "farmer":
            return jsonify({"success": False, "error": "Farmer access required."}), 403
        if user.get("approval_status") != "approved":
            return jsonify({
                "success": False,
                "error": "Your farmer account is pending admin approval before managing products.",
            }), 403
        return fn(*args, **kwargs)
    return wrapper
