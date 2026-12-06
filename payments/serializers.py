from rest_framework import serializers

from payments.models import Payment


class PaymentSerializer(serializers.ModelSerializer):
    method_label = serializers.CharField(read_only=True)
    status_label = serializers.CharField(read_only=True)
    instructions = serializers.CharField(read_only=True)
    amount = serializers.DecimalField(max_digits=12, decimal_places=2, coerce_to_string=False, read_only=True)
    order_number = serializers.CharField(source="order.number", read_only=True)

    class Meta:
        model = Payment
        fields = [
            "id", "order_number", "method", "method_label", "status", "status_label",
            "amount", "reference", "instructions", "paid_at", "created_at",
        ]


class PaymentAdminSerializer(serializers.ModelSerializer):
    order_number = serializers.CharField(source="order.number", read_only=True)
    customer_email = serializers.EmailField(source="order.email", read_only=True)
    method_label = serializers.CharField(read_only=True)
    status_label = serializers.CharField(read_only=True)

    class Meta:
        model = Payment
        fields = [
            "id", "order", "order_number", "customer_email", "method", "method_label", "status",
            "status_label", "amount", "reference", "gateway_reference", "paid_at",
            "refunded_at", "created_at",
        ]
        read_only_fields = ["id", "order", "order_number", "customer_email", "amount", "created_at"]
