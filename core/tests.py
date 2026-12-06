from decimal import Decimal

from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from core.models import Announcement, Banner, ContactMessage
from core.testing import make_admin, make_brand, make_category, make_product, make_user
from products.models import Review


class PublicContentAPITests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.category = make_category(name="Laptops", slug="laptops")
        self.brand = make_brand(name="Volt", slug="volt")
        self.active = make_product(
            name="Active Laptop", sku="HOME-1", category=self.category, brand=self.brand,
            price="1500.00", discount_price="1200.00", stock=3, is_featured=True,
        )
        self.inactive = make_product(
            name="Inactive Laptop", sku="HOME-2", category=self.category, brand=self.brand,
            price="900.00", stock=0, is_active=False,
        )
        self.reviewer = make_user(email="reviewer@example.com")
        Review.objects.create(
            product=self.active, user=self.reviewer, rating=5, title="Great",
            comment="Excellent laptop for the price.", is_approved=True,
        )
        Review.objects.create(
            product=self.active, user=make_user(email="pending@example.com"), rating=1,
            title="Hidden", comment="This one is awaiting moderation.", is_approved=False,
        )
        Banner.objects.create(title="Hero banner", subtitle="Shop the latest", placement="hero")
        Banner.objects.create(title="Promo strip", subtitle="Deals", placement="promo")
        Banner.objects.create(title="Inactive hero", placement="hero", is_active=False)
        Announcement.objects.create(message="Live announcement")
        Announcement.objects.create(message="Future announcement", starts_at=timezone.now() + timezone.timedelta(days=1))
        Announcement.objects.create(message="Inactive announcement", is_active=False)

    def test_home_aggregate_contains_only_public_data(self):
        response = self.client.get("/api/home/")
        self.assertEqual(response.status_code, 200)
        data = response.data
        self.assertEqual(len(data["banners"]), 1)
        self.assertEqual(data["banners"][0]["title"], "Hero banner")
        self.assertEqual(len(data["promos"]), 1)
        self.assertEqual(data["announcements"][0]["message"], "Live announcement")
        self.assertEqual(data["stats"]["products"], 1)
        self.assertEqual([item["name"] for item in data["featured"]], ["Active Laptop"])
        self.assertEqual([item["name"] for item in data["discounted"]], ["Active Laptop"])
        self.assertEqual(len(data["reviews"]), 1)
        self.assertEqual(data["reviews"][0]["rating"], 5)
        self.assertEqual(data["reviews"][0]["title"], "Great")
        self.assertNotIn("Inactive Laptop", str(data))
        self.assertNotIn("Future announcement", str(data["announcements"]))

    def test_chrome_payload_returns_live_navigation_data(self):
        response = self.client.get("/api/chrome/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["categories"][0]["slug"], "laptops")
        self.assertEqual([a["message"] for a in response.data["announcements"]], ["Live announcement"])

    def test_site_config_exposes_public_values_only(self):
        response = self.client.get("/api/config/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["site_name"], "VoltEdge")
        self.assertEqual(response.data["currency"], "USD")
        self.assertNotIn("EMAIL_HOST_PASSWORD", response.data)
        self.assertNotIn("SECRET_KEY", response.data)


class ContactMessageAPITests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()

    def test_contact_message_is_created_with_new_status(self):
        response = self.client.post(
            "/api/contact/",
            {
                "name": "Nisha Rai",
                "email": "nisha@example.com",
                "phone": "+977 9812345678",
                "subject": "Laptop compatibility",
                "message": "Will the new dock work with my ThinkPad?",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.data)
        message = ContactMessage.objects.get()
        self.assertEqual(message.name, "Nisha Rai")
        self.assertEqual(message.status, ContactMessage.STATUS_NEW)
        self.assertEqual(message.admin_reply, "")
        self.assertEqual(response.data["status"], ContactMessage.STATUS_NEW)

    def test_contact_requires_valid_email_and_message(self):
        response = self.client.post(
            "/api/contact/", {"name": "Test", "email": "not-an-email", "subject": "Hi", "message": "Short"}, format="json"
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("email", response.data)
        self.assertEqual(ContactMessage.objects.count(), 0)

    def test_newsletter_subscription_is_stored_as_contact_message(self):
        response = self.client.post(
            "/api/contact/",
            {
                "name": "Newsletter subscriber",
                "email": "subscriber@example.com",
                "subject": "Newsletter subscription",
                "message": "Please add subscriber@example.com to the VoltEdge newsletter.",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.data)
        self.assertTrue(ContactMessage.objects.filter(subject="Newsletter subscription").exists())

    def test_submission_cannot_set_admin_fields(self):
        response = self.client.post(
            "/api/contact/",
            {
                "name": "Nisha Rai",
                "email": "nisha@example.com",
                "subject": "Test",
                "message": "This should not be able to fake a status.",
                "status": "replied",
                "admin_reply": "A fake admin reply",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.data)
        message = ContactMessage.objects.get()
        self.assertEqual(message.status, ContactMessage.STATUS_NEW)
        self.assertEqual(message.admin_reply, "")


class PageShellAndSecurityTests(TestCase):
    def setUp(self):
        cache.clear()
        self.customer = make_user(email="customer@example.com")
        self.admin = make_admin(email="admin@example.com")
        self.category = make_category(name="Laptops", slug="laptops")
        self.brand = make_brand(name="Volt", slug="volt")
        self.product = make_product(
            name="Page Laptop", sku="PAGE-1", category=self.category, brand=self.brand
        )

    def test_public_page_shells_render(self):
        for url in [
            "/",
            "/products/",
            f"/products/{self.product.slug}/",
            "/categories/",
            "/brands/",
            "/about/",
            "/contact/",
            "/login/",
            "/register/",
            "/verify-otp/",
            "/admin-panel/login/",
        ]:
            response = self.client.get(url)
            self.assertEqual(response.status_code, 200, url)
            self.assertContains(response, "VoltEdge", status_code=200)

    def test_protected_page_shells_redirect_anonymous_users(self):
        response = self.client.get("/dashboard/")
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login/", response["Location"])

        for url in ["/cart/", "/checkout/"]:
            response = self.client.get(url)
            self.assertEqual(response.status_code, 302)
            self.assertIn("/login/", response["Location"])

        response = self.client.get("/admin-panel/")
        self.assertEqual(response.status_code, 302)
        self.assertIn("/admin-panel/login/", response["Location"])

    def test_authenticated_pages_render(self):
        self.client.force_login(self.customer)
        self.assertEqual(self.client.get("/dashboard/").status_code, 200)
        self.client.force_login(self.admin)
        for url in ["/admin-panel/", "/admin-panel/products/", "/admin-panel/orders/", "/admin-panel/users/"]:
            self.assertEqual(self.client.get(url).status_code, 200, url)

    def test_security_headers_are_present(self):
        response = self.client.get("/")
        self.assertEqual(response["X-Frame-Options"], "DENY")
        self.assertEqual(response["X-Content-Type-Options"], "nosniff")
        self.assertIn("default-src 'self'", response["Content-Security-Policy"])
        self.assertIn("script-src 'self'", response["Content-Security-Policy"])
        self.assertNotIn("'unsafe-eval'", response["Content-Security-Policy"])
        self.assertEqual(response["Referrer-Policy"], "same-origin")

    def test_custom_404_page_renders(self):
        response = self.client.get("/this-page-does-not-exist/")
        self.assertEqual(response.status_code, 404)
        self.assertContains(response, "VoltEdge", status_code=404)
