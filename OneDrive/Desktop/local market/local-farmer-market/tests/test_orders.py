"""Shopping cart, order placement, stock deduction, and order tracking tests."""

import os
import sys
import tempfile
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "backend"))

from app import create_app


class OrdersAndCartTestCase(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.tmp_dir.name, "test_orders.db")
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

    def test_cart_checkout_stock_validation_and_tracking(self):
        csrf = self._get_csrf()
        self.client.post(
            "/api/auth/customer/login",
            json={"email": "emily@example.com", "password": "Customer@123"},
            headers={"X-CSRF-Token": csrf},
        )

        # Product 1 is Heirloom Vine Tomatoes (stock 120)
        too_much = self.client.post(
            "/api/cart/items",
            json={"product_id": 1, "quantity": 999},
            headers={"X-CSRF-Token": csrf},
        )
        self.assertEqual(too_much.status_code, 400)

        add_ok = self.client.post(
            "/api/cart/items",
            json={"product_id": 1, "quantity": 5},
            headers={"X-CSRF-Token": csrf},
        )
        self.assertEqual(add_ok.status_code, 200)
        self.assertEqual(add_ok.get_json()["cart"]["item_count"], 1)

        order_res = self.client.post(
            "/api/orders",
            json={"shipping_address": "214 Maple Street, Greenfield", "contact_phone": "+1-555-0201"},
            headers={"X-CSRF-Token": csrf},
        )
        self.assertEqual(order_res.status_code, 201)
        order = order_res.get_json()["order"]
        self.assertEqual(order["status"], "Pending")

        # Verify stock deducted (120 -> 115)
        prod = self.client.get("/api/products/1").get_json()["product"]
        self.assertEqual(prod["quantity"], 115)

        # Farmer updates order status to Out for Delivery
        self.client.post("/api/auth/logout", headers={"X-CSRF-Token": csrf})
        csrf = self._get_csrf()
        self.client.post(
            "/api/auth/farmer/login",
            json={"email": "rajesh@greenvalleyfarm.com", "password": "Farmer@123"},
            headers={"X-CSRF-Token": csrf},
        )
        upd = self.client.put(
            f"/api/orders/{order['id']}/status",
            json={"status": "Out for Delivery"},
            headers={"X-CSRF-Token": csrf},
        )
        self.assertEqual(upd.status_code, 200)

        # Customer tracks order
        self.client.post("/api/auth/logout", headers={"X-CSRF-Token": csrf})
        csrf = self._get_csrf()
        self.client.post(
            "/api/auth/customer/login",
            json={"email": "emily@example.com", "password": "Customer@123"},
            headers={"X-CSRF-Token": csrf},
        )
        track = self.client.get(f"/api/deliveries/track/{order['order_number']}")
        self.assertEqual(track.status_code, 200)
        self.assertEqual(track.get_json()["delivery"]["delivery_status"], "Out for Delivery")


if __name__ == "__main__":
    unittest.main()
