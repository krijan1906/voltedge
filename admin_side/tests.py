import shutil
import tempfile
from decimal import Decimal
from io import BytesIO
from pathlib import Path

from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from PIL import Image
from rest_framework.test import APIClient

from core.models import Announcement, Banner, ContactMessage
from core.testing import make_admin, make_brand, make_category, make_order, make_product, make_user
from orders.models import InventoryHistory, Order
from payments.models import Payment
from products.models import Product, Review


class AdminPermissionTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.customer = make_user(email="customer@example.com")

    def test_customer_cannot_access_admin_apis(self):
        self.client.force_authenticate(self.customer)
        for url in [
            "/api/admin/dashboard/",
            "/api/admin/products/",
            "/api/admin/users/",
            "/api/admin/orders/",
            "/api/admin/inventory/",
            "/api/admin/inventory/summary/",
            "/api/admin/reviews/",
            "/api/admin/banners/",
            "/api/admin/announcements/",
            "/api/admin/contact-messages/",
        ]:
            self.assertEqual(self.client.get(url).status_code, 403, url)

    def test_anonymous_cannot_access_admin_apis(self):
        self.assertIn(self.client.get("/api/admin/dashboard/").status_code, (401, 403))
        self.assertIn(self.client.get("/api/admin/products/").status_code, (401, 403))


class AdminDashboardTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.admin = make_admin()
        self.client.force_authenticate(self.admin)

    def test_dashboard_returns_kpis_chart_and_recent_activity(self):
        product = make_product(name="Dashboard Laptop", sku="DASH-1", stock=2)
        order = make_order(make_user(email="buyer@example.com"), product=product, quantity=1)
        order.payment_status = Order.PAYMENT_PAID
        order.save(update_fields=["payment_status"])
        order.payments.update(status=Payment.STATUS_PAID)

        response = self.client.get("/api/admin/dashboard/")
        self.assertEqual(response.status_code, 200)
        data = response.data
        self.assertEqual(data["cards"]["total_orders"], 1)
        self.assertEqual(data["cards"]["total_products"], 1)
        self.assertEqual(data["cards"]["total_users"], 1)  # staff accounts are excluded
        self.assertEqual(data["cards"]["total_revenue"], 1200.0)
        self.assertEqual(len(data["sales_chart"]), 7)
        self.assertEqual(data["recent_orders"][0]["number"], order.number)
        self.assertTrue(any(row["label"] == "Pending" for row in data["order_status"]))

    def test_low_and_out_of_stock_counts(self):
        make_product(name="Low Stock", sku="LOW-1", stock=2)
        make_product(name="Gone", sku="GONE-1", stock=0)
        data = self.client.get("/api/admin/dashboard/").data
        self.assertEqual(data["cards"]["low_stock"], 1)
        self.assertEqual(data["cards"]["out_of_stock"], 1)
        self.assertEqual(len(data["low_stock_products"]), 1)
        self.assertEqual(len(data["out_of_stock_products"]), 1)


class AdminCatalogTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.admin = make_admin()
        self.client.force_authenticate(self.admin)
        self.category = make_category(name="Laptops", slug="laptops")
        self.brand = make_brand(name="Volt", slug="volt")

    def create_product(self, **overrides):
        payload = {
            "name": "New Creator Laptop",
            "sku": "NEW-CREATOR",
            "category": self.category.id,
            "brand": self.brand.id,
            "short_description": "A creator-first machine.",
            "description": "Detailed test description with enough content.",
            "price": "1499.00",
            "discount_price": "1299.00",
            "stock": 12,
            "low_stock_threshold": 3,
            "warranty": "24 months",
            "color": "Space Black",
            "is_active": True,
            "is_featured": True,
            "specifications": [
                {"name": "Display", "value": "14-inch OLED"},
                {"name": "Memory", "value": "32GB"},
            ],
            **overrides,
        }
        return self.client.post("/api/admin/products/", payload, format="json")

    def test_product_crud_and_inventory_history(self):
        created = self.create_product()
        self.assertEqual(created.status_code, 201, created.data)
        product = Product.objects.get(sku="NEW-CREATOR")
        self.assertEqual(product.specifications.count(), 2)
        self.assertTrue(product.is_featured)
        history = InventoryHistory.objects.get(product=product, reason="Initial stock")
        self.assertEqual(history.quantity_change, 12)

        updated = self.client.patch(
            f"/api/admin/products/{product.id}/",
            {"stock": 9, "price": "1399.00", "discount_price": "1199.00", "specifications": [{"name": "CPU", "value": "M3 Pro"}]},
            format="json",
        )
        self.assertEqual(updated.status_code, 200, updated.data)
        product.refresh_from_db()
        self.assertEqual(product.stock, 9)
        self.assertEqual(product.specifications.count(), 1)
        change = InventoryHistory.objects.get(product=product, reason="Product edit")
        self.assertEqual(change.quantity_change, -3)
        self.assertEqual(change.previous_stock, 12)
        self.assertEqual(change.new_stock, 9)

        listed = self.client.get("/api/admin/products/", {"search": "creator"})
        self.assertEqual(listed.status_code, 200)
        self.assertEqual(len(listed.data), 1)
        self.assertEqual(listed.data[0]["sku"], "NEW-CREATOR")

        deleted = self.client.delete(f"/api/admin/products/{product.id}/")
        self.assertEqual(deleted.status_code, 204)
        self.assertFalse(Product.objects.filter(pk=product.id).exists())

    def test_product_delete_is_protected_when_order_exists(self):
        product = make_product(name="Sold Laptop", sku="SOLD-1", category=self.category, brand=self.brand)
        make_order(make_user(email="buyer@example.com"), product=product)
        response = self.client.delete(f"/api/admin/products/{product.id}/")
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.data["code"], "product_protected")
        self.assertTrue(Product.objects.filter(pk=product.id).exists())

    def test_product_validation_rejects_discount_above_price(self):
        response = self.create_product(price="100.00", discount_price="120.00")
        self.assertEqual(response.status_code, 400)
        self.assertIn("discount_price", response.data)

    def test_category_crud_and_protected_delete(self):
        created = self.client.post(
            "/api/admin/categories/",
            {"name": "Monitors", "slug": "monitors", "description": "Displays", "display_order": 3},
            format="json",
        )
        self.assertEqual(created.status_code, 201, created.data)
        category = make_category(name="Protected", slug="protected")
        make_product(name="Protected Product", sku="PROT-1", category=category, brand=self.brand)
        protected = self.client.delete(f"/api/admin/categories/{category.id}/")
        self.assertEqual(protected.status_code, 409)
        self.assertEqual(protected.data["code"], "category_protected")

        deleted = self.client.delete(f"/api/admin/categories/{created.data['id']}/")
        self.assertEqual(deleted.status_code, 204)

    def test_brand_crud_and_protected_delete(self):
        created = self.client.post(
            "/api/admin/brands/",
            {"name": "Nova", "slug": "nova", "website": "https://nova.example.com"},
            format="json",
        )
        self.assertEqual(created.status_code, 201, created.data)
        brand = make_brand(name="Protected Brand", slug="protected-brand")
        make_product(name="Brand Product", sku="BRAND-1", category=self.category, brand=brand)
        protected = self.client.delete(f"/api/admin/brands/{brand.id}/")
        self.assertEqual(protected.status_code, 409)
        self.assertEqual(protected.data["code"], "brand_protected")

        deleted = self.client.delete(f"/api/admin/brands/{created.data['id']}/")
        self.assertEqual(deleted.status_code, 204)


class AdminOrderAndPaymentTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.admin = make_admin()
        self.client.force_authenticate(self.admin)
        self.customer = make_user(email="buyer@example.com")
        self.product = make_product(name="Admin Order Laptop", sku="ADM-ORDER", price="300.00", stock=10)
        self.order = make_order(self.customer, product=self.product, quantity=2)
        self.product.stock -= 2
        self.product.save(update_fields=["stock"])

    def test_order_list_detail_and_filters(self):
        listing = self.client.get("/api/admin/orders/")
        self.assertEqual(listing.status_code, 200)
        self.assertEqual(listing.data["count"], 1)
        detail = self.client.get(f"/api/admin/orders/{self.order.id}/")
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(detail.data["number"], self.order.number)
        self.assertEqual(len(detail.data["items"]), 1)

        search = self.client.get("/api/admin/orders/", {"search": self.order.number})
        self.assertEqual(search.data["count"], 1)
        status_filter = self.client.get("/api/admin/orders/", {"status": "cancelled"})
        self.assertEqual(status_filter.data["count"], 0)

    def test_status_transitions_are_enforced_and_tracking_is_saved(self):
        invalid = self.client.patch(f"/api/admin/orders/{self.order.id}/", {"status": "delivered"}, format="json")
        self.assertEqual(invalid.status_code, 400)
        self.assertEqual(invalid.data["code"], "invalid_transition")

        for target in ["confirmed", "processing"]:
            response = self.client.patch(
                f"/api/admin/orders/{self.order.id}/", {"status": target}, format="json"
            )
            self.assertEqual(response.status_code, 200, response.data)
        shipped = self.client.patch(
            f"/api/admin/orders/{self.order.id}/",
            {"status": "shipped", "tracking_number": "TRK-778899", "admin_note": "Handed to courier."},
            format="json",
        )
        self.assertEqual(shipped.status_code, 200, shipped.data)
        delivered = self.client.patch(
            f"/api/admin/orders/{self.order.id}/", {"status": "delivered"}, format="json"
        )
        self.assertEqual(delivered.status_code, 200, delivered.data)
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, Order.STATUS_DELIVERED)
        self.assertEqual(self.order.tracking_number, "TRK-778899")
        self.assertEqual(self.order.admin_note, "Handed to courier.")
        self.assertIsNotNone(self.order.delivered_at)

        after_delivery = self.client.patch(
            f"/api/admin/orders/{self.order.id}/", {"status": "cancelled"}, format="json"
        )
        self.assertEqual(after_delivery.status_code, 400)

    def test_admin_can_verify_payment_and_refund_it(self):
        paid = self.client.patch(
            f"/api/admin/orders/{self.order.id}/",
            {"payment_status": "paid", "reference": "BANK-9281"},
            format="json",
        )
        self.assertEqual(paid.status_code, 200, paid.data)
        self.order.refresh_from_db()
        payment = self.order.payments.get()
        self.assertEqual(self.order.payment_status, Order.PAYMENT_PAID)
        self.assertEqual(payment.status, Payment.STATUS_PAID)
        self.assertEqual(payment.reference, "BANK-9281")

        refunded = self.client.patch(
            f"/api/admin/payments/{payment.id}/",
            {"status": "refunded", "reference": "REF-9281"},
            format="json",
        )
        self.assertEqual(refunded.status_code, 200, refunded.data)
        self.order.refresh_from_db()
        payment.refresh_from_db()
        self.assertEqual(payment.status, Payment.STATUS_REFUNDED)
        self.assertEqual(self.order.payment_status, Order.PAYMENT_REFUNDED)

    def test_admin_cancel_restores_stock(self):
        response = self.client.patch(
            f"/api/admin/orders/{self.order.id}/", {"status": "cancelled"}, format="json"
        )
        self.assertEqual(response.status_code, 200, response.data)
        self.order.refresh_from_db()
        self.product.refresh_from_db()
        self.assertEqual(self.order.status, Order.STATUS_CANCELLED)
        self.assertEqual(self.product.stock, 10)
        self.assertEqual(self.order.payment_status, Order.PAYMENT_CANCELLED)

    def test_invalid_payment_status_is_rejected(self):
        response = self.client.patch(
            f"/api/admin/orders/{self.order.id}/", {"payment_status": "not-real"}, format="json"
        )
        self.assertEqual(response.status_code, 400)


class AdminUsersTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.superuser = make_admin(email="owner@example.com")
        self.staff = make_user(email="staff@example.com", staff=True)
        self.customer = make_user(email="customer@example.com")

    def test_list_search_and_filter_users(self):
        self.client.force_authenticate(self.superuser)
        listing = self.client.get("/api/admin/users/")
        self.assertEqual(listing.status_code, 200)
        self.assertEqual(listing.data["count"], 3)
        search = self.client.get("/api/admin/users/", {"search": "customer@"})
        self.assertEqual(search.data["count"], 1)
        self.assertEqual(search.data["results"][0]["email"], "customer@example.com")

    def test_block_unblock_deactivate_and_activate(self):
        self.client.force_authenticate(self.superuser)
        blocked = self.client.post(f"/api/admin/users/{self.customer.id}/block/", {"reason": "Fraud"}, format="json")
        self.assertEqual(blocked.status_code, 200)
        self.customer.profile.refresh_from_db()
        self.assertTrue(self.customer.profile.is_blocked)
        self.assertEqual(self.customer.profile.blocked_reason, "Fraud")

        self.client.post(f"/api/admin/users/{self.customer.id}/unblock/")
        self.customer.profile.refresh_from_db()
        self.assertFalse(self.customer.profile.is_blocked)

        self.client.post(f"/api/admin/users/{self.customer.id}/deactivate/")
        self.customer.refresh_from_db()
        self.assertFalse(self.customer.is_active)
        self.client.post(f"/api/admin/users/{self.customer.id}/activate/")
        self.customer.refresh_from_db()
        self.assertTrue(self.customer.is_active)
        self.assertTrue(self.customer.is_email_verified)

    def test_admin_cannot_block_or_deactivate_self(self):
        self.client.force_authenticate(self.superuser)
        self.assertEqual(self.client.post(f"/api/admin/users/{self.superuser.id}/block/").status_code, 400)
        self.assertEqual(self.client.post(f"/api/admin/users/{self.superuser.id}/deactivate/").status_code, 400)

    def test_staff_cannot_delete_accounts_but_superuser_can(self):
        self.client.force_authenticate(self.staff)
        response = self.client.delete(f"/api/admin/users/{self.customer.id}/")
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.data["code"], "superuser_required")

        self.client.force_authenticate(self.superuser)
        self.assertEqual(self.client.delete(f"/api/admin/users/{self.superuser.id}/").status_code, 400)
        deleted = self.client.delete(f"/api/admin/users/{self.customer.id}/")
        self.assertEqual(deleted.status_code, 204)


class AdminInventoryTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.admin = make_admin()
        self.client.force_authenticate(self.admin)
        self.product = make_product(name="Inventory Laptop", sku="INV-1", price="500.00", stock=4)

    def test_inventory_summary_and_filtering(self):
        make_product(name="Empty Product", sku="INV-0", price="100.00", stock=0)
        summary = self.client.get("/api/admin/inventory/summary/")
        self.assertEqual(summary.status_code, 200)
        self.assertEqual(summary.data["total_units"], 4)
        self.assertEqual(summary.data["out_of_stock"], 1)
        self.assertEqual(summary.data["total_products"], 2)

        listing = self.client.get("/api/admin/inventory/")
        self.assertEqual(listing.status_code, 200)
        self.assertEqual(listing.data["count"], 2)
        out = self.client.get("/api/admin/inventory/", {"status": "out"})
        self.assertEqual([row["sku"] for row in out.data["results"]], ["INV-0"])

    def test_adjust_stock_creates_history_and_rejects_negative_stock(self):
        response = self.client.post(
            "/api/admin/inventory/adjust/",
            {"product_id": self.product.id, "quantity_change": 7, "reason": "Shipment received"},
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.data)
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 11)
        history = InventoryHistory.objects.get(product=self.product)
        self.assertEqual(history.quantity_change, 7)
        self.assertEqual(history.previous_stock, 4)
        self.assertEqual(history.new_stock, 11)
        self.assertEqual(history.created_by, self.admin)

        rejected = self.client.post(
            "/api/admin/inventory/adjust/",
            {"product_id": self.product.id, "quantity_change": -99, "reason": "Audit"},
            format="json",
        )
        self.assertEqual(rejected.status_code, 400)
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 11)

        zero = self.client.post(
            "/api/admin/inventory/adjust/",
            {"product_id": self.product.id, "quantity_change": 0, "reason": "Noop"},
            format="json",
        )
        self.assertEqual(zero.status_code, 400)

    def test_history_endpoint_filters_by_product(self):
        self.client.post(
            "/api/admin/inventory/adjust/",
            {"product_id": self.product.id, "quantity_change": 1, "reason": "Count"},
            format="json",
        )
        other = make_product(name="Other Product", sku="INV-2", stock=1)
        self.client.post(
            "/api/admin/inventory/adjust/",
            {"product_id": other.id, "quantity_change": 1, "reason": "Count"},
            format="json",
        )
        filtered = self.client.get("/api/admin/inventory/history/", {"product": self.product.id})
        self.assertEqual(filtered.status_code, 200)
        self.assertEqual(filtered.data["count"], 1)
        self.assertEqual(filtered.data["results"][0]["sku"], "INV-1")


class AdminContentTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.admin = make_admin()
        self.client.force_authenticate(self.admin)
        self.customer = make_user(email="reviewer@example.com")

    def test_review_moderation_recalculates_rating(self):
        product = make_product(name="Reviewed Laptop", sku="REV-1")
        review = Review.objects.create(
            product=product,
            user=self.customer,
            rating=4,
            title="Solid",
            comment="A solid machine for the price.",
            is_approved=False,
        )
        pending = self.client.get("/api/admin/reviews/", {"is_approved": "0"})
        self.assertEqual(pending.data["count"], 1)
        approved = self.client.patch(
            f"/api/admin/reviews/{review.id}/", {"is_approved": True}, format="json"
        )
        self.assertEqual(approved.status_code, 200, approved.data)
        review.refresh_from_db()
        product.refresh_from_db()
        self.assertTrue(review.is_approved)
        self.assertEqual(product.review_count, 1)
        self.assertEqual(float(product.rating_cache), 4.0)

    def test_banners_and_announcements_crud(self):
        banner = self.client.post(
            "/api/admin/banners/",
            {
                "title": "New year sale",
                "subtitle": "Up to 30% off",
                "eyebrow": "Limited",
                "cta_text": "Shop now",
                "cta_url": "/products/",
                "placement": "hero",
                "accent": "#2563eb",
                "is_active": True,
                "display_order": 1,
            },
            format="json",
        )
        self.assertEqual(banner.status_code, 201, banner.data)
        self.assertTrue(Banner.objects.filter(pk=banner.data["id"]).exists())

        announcement = self.client.post(
            "/api/admin/announcements/",
            {"message": "Free delivery this week", "link_text": "Shop", "link_url": "/products/"},
            format="json",
        )
        self.assertEqual(announcement.status_code, 201, announcement.data)
        self.assertTrue(Announcement.objects.filter(pk=announcement.data["id"]).exists())

        deleted = self.client.delete(f"/api/admin/banners/{banner.data['id']}/")
        self.assertEqual(deleted.status_code, 204)

    def test_contact_message_status_and_reply_are_managed(self):
        message = ContactMessage.objects.create(
            name="Visitor", email="visitor@example.com", subject="Help", message="Need buying advice."
        )
        listing = self.client.get("/api/admin/contact-messages/", {"status": "new"})
        self.assertEqual(listing.data["count"], 1)
        response = self.client.patch(
            f"/api/admin/contact-messages/{message.id}/",
            {"status": "replied", "admin_reply": "We replied by email."},
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.data)
        message.refresh_from_db()
        self.assertEqual(message.status, ContactMessage.STATUS_REPLIED)
        self.assertEqual(message.admin_reply, "We replied by email.")


class AdminImageUploadTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.admin = make_admin()
        self.client.force_authenticate(self.admin)
        self.category = make_category(name="Uploads", slug="uploads")
        self.brand = make_brand(name="UploadBrand", slug="uploadbrand")
        self.product = make_product(
            name="Upload Laptop", sku="UP-1", category=self.category, brand=self.brand
        )
        self.media_root = Path(tempfile.mkdtemp(prefix="voltedge-test-media-"))
        self.override = override_settings(MEDIA_ROOT=str(self.media_root))
        self.override.enable()

    def tearDown(self):
        self.override.disable()
        shutil.rmtree(self.media_root, ignore_errors=True)

    def make_png(self):
        buffer = BytesIO()
        Image.new("RGB", (4, 4), "blue").save(buffer, "PNG")
        return SimpleUploadedFile("gallery.png", buffer.getvalue(), content_type="image/png")

    def test_valid_image_upload_and_primary_switch(self):
        first = self.client.post(
            f"/api/admin/products/{self.product.id}/images/",
            {"image": self.make_png(), "is_primary": "true", "alt_text": "Gallery view"},
            format="multipart",
        )
        self.assertEqual(first.status_code, 201, first.data)
        second = self.client.post(
            f"/api/admin/products/{self.product.id}/images/",
            {"image": self.make_png()},
            format="multipart",
        )
        self.assertEqual(second.status_code, 201, second.data)
        self.assertEqual(self.product.images.count(), 2)
        self.assertTrue(self.product.images.get(pk=first.data["id"]).is_primary)

        switch = self.client.post(
            f"/api/admin/products/{self.product.id}/images/{second.data['id']}/primary/"
        )
        self.assertEqual(switch.status_code, 200)
        self.assertFalse(self.product.images.get(pk=first.data["id"]).is_primary)
        self.assertTrue(self.product.images.get(pk=second.data["id"]).is_primary)

        deleted = self.client.delete(
            f"/api/admin/products/{self.product.id}/images/{first.data['id']}/"
        )
        self.assertEqual(deleted.status_code, 204)
        self.assertEqual(self.product.images.count(), 1)

    def test_svg_disguised_and_invalid_image_are_rejected(self):
        svg = SimpleUploadedFile(
            "payload.svg",
            b"<svg xmlns='http://www.w3.org/2000/svg'><script>alert(1)</script></svg>",
            content_type="image/svg+xml",
        )
        response = self.client.post(
            f"/api/admin/products/{self.product.id}/images/", {"image": svg}, format="multipart"
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("Unsupported image type", response.data["detail"])

        fake = SimpleUploadedFile("fake.png", b"not an image", content_type="image/png")
        response = self.client.post(
            f"/api/admin/products/{self.product.id}/images/", {"image": fake}, format="multipart"
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("not a valid image", response.data["detail"])
        self.assertEqual(self.product.images.count(), 0)
