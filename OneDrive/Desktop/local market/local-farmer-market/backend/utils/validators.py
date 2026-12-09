"""Input validation and sanitization helpers."""

import re
from typing import Tuple

EMAIL_REGEX = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
PHONE_REGEX = re.compile(r"^[0-9+\-\s()]{7,20}$")

VALID_ORDER_STATUSES = [
    "Pending",
    "Confirmed",
    "Processing",
    "Shipped",
    "Out for Delivery",
    "Delivered",
    "Cancelled",
]

ALLOWED_IMAGE_EXTENSIONS = {"png", "jpg", "jpeg", "gif", "webp", "svg"}


def is_valid_email(email: str) -> bool:
    """Validate email format."""
    if not email or not isinstance(email, str):
        return False
    return bool(EMAIL_REGEX.match(email.strip()))


def is_valid_phone(phone: str) -> bool:
    """Validate optional/required phone number format."""
    if not phone or not isinstance(phone, str):
        return False
    return bool(PHONE_REGEX.match(phone.strip()))


def validate_password_strength(password: str) -> Tuple[bool, str]:
    """Ensure password has >= 8 chars, uppercase, lowercase, digit, and special char."""
    if not password or not isinstance(password, str):
        return False, "Password is required."
    if len(password) < 8:
        return False, "Password must be at least 8 characters long."
    if not any(c.isupper() for c in password):
        return False, "Password must contain at least one uppercase letter."
    if not any(c.islower() for c in password):
        return False, "Password must contain at least one lowercase letter."
    if not any(c.isdigit() for c in password):
        return False, "Password must contain at least one number."
    if not any(c in "!@#$%^&*()_+-=[]{}|;:',.<>?/`~" for c in password):
        return False, "Password must contain at least one special character."
    return True, ""


def slugify(text: str) -> str:
    """Create a URL-safe slug."""
    cleaned = re.sub(r"[^a-zA-Z0-9\s-]", "", (text or "").strip().lower())
    return re.sub(r"[\s-]+", "-", cleaned).strip("-")


def allowed_file(filename: str) -> bool:
    """Check whether an uploaded filename has an allowed image extension."""
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_IMAGE_EXTENSIONS


def parse_positive_float(value, field_name: str = "Value") -> Tuple[float | None, str | None]:
    """Parse a positive float safely."""
    try:
        num = float(value)
    except (TypeError, ValueError):
        return None, f"{field_name} must be a valid number."
    if num <= 0:
        return None, f"{field_name} must be greater than zero."
    return round(num, 2), None


def parse_non_negative_float(value, field_name: str = "Value") -> Tuple[float | None, str | None]:
    """Parse a non-negative float safely."""
    try:
        num = float(value)
    except (TypeError, ValueError):
        return None, f"{field_name} must be a valid number."
    if num < 0:
        return None, f"{field_name} cannot be negative."
    return round(num, 2), None
