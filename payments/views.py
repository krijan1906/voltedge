from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from core.exceptions import PaymentGatewayUnavailable
from core.permissions import IsVerifiedUser
from orders.models import PAYMENT_CARD, PAYMENT_METHOD_CHOICES, Order
from payments.models import Payment
from payments.serializers import PaymentSerializer


class OrderPaymentView(APIView):
    permission_classes = [IsVerifiedUser]

    def get(self, request, order_number):
        order = get_object_or_404(Order, number=order_number, user=request.user)
        payment = order.payments.first()
        if not payment:
            return Response({"detail": "No payment record for this order."}, status=status.HTTP_404_NOT_FOUND)
        return Response(PaymentSerializer(payment).data)


class SelectPaymentMethodView(APIView):
    """Change payment method before settlement. This never marks an order paid."""

    permission_classes = [IsVerifiedUser]

    def post(self, request, order_number):
        order = get_object_or_404(Order, number=order_number, user=request.user)
        method = request.data.get("method", "")
        if method not in dict(PAYMENT_METHOD_CHOICES):
            return Response({"detail": "Choose a valid payment method."}, status=status.HTTP_400_BAD_REQUEST)
        if method == PAYMENT_CARD:
            raise PaymentGatewayUnavailable()
        if order.status not in {Order.STATUS_PENDING, Order.STATUS_CONFIRMED}:
            return Response(
                {"detail": "Payment method cannot be changed at this stage.", "code": "order_locked"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        payment = order.payments.first()
        if not payment:
            payment = Payment.objects.create(order=order, amount=order.total, method=method)
        if payment.status == Payment.STATUS_PAID:
            return Response({"detail": "This order is already paid."}, status=status.HTTP_400_BAD_REQUEST)
        payment.method = method
        payment.save(update_fields=["method", "updated_at"])
        Order.objects.filter(pk=order.pk).update(payment_method=method)
        return Response(
            {"detail": "Payment method updated. The order is not paid until settlement is verified.",
             "payment": PaymentSerializer(payment).data}
        )
