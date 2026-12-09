"""Product management, farmer approval, marketplace filtering, and AI feature tests."""

import os
import sys
import tempfile
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "backend"))

from app import create_app


class ProductsAndAITestCase(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.tmp_dir.name, "test_products.db")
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

    def test_public_marketplace_filters_and_ai_recommendations(self):
        cats = self.client.get("/api/products/categories").get_json()["categories"]
        self.assertEqual(len(cats), 6)

        prods = self.client.get("/api/products?search=Tomatoes").get_json()["products"]
        self.assertEqual(len(prods), 1)
        self.assertEqual(prods[0]["name"], "Heirloom Vine Tomatoes")

        recs = self.client.get("/api/ai/recommendations?limit=3").get_json()["recommendations"]
        self.assertEqual(len(recs["products"]), 3)

    def test_pending_farmer_approval_and_product_crud_and_ai(self):
        csrf = self._get_csrf()
        # Pending farmer (David Miller) cannot publish products yet
        self.client.post(
            "/api/auth/farmer/login",
            json={"email": "david@riverbendgrains.com", "password": "Farmer@123"},
            headers={"X-CSRF-Token": csrf},
        )
        blocked = self.client.post(
            "/api/products",
            json={"name": "Heritage Wheat", "category_id": 3, "price": 2.8, "quantity": 100, "description": "Fresh farm wheat"},
            headers={"X-CSRF-Token": csrf},
        )
        self.assertEqual(blocked.status_code, 403)

        # Admin approves farmer
        self.client.post("/api/auth/logout", headers={"X-CSRF-Token": csrf})
        csrf = self._get_csrf()
        self.client.post(
            "/api/auth/admin/login",
            json={"email": "admin@localfarmermarket.com", "password": "Admin@12345"},
            headers={"X-CSRF-Token": csrf},
        )
        farmers = self.client.get("/api/admin/farmers?approval_status=pending").get_json()["farmers"]
        pending_id = farmers[0]["id"]
        approve_res = self.client.put(
            f"/api/admin/farmers/{pending_id}/approval",
            json={"status": "approved"},
            headers={"X-CSRF-Token": csrf},
        )
        self.assertEqual(approve_res.status_code, 200)

        # Now farmer logs in, runs AI price & demand prediction, creates & edits product
        self.client.post("/api/auth/logout", headers={"X-CSRF-Token": csrf})
        csrf = self._get_csrf()
        self.client.post(
            "/api/auth/farmer/login",
            json={"email": "david@riverbendgrains.com", "password": "Farmer@123"},
            headers={"X-CSRF-Token": csrf},
        )

        price_ai = self.client.post(
            "/api/ai/price-prediction",
            json={"product_name": "Heritage Wheat", "category": "Grains", "quantity": 100, "unit": "kg"},
            headers={"X-CSRF-Token": csrf},
        )
        self.assertEqual(price_ai.status_code, 200)
        self.assertGreater(price_ai.get_json()["prediction"]["recommended_price"], 0)

        demand_ai = self.client.post(
            "/api/ai/demand-prediction",
            json={"product_name": "Heritage Wheat", "category": "Grains"},
            headers={"X-CSRF-Token": csrf},
        )
        self.assertEqual(demand_ai.status_code, 200)
        self.assertIn("demand_level", demand_ai.get_json()["prediction"])

        created = self.client.post(
            "/api/products",
            json={"name": "Heritage Wheat", "category_id": 3, "price": 2.8, "quantity": 100, "unit": "kg", "description": "Fresh farm wheat"},
            headers={"X-CSRF-Token": csrf},
        )
        self.assertEqual(created.status_code, 201)
        pid = created.get_json()["product"]["id"]

        updated = self.client.put(
            f"/api/products/{pid}",
            json={"price": 3.10},
            headers={"X-CSRF-Token": csrf},
        )
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(updated.get_json()["product"]["price"], 3.10)


if __name__ == "__main__":
    unittest.main()
