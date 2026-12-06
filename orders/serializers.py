from decimal import Decimal

from rest_framework import serializers

from orders.models import PAYMENT_METHOD_CHOICES, Order, OrderItem


class OrderItemSerializer(serializers.ModelSerializer):
    image_url = serializers.SerializerMethodField()
    unit_price = serializers.DecimalField(max_digits=12, decimal_places=2, coerce_to_string=False, read_only=True)
    line_total = serializers.DecimalField(max_digits=12, decimal_places=2, coerce_to_string=False, read_only=True)
    original_price = serializers.DecimalField(max_digits=12, decimal_places=2, coerce_to_string=False, read_only=True)
    product_slug = serializers.CharField(source="product.slug", read_only=True)

    class Meta:
        model = OrderItem
        fields = ["id", "product", "product_slug", "product_name", "sku", "image_url", "unit_price", "original_price", "quantity", "line_total"]

    def get_image_url(self, obj):
        request = self.context.get("request")
        if not obj.image:
            return None
        url = f"/media/{obj.image}"
        return request.build_absolute_uri(url) if request else url


class OrderListSerializer(serializers.ModelSerializer):
    total = serializers.DecimalField(max_digits=12, decimal_places=2, coerce_to_string=False, read_only=True)
    total_items = serializers.IntegerField(read_only=True)
    status_label = serializers.CharField(read_only=True)
    item_preview = serializers.SerializerMethodField()

    class Meta:
        model = Order
        fields = ["id", "number", "status", "status_label", "payment_status", "total", "total_items", "item_preview", "created_at", "payment_method"]

    def get_item_preview(self, obj):
        items = list(obj.items.all()[:3])
        return [{"name": item.product_name, "quantity": item.quantity} for item in items]


class OrderDetailSerializer(serializers.ModelSerializer):
    items = OrderItemSerializer(many=True, read_only=True)
    payments = serializers.SerializerMethodField()
    total_items = serializers.IntegerField(read_only=True)
    status_label = serializers.CharField(read_only=True)
    can_cancel = serializers.BooleanField(read_only=True)
    subtotal = serializers.DecimalField(max_digits=12, decimal_places=2, coerce_to_string=False, read_only=True)
    discount_total = serializers.DecimalField(max_digits=12, decimal_places=2, coerce_to_string=False, read_only=True)
    shipping_fee = serializers.DecimalField(max_digits=12, decimal_places=2, coerce_to_string=False, read_only=True)
    total = serializers.DecimalField(max_digits=12, decimal_places=2, coerce_to_string=False, read_only=True)

    class Meta:
        model = Order
        fields = [
            "id", "number", "status", "status_label", "payment_status", "payment_method",
            "subtotal", "discount_total", "shipping_fee", "total", "total_items", "can_cancel",
            "email", "full_name", "phone", "address_line1", "address_line2", "city", "state",
            "postal_code", "country", "notes", "tracking_number", "created_at", "updated_at",
            "confirmed_at", "shipped_at", "delivered_at", "cancelled_at", "items", "payments",
        ]

    def get_payments(self, obj):
        from payments.serializers import PaymentSerializer

        return PaymentSerializer(obj.payments.all(), many=True).data


class OrderCreateSerializer(serializers.Serializer):
    address_id = serializers.IntegerField(required=False, allow_null=True)
    full_name = serializers.CharField(max_length=120, required=False, allow_blank=True)
    email = serializers.EmailField(required=False, allow_blank=True)
    phone = serializers.CharField(max_length=30, required=False, allow_blank=True)
    address_line1 = serializers.CharField(max_length=180, required=False, allow_blank=True)
    address_line2 = serializers.CharField(max_length=180, required=False, allow_blank=True)
    city = serializers.CharField(max_length=80, required=False, allow_blank=True)
    state = serializers.CharField(max_length=80, required=False, allow_blank=True)
    postal_code = serializers.CharField(max_length=20, required=False, allow_blank=True)
    country = serializers.CharField(max_length=80, required=False, allow_blank=True, default="Nepal")
    notes = serializers.CharField(max_length=1000, required=False, allow_blank=True)
    payment_method = serializers.ChoiceField(choices=PAYMENT_METHOD_CHOICES, default="cod")

    def validate(self, attrs):
        if not attrs.get("address_id"):
            if not attrs.get("full_name") or not attrs.get("phone") or not attrs.get("address_line1") or not attrs.get("city"):
                raise serializers.ValidationError(
                    {"detail": "Provide a delivery address or choose a saved address."}
                )
        if attrs.get("address_id") and not self.context["request"].user.addresses.filter(pk=attrs["address_id"]).exists():
            raise serializers.ValidationError({"address_id": "Address not found."})
        return attrs
