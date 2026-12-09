"""Tests for Crop Price Comparison, Direct Farmer-to-Customer Messaging, and Bootstrap/Assets."""

import os
import sys
import tempfile
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "backend"))

from app import create_app


class PriceComparisonAndMessagingTestCase(unittest.TestCase):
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
        return self.client.get("/api/auth/csrf-token").get_json()["csrf_token"]

    def test_price_comparison_and_public_crop_prediction(self):
        comp_res = self.client.get("/api/ai/price-comparison")
        self.assertEqual(comp_res.status_code, 200)
        comp = comp_res.get_json()["comparison"]
        self.assertGreater(comp["summary"]["total_crops"], 0)
        first = comp["items"][0]
        self.assertIn("current_price", first)
        self.assertIn("predicted_price", first)
        self.assertIn("market_status", first)

        token = self._get_csrf()
        pred_res = self.client.post(
            "/api/ai/crop-price-predict",
            json={
                "product_name": "Heirloom Vine Tomatoes",
                "category": "Fresh Vegetables",
                "quantity": 100,
                "unit": "kg",
                "quality_grade": "Certified Organic",
            },
            headers={"X-CSRF-Token": token},
        )
        self.assertEqual(pred_res.status_code, 200)
        pred = pred_res.get_json()["prediction"]
        self.assertIn("recommended_price", pred)
        self.assertIn("benchmark_avg", pred)

    def test_direct_farmer_to_customer_messaging_flow(self):
        # 1. Customer logs in and sends direct message to Farmer #1
        token = self._get_csrf()
        cust_login = self.client.post(
            "/api/auth/customer/login",
            json={"email": "emily@example.com", "password": "Customer@123"},
            headers={"X-CSRF-Token": token},
        )
        self.assertEqual(cust_login.status_code, 200)

        send_res = self.client.post(
            "/api/messages/farmer",
            json={
                "farmer_id": 1,
                "product_id": 1,
                "subject": "Fresh Morning Harvest Inquiry",
                "message": "Can I reserve 15 kg of tomatoes for Saturday morning pickup?",
            },
            headers={"X-CSRF-Token": token},
        )
        self.assertEqual(send_res.status_code, 201)
        msg_id = send_res.get_json()["id"]

        cust_msgs = self.client.get("/api/messages/customer").get_json()["messages"]
        self.assertTrue(any(m["id"] == msg_id for m in cust_msgs))

        # 2. Farmer logs in and replies directly
        self.client.post("/api/auth/logout", headers={"X-CSRF-Token": token})
        token = self._get_csrf()
        farmer_login = self.client.post(
            "/api/auth/farmer/login",
            json={"email": "rajesh@greenvalleyfarm.com", "password": "Farmer@123"},
            headers={"X-CSRF-Token": token},
        )
        self.assertEqual(farmer_login.status_code, 200)

        reply_res = self.client.put(
            f"/api/messages/{msg_id}/reply",
            json={"reply": "Yes! We will reserve 15 kg fresh from Saturday morning harvest."},
            headers={"X-CSRF-Token": token},
        )
        self.assertEqual(reply_res.status_code, 200)

        farmer_msgs = self.client.get("/api/messages/farmer").get_json()["messages"]
        replied = [m for m in farmer_msgs if m["id"] == msg_id][0]
        self.assertEqual(replied["status"], "replied")
        self.assertIn("15 kg", replied["farmer_reply"])

    def test_frontend_pages_and_bootstrap_assets_served(self):
        for path in [
            "/",
            "/pages/price-comparison.html",
            "/pages/customer/marketplace.html",
            "/pages/customer/messages.html",
            "/pages/farmer/messages.html",
            "/vendor/bootstrap/bootstrap.min.css",
            "/vendor/bootstrap/bootstrap.bundle.min.js",
        ]:
            res = self.client.get(path)
            try:
                self.assertEqual(res.status_code, 200, f"Failed serving {path}")
            finally:
                res.close()


if __name__ == "__main__":
    unittest.main()
