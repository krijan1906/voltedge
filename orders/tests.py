from decimal import Decimal

from django.core.cache import cache
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from cart.models import Cart
from core.testing import add_to_cart, make_product, make_user
from orders.models import InventoryHistory, Order
from payments.models import Payment


ADDRESS = {
    "full_name": "Test Customer",
    "phone": "+977 9801234567",
    "address_line1": "123 Test Avenue",
    "address_line2": "Lakeside",
    "city": "Kathmandu",
    "state": "Bagmati",
    "postal_code": "44600",
    "country": "Nepal",
}


class OrderCheckoutTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.user = make_user(email="buyer@example.com")
        self.product = make_product(
            name="Order Laptop", sku="ORDER-1", price="100.00", discount_price="80.00", stock=5
        )
        self.client.force_authenticate(self.user)

    def place_order(self, **overrides):
        payload = {**ADDRESS, "payment_method": "cod", **overrides}
        return self.client.post("/api/orders/create/", payload, format="json")

    def test_order_creation_decrements_stock_records_history_and_clears_cart(self):
        add_to_cart(self.user, self.product, 2)
        response = self.place_order(notes="Leave with the guard.")

        self.assertEqual(response.status_code, 201, response.data)
        order = Order.objects.get()
        self.assertEqual(order.status, Order.STATUS_PENDING)
        self.assertEqual(order.payment_status, Order.PAYMENT_PENDING)
        self.assertEqual(order.subtotal, Decimal("160.00"))
        self.assertEqual(order.discount_total, Decimal("40.00"))
        self.assertEqual(order.shipping_fee, Decimal("9.99"))
        self.assertEqual(order.total, Decimal("169.99"))
        self.assertEqual(order.notes, "Leave with the guard.")
        self.assertEqual(order.items.count(), 1)
        item = order.items.get()
        self.assertEqual(item.quantity, 2)
        self.assertEqual(item.unit_price, Decimal("80.00"))
        self.assertEqual(item.line_total, Decimal("160.00"))

        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 3)
        self.assertEqual(self.product.sold_count, 2)
        history = InventoryHistory.objects.get(order=order)
        self.assertEqual(history.quantity_change, -2)
        self.assertEqual(history.previous_stock, 5)
        self.assertEqual(history.new_stock, 3)
        self.assertEqual(Payment.objects.get(order=order).status, Payment.STATUS_PENDING)
        self.assertEqual(Cart.objects.get(user=self.user).items.count(), 0)

    def test_free_shipping_threshold_is_applied(self):
        expensive = make_product(name="Expensive Laptop", sku="ORDER-2", price="600.00", stock=2)
        add_to_cart(self.user, expensive, 1)
        response = self.place_order()
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(Order.objects.get().shipping_fee, Decimal("0.00"))

    def test_saved_address_is_used_when_address_id_is_supplied(self):
        from core.testing import make_address

        address = make_address(self.user, city="Pokhara")
        add_to_cart(self.user, self.product, 1)
        response = self.client.post(
            "/api/orders/create/", {"address_id": address.id, "payment_method": "cod"}, format="json"
        )
        self.assertEqual(response.status_code, 201, response.data)
        order = Order.objects.get()
        self.assertEqual(order.city, "Pokhara")
        self.assertEqual(order.email, "buyer@example.com")

    def test_insufficient_stock_creates_no_order_and_keeps_cart(self):
        add_to_cart(self.user, self.product, 5)
        self.product.stock = 3
        self.product.save(update_fields=["stock"])
        response = self.place_order()

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data["code"], "insufficient_stock")
        self.assertEqual(Order.objects.count(), 0)
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 3)
        self.assertEqual(Cart.objects.get(user=self.user).items.count(), 1)

    def test_inactive_product_cannot_be_ordered(self):
        add_to_cart(self.user, self.product, 1)
        self.product.is_active = False
        self.product.save(update_fields=["is_active"])
        response = self.place_order()
        self.assertEqual(response.status_code, 400)
        self.assertEqual(Order.objects.count(), 0)

    def test_empty_cart_cannot_be_checked_out(self):
        response = self.place_order()
        self.assertEqual(response.status_code, 400)
        self.assertIn("empty", str(response.data).lower())

    @override_settings(
        ESEWA_ENABLED=True,
        ESEWA_MODE="sandbox",
        ESEWA_PRODUCT_CODE="EPAYTEST",
        ESEWA_SECRET_KEY="8gBm/:&EnhH.1/q",
        ESEWA_FORM_URL="https://rc-epay.esewa.com.np/api/epay/main/v2/form",
        ESEWA_USD_TO_NPR_RATE="138.00",
        SITE_URL="http://testserver",
    )
    def test_card_payment_creates_esewa_order_and_signed_form(self):
        add_to_cart(self.user, self.product, 1)
        response = self.place_order(payment_method="card")
        self.assertEqual(response.status_code, 201, response.data)
        order = Order.objects.get()
        self.assertEqual(order.payment_method, "card")
        payment = Payment.objects.get(order=order)
        self.assertEqual(payment.method, "card")
        self.assertEqual(payment.status, Payment.STATUS_PENDING)
        form = response.data["payment_gateway"]
        self.assertEqual(form["gateway"], "esewa")
        self.assertEqual(form["currency"], "NPR")
        self.assertEqual(form["amount"], "12418.62")
        self.assertEqual(form["fields"]["transaction_uuid"], order.number)
        self.assertEqual(form["fields"]["product_code"], "EPAYTEST")
        self.assertTrue(form["fields"]["signature"])
        self.assertEqual(
            form["fields"]["success_url"],
            f"http://testserver/api/payments/esewa/success/{order.number}/",
        )

    @override_settings(ESEWA_ENABLED=False)
    def test_card_payment_returns_gateway_not_configured_when_disabled(self):
        add_to_cart(self.user, self.product, 1)
        response = self.place_order(payment_method="card")
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.data["code"], "gateway_not_configured")
        self.assertEqual(Order.objects.count(), 0)

    def test_bank_transfer_order_records_pending_payment(self):
        add_to_cart(self.user, self.product, 1)
        response = self.place_order(payment_method="bank_transfer")
        self.assertEqual(response.status_code, 201, response.data)
        order = Order.objects.get()
        self.assertEqual(order.payment_method, "bank_transfer")
        self.assertEqual(Payment.objects.get(order=order).method, "bank_transfer")

    def test_unverified_user_cannot_create_order(self):
        unverified = make_user(email="pending@example.com", verified=False)
        add_to_cart(unverified, self.product, 1)
        self.client.force_authenticate(unverified)
        response = self.place_order()
        self.assertIn(response.status_code, (401, 403))
        self.assertEqual(Order.objects.count(), 0)


class OrderTrackingTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.user = make_user(email="buyer@example.com")
        self.other = make_user(email="other@example.com")
        self.product = make_product(name="Tracked Laptop", sku="TRACK-1", price="250.00", stock=10)

    def create_order(self, user=None):
        user = user or self.user
        add_to_cart(user, self.product, 2)
        self.client.force_authenticate(user)
        response = self.client.post(
            "/api/orders/create/", {**ADDRESS, "payment_method": "cod"}, format="json"
        )
        self.assertEqual(response.status_code, 201, response.data)
        return Order.objects.latest("created_at")

    def test_customer_order_list_and_detail_are_scoped_to_owner(self):
        order = self.create_order()
        listing = self.client.get("/api/orders/")
        self.assertEqual(listing.status_code, 200)
        self.assertEqual(listing.data["count"], 1)
        self.assertEqual(listing.data["results"][0]["number"], order.number)

        detail = self.client.get(f"/api/orders/{order.number}/")
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(detail.data["number"], order.number)
        self.assertEqual(len(detail.data["items"]), 1)
        self.assertEqual(detail.data["items"][0]["quantity"], 2)

        self.client.force_authenticate(self.other)
        self.assertEqual(self.client.get(f"/api/orders/{order.number}/").status_code, 404)
        self.assertEqual(self.client.get(f"/api/orders/{order.number}/cancel/").status_code, 405)
        self.assertEqual(self.client.post(f"/api/orders/{order.number}/cancel/").status_code, 404)

    def test_customer_can_cancel_pending_order_and_stock_is_restored(self):
        order = self.create_order()
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 8)

        response = self.client.post(f"/api/orders/{order.number}/cancel/")
        self.assertEqual(response.status_code, 200, response.data)
        order.refresh_from_db()
        self.product.refresh_from_db()
        self.assertEqual(order.status, Order.STATUS_CANCELLED)
        self.assertEqual(order.payment_status, Order.PAYMENT_CANCELLED)
        self.assertEqual(self.product.stock, 10)
        self.assertEqual(self.product.sold_count, 0)
        payment = Payment.objects.get(order=order)
        self.assertEqual(payment.status, Payment.STATUS_CANCELLED)
        restore = InventoryHistory.objects.filter(
            order=order, quantity_change=2, reason__icontains="cancelled"
        ).get()
        self.assertEqual(restore.new_stock, 10)

        second = self.client.post(f"/api/orders/{order.number}/cancel/")
        self.assertEqual(second.status_code, 400)
        self.assertEqual(second.data["code"], "cancel_not_allowed")
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 10)

    def test_paid_order_cannot_be_cancelled_by_customer(self):
        order = self.create_order()
        order.payment_status = Order.PAYMENT_PAID
        order.save(update_fields=["payment_status"])
        response = self.client.post(f"/api/orders/{order.number}/cancel/")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data["code"], "paid_order")
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 8)

    def test_delivered_order_cannot_be_cancelled(self):
        order = self.create_order()
        order.status = Order.STATUS_DELIVERED
        order.save(update_fields=["status"])
        response = self.client.post(f"/api/orders/{order.number}/cancel/")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data["code"], "cancel_not_allowed")
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 8)
