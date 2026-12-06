from django.core.cache import cache
from django.test import TestCase
from rest_framework.test import APIClient

from core.testing import make_brand, make_category, make_product, make_user
from products.models import Review


class CatalogAPITests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.laptops = make_category(name="Laptops", slug="laptops")
        self.audio = make_category(name="Audio", slug="audio")
        self.volt = make_brand(name="Volt", slug="volt")
        self.sonic = make_brand(name="Sonic", slug="sonic")
        self.ultra = make_product(
            name="Volt Ultra Laptop", sku="VOLT-ULTRA", category=self.laptops, brand=self.volt,
            price="1200.00", discount_price="999.00", stock=8, is_featured=True,
            short_description="A slim flagship laptop with an OLED display.",
        )
        self.headphones = make_product(
            name="Sonic Studio Headphones", sku="SONIC-STUDIO", category=self.audio, brand=self.sonic,
            price="500.00", discount_price="300.00", stock=15,
        )
        self.inactive = make_product(
            name="Hidden Prototype", sku="HIDDEN-1", category=self.laptops, brand=self.volt,
            price="50.00", stock=1, is_active=False,
        )

    def test_catalog_is_paginated_and_only_returns_active_products(self):
        response = self.client.get("/api/products/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 2)
        names = [item["name"] for item in response.data["results"]]
        self.assertNotIn("Hidden Prototype", names)

    def test_product_search_matches_name_brand_sku_and_description(self):
        for term, expected in [
            ("ultra", "Volt Ultra Laptop"),
            ("sonic", "Sonic Studio Headphones"),
            ("SONIC-STUDIO", "Sonic Studio Headphones"),
            ("OLED display", "Volt Ultra Laptop"),
        ]:
            response = self.client.get("/api/products/", {"search": term})
            self.assertEqual(response.status_code, 200)
            self.assertEqual([item["name"] for item in response.data["results"]], [expected])

    def test_filter_by_category_and_brand(self):
        response = self.client.get("/api/products/", {"category": "laptops"})
        self.assertEqual([item["name"] for item in response.data["results"]], ["Volt Ultra Laptop"])
        response = self.client.get("/api/products/", {"brand": "sonic"})
        self.assertEqual([item["name"] for item in response.data["results"]], ["Sonic Studio Headphones"])

    def test_effective_price_ordering_uses_sale_price(self):
        response = self.client.get("/api/products/", {"ordering": "price_low"})
        prices = [float(item["effective_price"]) for item in response.data["results"]]
        self.assertEqual(prices, [300.0, 999.0])
        response = self.client.get("/api/products/", {"ordering": "price_high"})
        prices = [float(item["effective_price"]) for item in response.data["results"]]
        self.assertEqual(prices, [999.0, 300.0])

    def test_price_range_filters_respect_sale_price(self):
        response = self.client.get("/api/products/", {"min_price": "400", "max_price": "1100"})
        self.assertEqual([item["name"] for item in response.data["results"]], ["Volt Ultra Laptop"])

    def test_featured_and_discounted_filters(self):
        response = self.client.get("/api/products/", {"featured": "1"})
        self.assertEqual([item["name"] for item in response.data["results"]], ["Volt Ultra Laptop"])
        response = self.client.get("/api/products/", {"discounted": "1"})
        self.assertEqual(response.data["count"], 2)

    def test_product_detail_by_slug_and_missing_product_404(self):
        response = self.client.get(f"/api/products/{self.ultra.slug}/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["sku"], "VOLT-ULTRA")
        self.assertEqual(response.data["specifications"], [])
        inactive = self.client.get(f"/api/products/{self.inactive.slug}/")
        self.assertEqual(inactive.status_code, 404)

    def test_categories_and_brands_include_active_product_counts(self):
        response = self.client.get("/api/categories/")
        self.assertEqual(response.status_code, 200)
        categories = {item["slug"]: item["product_count"] for item in response.data["results"]}
        self.assertEqual(categories["laptops"], 1)
        self.assertEqual(categories["audio"], 1)
        response = self.client.get("/api/brands/")
        brands = {item["slug"]: item["product_count"] for item in response.data["results"]}
        self.assertEqual(brands["volt"], 1)

    def test_review_submission_requires_verified_account(self):
        payload = {"rating": 5, "title": "Superb", "comment": "The display is excellent."}
        response = self.client.post(f"/api/products/{self.ultra.slug}/reviews/", payload, format="json")
        self.assertEqual(response.status_code, 403)

    def test_review_is_moderated_before_publication(self):
        user = make_user(email="reviewer@example.com")
        self.client.force_authenticate(user)
        payload = {"rating": 5, "title": "Superb", "comment": "The display is excellent."}
        response = self.client.post(f"/api/products/{self.ultra.slug}/reviews/", payload, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        self.assertFalse(response.data["review"]["is_approved"])
        self.assertEqual(self.client.get(f"/api/products/{self.ultra.slug}/reviews/").data, [])

        review = Review.objects.get()
        review.is_approved = True
        review.save(update_fields=["is_approved"])
        public = self.client.get(f"/api/products/{self.ultra.slug}/reviews/")
        self.assertEqual(len(public.data), 1)
        self.assertEqual(public.data[0]["rating"], 5)

        duplicate = self.client.post(f"/api/products/{self.ultra.slug}/reviews/", payload, format="json")
        self.assertEqual(duplicate.status_code, 400)
        self.assertEqual(duplicate.data["code"], "review_exists")
