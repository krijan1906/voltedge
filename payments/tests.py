import base64
import hashlib
import hmac
import json
from urllib.parse import urlencode

from django.conf import settings
from django.core.cache import cache
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from core.testing import add_to_cart, make_product, make_user
from orders.models import Order
from payments import esewa
from payments.models import Payment


ADDRESS = {
    "full_name": "eSewa Customer",
    "phone": "+977 9801234567",
    "address_line1": "123 Gateway Avenue",
    "address_line2": "",
    "city": "Kathmandu",
    "state": "Bagmati",
    "postal_code": "44600",
    "country": "Nepal",
}

ESEWA_SETTINGS = {
    "ESEWA_ENABLED": True,
    "ESEWA_MODE": "sandbox",
    "ESEWA_PRODUCT_CODE": "EPAYTEST",
    "ESEWA_SECRET_KEY": "8gBm/:&EnhH.1/q",
    "ESEWA_FORM_URL": "https://rc-epay.esewa.com.np/api/epay/main/v2/form",
    "ESEWA_USD_TO_NPR_RATE": "138.00",
    "SITE_URL": "http://testserver",
}


@override_settings(**ESEWA_SETTINGS)
class EsewaGatewayTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.user = make_user(email="esewa@example.com")
        self.other = make_user(email="other-esewa@example.com")
        self.product = make_product(
            name="Gateway Laptop", sku="ESEWA-1", price="100.00", stock=5
        )
        self.client.force_authenticate(self.user)

    def place_card_order(self):
        add_to_cart(self.user, self.product, 1)
        response = self.client.post(
            "/api/orders/create/",
            {**ADDRESS, "payment_method": "card"},
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.data)
        return Order.objects.get(), response

    def callback_data(
        self,
        order,
        total=None,
        status="COMPLETE",
        transaction_uuid=None,
        product_code="EPAYTEST",
        transaction_code="ESEWA-TXN-1",
        signature_override=None,
    ):
        total = total or format(esewa.npr_amount(order.total), ".2f")
        payload = {
            "transaction_code": transaction_code,
            "status": status,
            "total_amount": total,
            "transaction_uuid": transaction_uuid or order.number,
            "product_code": product_code,
            "signed_field_names": (
                "transaction_code,status,total_amount,transaction_uuid,"
                "product_code,signed_field_names"
            ),
        }
        message = ",".join(
            f"{field}={payload.get(field, '')}"
            for field in payload["signed_field_names"].split(",")
        )
        signature = base64.b64encode(
            hmac.new(
                settings.ESEWA_SECRET_KEY.encode("utf-8"),
                message.encode("utf-8"),
                hashlib.sha256,
            ).digest()
        ).decode("ascii")
        payload["signature"] = signature_override or signature
        return base64.b64encode(json.dumps(payload).encode("utf-8")).decode("ascii")

    def success_url(self, order, data):
        return f"/api/payments/esewa/success/{order.number}/?{urlencode({'data': data})}"

    def test_gateway_info_is_public_and_contains_no_secret(self):
        public_client = APIClient()
        response = public_client.get("/api/payments/gateway/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["gateway"], "esewa")
        self.assertTrue(response.data["enabled"])
        self.assertEqual(response.data["currency"], "NPR")
        self.assertNotIn("secret", str(response.data).lower())

    @override_settings(ESEWA_MODE="live")
    def test_live_mode_rejects_public_sandbox_credentials(self):
        self.assertFalse(esewa.is_configured())

    def test_card_order_returns_signed_esewa_form_and_pending_payment(self):
        order, response = self.place_card_order()
        payment = Payment.objects.get(order=order)
        form = response.data["payment_gateway"]

        self.assertEqual(order.payment_method, "card")
        self.assertEqual(payment.method, "card")
        self.assertEqual(payment.status, Payment.STATUS_PENDING)
        self.assertEqual(form["gateway"], "esewa")
        self.assertEqual(form["action"], settings.ESEWA_FORM_URL)
        self.assertEqual(form["amount"], format(esewa.npr_amount(order.total), ".2f"))
        self.assertEqual(form["fields"]["transaction_uuid"], order.number)
        self.assertEqual(form["fields"]["signed_field_names"], "total_amount,transaction_uuid,product_code")
        self.assertTrue(form["fields"]["signature"])
        self.assertTrue(form["fields"]["success_url"].endswith(
            f"/api/payments/esewa/success/{order.number}/"
        ))

    def test_valid_callback_marks_payment_and_order_paid_idempotently(self):
        order, _ = self.place_card_order()
        data = self.callback_data(order)
        response = self.client.get(self.success_url(order, data))
        self.assertEqual(response.status_code, 302)
        self.assertIn("payment=success", response["Location"])

        order.refresh_from_db()
        payment = Payment.objects.get(order=order)
        self.assertEqual(order.payment_status, Order.PAYMENT_PAID)
        self.assertEqual(payment.status, Payment.STATUS_PAID)
        self.assertEqual(payment.gateway_reference, "ESEWA-TXN-1")
        self.assertEqual(payment.reference, "ESEWA-TXN-1")
        paid_at = payment.paid_at

        duplicate = self.client.get(self.success_url(order, data))
        self.assertEqual(duplicate.status_code, 302)
        self.assertIn("payment=success", duplicate["Location"])
        payment.refresh_from_db()
        self.assertEqual(payment.paid_at, paid_at)

    def test_invalid_signature_does_not_mark_paid(self):
        order, _ = self.place_card_order()
        data = self.callback_data(order, signature_override="invalid-signature")
        response = self.client.get(self.success_url(order, data))
        self.assertIn("payment=failed", response["Location"])
        order.refresh_from_db()
        self.assertEqual(order.payment_status, Order.PAYMENT_PENDING)
        self.assertEqual(Payment.objects.get(order=order).status, Payment.STATUS_PENDING)

    def test_amount_mismatch_does_not_mark_paid(self):
        order, _ = self.place_card_order()
        data = self.callback_data(order, total="0.01")
        response = self.client.get(self.success_url(order, data))
        self.assertIn("payment=failed", response["Location"])
        order.refresh_from_db()
        self.assertEqual(order.payment_status, Order.PAYMENT_PENDING)

    def test_wrong_transaction_uuid_does_not_mark_paid(self):
        order, _ = self.place_card_order()
        data = self.callback_data(order, transaction_uuid="VE-OTHER-ORDER")
        response = self.client.get(self.success_url(order, data))
        self.assertIn("payment=failed", response["Location"])
        order.refresh_from_db()
        self.assertEqual(order.payment_status, Order.PAYMENT_PENDING)

    def test_non_complete_status_does_not_mark_paid(self):
        order, _ = self.place_card_order()
        data = self.callback_data(order, status="PENDING")
        response = self.client.get(self.success_url(order, data))
        self.assertIn("payment=failed", response["Location"])
        order.refresh_from_db()
        self.assertEqual(order.payment_status, Order.PAYMENT_PENDING)

    def test_cancelled_order_is_not_marked_paid(self):
        order, _ = self.place_card_order()
        Order.objects.filter(pk=order.pk).update(status=Order.STATUS_CANCELLED)
        data = self.callback_data(order)
        response = self.client.get(self.success_url(order, data))
        self.assertIn("payment=failed", response["Location"])
        order.refresh_from_db()
        self.assertEqual(order.payment_status, Order.PAYMENT_PENDING)
        self.assertEqual(Payment.objects.get(order=order).status, Payment.STATUS_PENDING)

    def test_pending_order_can_retry_esewa_payment(self):
        order, _ = self.place_card_order()
        payment = Payment.objects.get(order=order)
        payment.status = Payment.STATUS_FAILED
        payment.save(update_fields=["status", "updated_at"])

        response = self.client.post(
            f"/api/payments/order/{order.number}/esewa/", {}, format="json"
        )
        self.assertEqual(response.status_code, 200, response.data)
        self.assertIn("payment_gateway", response.data)
        payment.refresh_from_db()
        self.assertEqual(payment.status, Payment.STATUS_PENDING)

    def test_only_owner_can_initiate_esewa_payment(self):
        order, _ = self.place_card_order()
        self.client.force_authenticate(self.other)
        response = self.client.post(
            f"/api/payments/order/{order.number}/esewa/", {}, format="json"
        )
        self.assertEqual(response.status_code, 404)

    def test_payment_instructions_show_the_converted_npr_amount(self):
        order, _ = self.place_card_order()
        payment = Payment.objects.get(order=order)
        expected = format(esewa.npr_amount(order.total), ".2f")
        self.assertIn(f"NPR {expected}", payment.instructions)
