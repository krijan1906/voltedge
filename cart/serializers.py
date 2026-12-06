from decimal import Decimal

from rest_framework import serializers

from cart.models import Cart, CartItem, WishlistItem
from products.serializers import ProductCardSerializer


class CartItemSerializer(serializers.ModelSerializer):
    product = ProductCardSerializer(read_only=True)
    unit_price = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True, coerce_to_string=False)
    line_total = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True, coerce_to_string=False)
    stock = serializers.IntegerField(source="product.stock", read_only=True)

    class Meta:
        model = CartItem
        fields = ["id", "product", "quantity", "unit_price", "line_total", "stock", "created_at", "updated_at"]


class CartSerializer(serializers.ModelSerializer):
    items = CartItemSerializer(many=True, read_only=True)
    subtotal = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True, coerce_to_string=False)
    discount_total = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True, coerce_to_string=False)
    shipping_fee = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True, coerce_to_string=False)
    total = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True, coerce_to_string=False)
    total_items = serializers.IntegerField(read_only=True)
    free_shipping_remaining = serializers.SerializerMethodField()

    class Meta:
        model = Cart
        fields = ["id", "items", "subtotal", "discount_total", "shipping_fee", "total", "total_items", "free_shipping_remaining", "updated_at"]

    def get_free_shipping_remaining(self, obj):
        from django.conf import settings
        from core.utils import money
        remaining = Decimal(str(settings.FREE_SHIPPING_THRESHOLD)) - obj.subtotal
        return float(money(remaining)) if remaining > 0 else 0


class WishlistItemSerializer(serializers.ModelSerializer):
    product = ProductCardSerializer(read_only=True)

    class Meta:
        model = WishlistItem
        fields = ["id", "product", "created_at"]
