"""Authentication, RBAC, and CSRF protection tests."""

import os
import sys
import tempfile
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "backend"))

from app import create_app


class AuthTestCase(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.tmp_dir.name, "test_market.db")
        self.app = create_app({
            "TESTING": True,
            "DATABASE_PATH": self.db_path,
            "UPLOAD_FOLDER": os.path.join(self.tmp_dir.name, "uploads"),
        })
        self.client = self.app.test_client()

    def tearDown(self):
        self.tmp_dir.cleanup()

    def _get_csrf(self):
        res = self.client.get("/api/auth/csrf-token")
        return res.get_json()["csrf_token"]

    def test_csrf_required_on_post(self):
        res = self.client.post("/api/auth/admin/login", json={
            "email": "admin@localfarmermarket.com",
            "password": "Admin@12345",
        })
        self.assertEqual(res.status_code, 403)

    def test_admin_login_and_rbac(self):
        token = self._get_csrf()
        # Customer cannot access admin dashboard
        cust_login = self.client.post(
            "/api/auth/customer/login",
            json={"email": "emily@example.com", "password": "Customer@123"},
            headers={"X-CSRF-Token": token},
        )
        self.assertEqual(cust_login.status_code, 200)
        denied = self.client.get("/api/admin/dashboard")
        self.assertEqual(denied.status_code, 403)

        # Admin logs in and accesses dashboard
        self.client.post("/api/auth/logout", headers={"X-CSRF-Token": token})
        token = self._get_csrf()
        admin_login = self.client.post(
            "/api/auth/admin/login",
            json={"email": "admin@localfarmermarket.com", "password": "Admin@12345"},
            headers={"X-CSRF-Token": token},
        )
        self.assertEqual(admin_login.status_code, 200)
        dash = self.client.get("/api/admin/dashboard")
        self.assertEqual(dash.status_code, 200)
        self.assertTrue(dash.get_json()["success"])
        self.assertGreaterEqual(dash.get_json()["stats"]["total_farmers"], 3)

    def test_farmer_and_customer_registration(self):
        token = self._get_csrf()
        f_res = self.client.post(
            "/api/auth/farmer/register",
            json={
                "full_name": "Test Farmer",
                "email": "newfarmer@test.com",
                "phone": "+1-555-3333",
                "farm_name": "Sunny Acres",
                "farm_location": "Valley County",
                "password": "Strong@Password1",
                "confirm_password": "Strong@Password1",
            },
            headers={"X-CSRF-Token": token},
        )
        self.assertEqual(f_res.status_code, 201)

        c_res = self.client.post(
            "/api/auth/customer/register",
            json={
                "full_name": "Test Customer",
                "email": "newcust@test.com",
                "phone": "+1-555-4444",
                "address": "10 Main St",
                "password": "Strong@Password1",
                "confirm_password": "Strong@Password1",
            },
            headers={"X-CSRF-Token": token},
        )
        self.assertEqual(c_res.status_code, 201)


if __name__ == "__main__":
    unittest.main()
