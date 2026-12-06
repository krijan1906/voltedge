from decimal import Decimal

from django.conf import settings
from django.db import models

from core.utils import money, shipping_fee_for
from products.models import Product


class Cart(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="cart")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Cart — {self.user.email}"

    @property
    def subtotal(self):
        return money(sum((item.line_total for item in self.items.select_related("product")), Decimal("0")))

    @property
    def discount_total(self):
        return money(sum((item.discount_total for item in self.items.select_related("product")), Decimal("0")))

    @property
    def shipping_fee(self):
        return shipping_fee_for(self.subtotal)

    @property
    def total(self):
        return money(self.subtotal + self.shipping_fee)

    @property
    def total_items(self):
        return sum(item.quantity for item in self.items.all())


class CartItem(models.Model):
    cart = models.ForeignKey(Cart, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="cart_items")
    quantity = models.PositiveIntegerField(default=1)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["created_at"]
        constraints = [models.UniqueConstraint(fields=["cart", "product"], name="uniq_cart_product")]
        indexes = [models.Index(fields=["cart"])]

    def __str__(self):
        return f"{self.quantity} × {self.product.name}"

    @property
    def unit_price(self):
        return self.product.effective_price

    @property
    def line_total(self):
        return money(self.unit_price * self.quantity)

    @property
    def discount_total(self):
        if self.product.discount_price is None:
            return Decimal("0.00")
        return money((self.product.price - self.product.discount_price) * self.quantity)


class Wishlist(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="wishlist")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Wishlist — {self.user.email}"


class WishlistItem(models.Model):
    wishlist = models.ForeignKey(Wishlist, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="wishlist_items")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [models.UniqueConstraint(fields=["wishlist", "product"], name="uniq_wishlist_product")]

    def __str__(self):
        return f"{self.product.name}"
