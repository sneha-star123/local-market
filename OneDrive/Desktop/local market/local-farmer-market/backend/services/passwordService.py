"""Password reset token generation, verification, and update service."""

import hashlib
import os
import secrets
from datetime import datetime, timedelta, timezone
from typing import Tuple
from werkzeug.security import generate_password_hash
from config.db import get_db
from utils.validators import validate_password_strength


class PasswordService:
    """Secure password reset token lifecycle."""

    @staticmethod
    def _hash_token(raw_token: str) -> str:
        return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()

    @staticmethod
    def create_reset_token(user_id: int) -> Tuple[str, int]:
        """Invalidate older unused tokens for user_id and issue a new hashed token."""
        db = get_db()
        expiry_minutes = int(os.environ.get("RESET_TOKEN_EXPIRY_MINUTES", "30"))
        raw_token = secrets.token_urlsafe(32)
        token_hash = PasswordService._hash_token(raw_token)
        expires_at = (datetime.now(timezone.utc) + timedelta(minutes=expiry_minutes)).strftime("%Y-%m-%d %H:%M:%S")

        # Mark existing unused tokens for this user as invalid/used so old tokens cannot be reused
        db.execute(
            "UPDATE password_reset_tokens SET is_used = 1, used_at = datetime('now') WHERE user_id = ? AND is_used = 0",
            (user_id,),
        )
        db.execute(
            """INSERT INTO password_reset_tokens (user_id, token_hash, expires_at, is_used)
               VALUES (?, ?, ?, 0)""",
            (user_id, token_hash, expires_at),
        )
        db.commit()
        return raw_token, expiry_minutes

    @staticmethod
    def verify_reset_token(raw_token: str) -> Tuple[bool, dict | None, str]:
        """Verify that a raw token exists, is unused, and has not expired."""
        if not raw_token or not isinstance(raw_token, str):
            return False, None, "Reset token is required."

        db = get_db()
        token_hash = PasswordService._hash_token(raw_token.strip())
        row = db.execute(
            """SELECT prt.id AS token_id, prt.user_id, prt.expires_at, prt.is_used,
                      u.full_name, u.email, u.role, u.is_active
               FROM password_reset_tokens prt
               JOIN users u ON u.id = prt.user_id
               WHERE prt.token_hash = ?""",
            (token_hash,),
        ).fetchone()

        if not row:
            return False, None, "Invalid reset token."
        if row["is_used"]:
            return False, None, "This reset token has already been used."
        if not row["is_active"]:
            return False, None, "This account is currently deactivated."

        raw_expires = row["expires_at"]
        if isinstance(raw_expires, datetime):
            expires_at = raw_expires.replace(tzinfo=None)
        else:
            expires_at = datetime.strptime(str(raw_expires), "%Y-%m-%d %H:%M:%S")
        if datetime.now(timezone.utc).replace(tzinfo=None) > expires_at:
            return False, None, "This reset token has expired. Please request a new one."

        result = dict(row)
        result["expires_at"] = expires_at.strftime("%Y-%m-%d %H:%M:%S")
        return True, result, "Token is valid."

    @staticmethod
    def reset_password(raw_token: str, new_password: str, confirm_password: str) -> Tuple[bool, str, str]:
        """Validate token and passwords, update password hash, and invalidate token."""
        if new_password != confirm_password:
            return False, "Passwords do not match.", ""

        strong, msg = validate_password_strength(new_password)
        if not strong:
            return False, msg, ""

        valid, info, err = PasswordService.verify_reset_token(raw_token)
        if not valid or not info:
            return False, err, ""

        db = get_db()
        pw_hash = generate_password_hash(new_password)
        db.execute(
            "UPDATE users SET password_hash = ?, updated_at = datetime('now') WHERE id = ?",
            (pw_hash, info["user_id"]),
        )
        db.execute(
            "UPDATE password_reset_tokens SET is_used = 1, used_at = datetime('now') WHERE id = ?",
            (info["token_id"],),
        )
        db.commit()
        return True, "Your password has been reset successfully.", info["role"]
