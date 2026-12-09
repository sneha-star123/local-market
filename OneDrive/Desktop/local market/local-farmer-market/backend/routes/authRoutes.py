"""Authentication routes for Admin, Farmer, and Customer roles."""

from flask import Blueprint, g, jsonify, request, session
from middleware.authMiddleware import ensure_csrf_token, load_current_user, login_required
from models.customerModel import CustomerModel
from models.farmerModel import FarmerModel
from models.userModel import UserModel
from utils.validators import is_valid_email, is_valid_phone, validate_password_strength

auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")


@auth_bp.route("/csrf-token", methods=["GET"])
def get_csrf_token():
    """Issue and return a session-bound CSRF token."""
    token = ensure_csrf_token()
    return jsonify({"success": True, "csrf_token": token})


@auth_bp.route("/me", methods=["GET"])
def get_me():
    """Return the currently logged-in user profile or null."""
    user = load_current_user()
    if not user:
        return jsonify({"success": True, "authenticated": False, "user": None})
    return jsonify({"success": True, "authenticated": True, "user": user})


@auth_bp.route("/admin/login", methods=["POST"])
def admin_login():
    return _handle_role_login("admin")


@auth_bp.route("/farmer/login", methods=["POST"])
def farmer_login():
    return _handle_role_login("farmer")


@auth_bp.route("/customer/login", methods=["POST"])
def customer_login():
    return _handle_role_login("customer")


def _handle_role_login(expected_role: str):
    data = request.get_json(silent=True) or {}
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""

    if not is_valid_email(email) or not password:
        return jsonify({"success": False, "error": "Please enter a valid email and password."}), 400

    user = UserModel.find_by_email(email)
    if not user or user["role"] != expected_role or not UserModel.verify_password(user, password):
        return jsonify({"success": False, "error": "Invalid email or password for this portal."}), 401

    if not user["is_active"]:
        return jsonify({"success": False, "error": "Your account has been deactivated. Contact support."}), 403

    session["user_id"] = user["id"]
    session["role"] = user["role"]
    session.permanent = True
    ensure_csrf_token()

    full_user = load_current_user()
    return jsonify({
        "success": True,
        "message": f"Welcome back, {full_user['full_name']}!",
        "user": full_user,
    })


@auth_bp.route("/farmer/register", methods=["POST"])
def farmer_register():
    data = request.get_json(silent=True) or {}
    full_name = (data.get("full_name") or "").strip()
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""
    confirm_password = data.get("confirm_password") or ""
    phone = (data.get("phone") or "").strip()
    address = (data.get("address") or "").strip()
    farm_name = (data.get("farm_name") or "").strip()
    farm_location = (data.get("farm_location") or "").strip()
    farm_size = (data.get("farm_size") or "").strip()
    farming_type = (data.get("farming_type") or "Organic & Traditional").strip()
    bio = (data.get("bio") or "").strip()

    if len(full_name) < 2:
        return jsonify({"success": False, "error": "Full name is required."}), 400
    if not is_valid_email(email):
        return jsonify({"success": False, "error": "Please enter a valid email address."}), 400
    if not is_valid_phone(phone):
        return jsonify({"success": False, "error": "Please enter a valid phone number."}), 400
    if not farm_name or not farm_location:
        return jsonify({"success": False, "error": "Farm name and farm location are required."}), 400
    if confirm_password and password != confirm_password:
        return jsonify({"success": False, "error": "Passwords do not match."}), 400

    ok_pw, pw_err = validate_password_strength(password)
    if not ok_pw:
        return jsonify({"success": False, "error": pw_err}), 400

    if UserModel.find_by_email(email):
        return jsonify({"success": False, "error": "An account with this email already exists."}), 409

    user_id = UserModel.create_user(full_name, email, password, "farmer", phone, address)
    FarmerModel.create_farmer(user_id, farm_name, farm_location, farm_size, farming_type, bio, approval_status="pending")

    return jsonify({
        "success": True,
        "message": "Farmer registration submitted! An admin will review and approve your farm account shortly.",
    }), 201


@auth_bp.route("/customer/register", methods=["POST"])
def customer_register():
    data = request.get_json(silent=True) or {}
    full_name = (data.get("full_name") or "").strip()
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""
    confirm_password = data.get("confirm_password") or ""
    phone = (data.get("phone") or "").strip()
    address = (data.get("address") or "").strip()
    city = (data.get("city") or "").strip()
    state = (data.get("state") or "").strip()
    postal_code = (data.get("postal_code") or "").strip()
    preferred_categories = (data.get("preferred_categories") or "").strip()

    if len(full_name) < 2:
        return jsonify({"success": False, "error": "Full name is required."}), 400
    if not is_valid_email(email):
        return jsonify({"success": False, "error": "Please enter a valid email address."}), 400
    if not is_valid_phone(phone):
        return jsonify({"success": False, "error": "Please enter a valid phone number."}), 400
    if confirm_password and password != confirm_password:
        return jsonify({"success": False, "error": "Passwords do not match."}), 400

    ok_pw, pw_err = validate_password_strength(password)
    if not ok_pw:
        return jsonify({"success": False, "error": pw_err}), 400

    if UserModel.find_by_email(email):
        return jsonify({"success": False, "error": "An account with this email already exists."}), 409

    user_id = UserModel.create_user(full_name, email, password, "customer", phone, address)
    CustomerModel.create_customer(user_id, city, state, postal_code, preferred_categories)

    return jsonify({
        "success": True,
        "message": "Customer registration successful! You can now log in and start shopping.",
    }), 201


@auth_bp.route("/logout", methods=["POST"])
@login_required
def logout():
    """Securely clear user session while preserving CSRF continuity on next token fetch."""
    role = (g.current_user or {}).get("role", "customer")
    session.clear()
    ensure_csrf_token()
    return jsonify({
        "success": True,
        "message": "You have been logged out securely.",
        "role": role,
    })
