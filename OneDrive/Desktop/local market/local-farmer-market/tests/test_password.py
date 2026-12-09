"""Forgot Password and Reset Password lifecycle tests."""

import os
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "backend"))

from app import create_app
from config.db import open_connection


class PasswordResetTestCase(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.tmp_dir.name, "test_pw.db")
        self.app = create_app({
            "TESTING": True,
            "DATABASE_PATH": self.db_path,
            "UPLOAD_FOLDER": os.path.join(self.tmp_dir.name, "uploads"),
        })
        self.client = self.app.test_client()

    def tearDown(self):
        self.tmp_dir.cleanup()

    def _get_csrf(self):
        return self.client.get("/api/auth/csrf-token").get_json()["csrf_token"]

    @patch("routes.passwordRoutes.EmailService.send_password_reset_email")
    def test_full_password_reset_flow_and_token_hashing(self, mock_send_email):
        captured = {}

        def fake_send(to_email, full_name, reset_link, token, expiry_minutes):
            captured["token"] = token
            return True, "Mocked email sent"

        mock_send_email.side_effect = fake_send

        csrf = self._get_csrf()
        res = self.client.post(
            "/api/password/forgot",
            json={"email": "emily@example.com"},
            headers={"X-CSRF-Token": csrf},
        )
        self.assertEqual(res.status_code, 200)
        self.assertTrue(res.get_json()["email_sent"])
        raw_token = captured["token"]

        # Verify raw token is NOT stored in plain text in SQLite
        conn = open_connection(self.db_path)
        row = conn.execute("SELECT token_hash, is_used FROM password_reset_tokens ORDER BY id DESC LIMIT 1").fetchone()
        conn.close()
        self.assertNotEqual(row["token_hash"], raw_token)
        self.assertEqual(len(row["token_hash"]), 64)  # SHA-256 hex digest

        # Verify token endpoint
        v_res = self.client.post(
            "/api/password/verify-token",
            json={"token": raw_token},
            headers={"X-CSRF-Token": csrf},
        )
        self.assertEqual(v_res.status_code, 200)
        self.assertTrue(v_res.get_json()["valid"])

        # Reject weak password
        weak_res = self.client.post(
            "/api/password/reset",
            json={"token": raw_token, "new_password": "123", "confirm_password": "123"},
            headers={"X-CSRF-Token": csrf},
        )
        self.assertEqual(weak_res.status_code, 400)

        # Valid reset
        r_res = self.client.post(
            "/api/password/reset",
            json={"token": raw_token, "new_password": "NewSecure@Password9", "confirm_password": "NewSecure@Password9"},
            headers={"X-CSRF-Token": csrf},
        )
        self.assertEqual(r_res.status_code, 200)
        self.assertEqual(r_res.get_json()["login_url"], "/pages/auth/customer-login.html")

        # Token cannot be reused
        reuse_res = self.client.post(
            "/api/password/verify-token",
            json={"token": raw_token},
            headers={"X-CSRF-Token": csrf},
        )
        self.assertEqual(reuse_res.status_code, 400)

        # New password works for login
        login_res = self.client.post(
            "/api/auth/customer/login",
            json={"email": "emily@example.com", "password": "NewSecure@Password9"},
            headers={"X-CSRF-Token": csrf},
        )
        self.assertEqual(login_res.status_code, 200)

    @patch("routes.passwordRoutes.EmailService.send_password_reset_email")
    def test_expired_token_rejected(self, mock_send_email):
        captured = {}
        mock_send_email.side_effect = lambda to_email, full_name, reset_link, token, expiry_minutes: (
            captured.update({"token": token}) or (True, "ok")
        )
        csrf = self._get_csrf()
        self.client.post("/api/password/forgot", json={"email": "emily@example.com"}, headers={"X-CSRF-Token": csrf})

        conn = open_connection(self.db_path)
        past = (datetime.now(timezone.utc) - timedelta(minutes=5)).strftime("%Y-%m-%d %H:%M:%S")
        conn.execute("UPDATE password_reset_tokens SET expires_at = ?", (past,))
        conn.commit()
        conn.close()

        v_res = self.client.post(
            "/api/password/verify-token",
            json={"token": captured["token"]},
            headers={"X-CSRF-Token": csrf},
        )
        self.assertEqual(v_res.status_code, 400)
        self.assertIn("expired", v_res.get_json()["error"].lower())


if __name__ == "__main__":
    unittest.main()
