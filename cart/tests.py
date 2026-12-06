from django.core.cache import cache
from django.test import TestCase
from rest_framework.test import APIClient

from core.testing import add_to_cart, make_product, make_user


class CartAPITests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.user = make_user(email="shopper@example.com")
        self.other = make_user(email="other@example.com")
        self.product = make_product(name="Cart Laptop", sku="CART-1", price="1000.00", stock=5)

    def test_cart_requires_verified_authentication(self):
        response = self.client.get("/api/cart/")
        self.assertIn(response.status_code, (401, 403))
        unverified = make_user(email="pending@example.com", verified=False)
        self.client.force_authenticate(unverified)
        self.assertIn(self.client.get("/api/cart/").status_code, (401, 403))

    def test_add_to_cart_creates_item_and_accumulates_quantity(self):
        self.client.force_authenticate(self.user)
        first = self.client.post(
            "/api/cart/add/", {"product_id": self.product.id, "quantity": 2}, format="json"
        )
        self.assertEqual(first.status_code, 201, first.data)
        self.assertEqual(first.data["cart"]["items"][0]["quantity"], 2)

        second = self.client.post(
            "/api/cart/add/", {"product_id": self.product.id, "quantity": 1}, format="json"
        )
        self.assertEqual(second.status_code, 200)
        self.assertEqual(second.data["cart"]["items"][0]["quantity"], 3)
        self.assertEqual(second.data["cart"]["total_items"], 3)

    def test_add_to_cart_rejects_quantity_above_stock(self):
        self.client.force_authenticate(self.user)
        response = self.client.post(
            "/api/cart/add/", {"product_id": self.product.id, "quantity": 6}, format="json"
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data["code"], "insufficient_stock")
        self.assertEqual(self.client.get("/api/cart/").data["items"], [])

    def test_add_to_cart_rejects_inactive_or_out_of_stock_product(self):
        self.product.is_active = False
        self.product.save(update_fields=["is_active"])
        self.client.force_authenticate(self.user)
        response = self.client.post("/api/cart/add/", {"product_id": self.product.id}, format="json")
        self.assertEqual(response.status_code, 404)

        self.product.is_active = True
        self.product.stock = 0
        self.product.save(update_fields=["is_active", "stock"])
        response = self.client.post("/api/cart/add/", {"product_id": self.product.id}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data["code"], "out_of_stock")

    def test_update_and_remove_cart_item(self):
        self.client.force_authenticate(self.user)
        item = add_to_cart(self.user, self.product, 1)
        response = self.client.patch(
            f"/api/cart/update/{item.id}/", {"quantity": 4}, format="json"
        )
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["cart"]["items"][0]["quantity"], 4)

        too_many = self.client.patch(
            f"/api/cart/update/{item.id}/", {"quantity": 50}, format="json"
        )
        self.assertEqual(too_many.status_code, 400)
        self.assertEqual(too_many.data["code"], "insufficient_stock")

        removed = self.client.delete(f"/api/cart/remove/{item.id}/")
        self.assertEqual(removed.status_code, 200)
        self.assertEqual(self.client.get("/api/cart/").data["items"], [])

    def test_cannot_modify_another_users_cart_item(self):
        item = add_to_cart(self.other, self.product, 1)
        self.client.force_authenticate(self.user)
        response = self.client.patch(
            f"/api/cart/update/{item.id}/", {"quantity": 2}, format="json"
        )
        self.assertEqual(response.status_code, 404)
        self.assertEqual(self.client.delete(f"/api/cart/remove/{item.id}/").status_code, 404)

    def test_clear_cart(self):
        add_to_cart(self.user, self.product, 2)
        self.client.force_authenticate(self.user)
        response = self.client.delete("/api/cart/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["items"], [])

    def test_wishlist_toggle_ids_and_remove(self):
        self.client.force_authenticate(self.user)
        response = self.client.post("/api/wishlist/toggle/", {"product_id": self.product.id}, format="json")
        self.assertEqual(response.status_code, 201)
        self.assertTrue(response.data["wishlisted"])
        self.assertEqual(self.client.get("/api/wishlist/ids/").data["product_ids"], [self.product.id])
        self.assertEqual(len(self.client.get("/api/wishlist/").data), 1)

        response = self.client.post("/api/wishlist/toggle/", {"product_id": self.product.id}, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.data["wishlisted"])

        self.client.post("/api/wishlist/toggle/", {"product_id": self.product.id}, format="json")
        self.assertEqual(self.client.delete(f"/api/wishlist/remove/{self.product.id}/").status_code, 200)
        self.assertEqual(self.client.get("/api/wishlist/ids/").data["product_ids"], [])
