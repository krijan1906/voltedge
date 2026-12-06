from rest_framework import serializers

from authentication.models import User
from core.models import ContactMessage
from orders.models import InventoryHistory, Order
from orders.serializers import OrderDetailSerializer
from products.models import Product


class AdminUserSerializer(serializers.ModelSerializer):
    phone = serializers.CharField(source="profile.phone", read_only=True)
    city = serializers.CharField(source="profile.city", read_only=True)
    country = serializers.CharField(source="profile.country", read_only=True)
    is_blocked = serializers.BooleanField(source="profile.is_blocked", read_only=True)
    blocked_reason = serializers.CharField(source="profile.blocked_reason", read_only=True)
    avatar_url = serializers.SerializerMethodField()
    order_count = serializers.IntegerField(read_only=True, default=0)
    total_spent = serializers.SerializerMethodField()
    full_name = serializers.CharField(read_only=True)

    class Meta:
        model = User
        fields = [
            "id", "first_name", "last_name", "full_name", "email", "phone", "city", "country",
            "is_active", "is_staff", "is_superuser", "is_email_verified", "is_blocked",
            "blocked_reason", "avatar_url", "date_joined", "last_login", "order_count", "total_spent",
        ]

    def get_avatar_url(self, obj):
        profile = getattr(obj, "profile", None)
        if not profile or not profile.avatar:
            return None
        request = self.context.get("request")
        return request.build_absolute_uri(profile.avatar.url) if request else profile.avatar.url

    def get_total_spent(self, obj):
        value = getattr(obj, "total_spent", None)
        return float(value or 0)


class AdminOrderListSerializer(serializers.ModelSerializer):
    status_label = serializers.CharField(read_only=True)
    total = serializers.DecimalField(max_digits=12, decimal_places=2, coerce_to_string=False, read_only=True)
    total_items = serializers.IntegerField(read_only=True)
    customer = serializers.CharField(source="full_name", read_only=True)

    class Meta:
        model = Order
        fields = [
            "id", "number", "customer", "email", "phone", "status", "status_label",
            "payment_status", "payment_method", "total", "total_items", "created_at",
        ]


class AdminOrderDetailSerializer(OrderDetailSerializer):
    admin_note = serializers.CharField(read_only=True)
    user_id = serializers.IntegerField(read_only=True)

    class Meta(OrderDetailSerializer.Meta):
        fields = OrderDetailSerializer.Meta.fields + ["admin_note", "user_id"]


class InventoryProductSerializer(serializers.ModelSerializer):
    category = serializers.CharField(source="category.name", read_only=True)
    brand = serializers.CharField(source="brand.name", read_only=True)
    stock_status = serializers.CharField(read_only=True)
    stock_value = serializers.SerializerMethodField()
    price = serializers.DecimalField(max_digits=12, decimal_places=2, coerce_to_string=False, read_only=True)

    class Meta:
        model = Product
        fields = [
            "id", "name", "sku", "category", "brand", "price", "stock",
            "low_stock_threshold", "stock_status", "stock_value", "is_active",
        ]

    def get_stock_value(self, obj):
        return float(obj.price * obj.stock)


class InventoryHistorySerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source="product.name", read_only=True)
    sku = serializers.CharField(source="product.sku", read_only=True)
    order_number = serializers.CharField(source="order.number", read_only=True)
    created_by_email = serializers.CharField(source="created_by.email", read_only=True)

    class Meta:
        model = InventoryHistory
        fields = [
            "id", "product", "product_name", "sku", "order_number", "quantity_change",
            "previous_stock", "new_stock", "reason", "created_by_email", "created_at",
        ]


class AdminContactMessageSerializer(serializers.ModelSerializer):
    class Meta:
        model = ContactMessage
        fields = ["id", "name", "email", "phone", "subject", "message", "status", "admin_reply", "created_at", "updated_at"]
        read_only_fields = ["id", "name", "email", "phone", "subject", "message", "created_at", "updated_at"]


class StockAdjustSerializer(serializers.Serializer):
    product_id = serializers.IntegerField()
    quantity_change = serializers.IntegerField()
    reason = serializers.CharField(max_length=180, default="Manual adjustment")

    def validate_quantity_change(self, value):
        if value == 0:
            raise serializers.ValidationError("Enter a non-zero stock change.")
        return value
