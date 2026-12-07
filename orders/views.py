import logging

from django.shortcuts import get_object_or_404
from rest_framework import generics, status
from rest_framework.response import Response
from rest_framework.views import APIView

from core.exceptions import PaymentGatewayUnavailable
from core.permissions import IsVerifiedUser
from orders.models import PAYMENT_CARD, Order
from orders.serializers import OrderCreateSerializer, OrderDetailSerializer, OrderListSerializer
from orders.services import change_order_status, create_order
from payments import esewa


logger = logging.getLogger("voltedge")


class CreateOrderView(APIView):
    permission_classes = [IsVerifiedUser]

    def post(self, request):
        serializer = OrderCreateSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        if serializer.validated_data["payment_method"] == PAYMENT_CARD and not esewa.is_configured():
            raise PaymentGatewayUnavailable()
        order = create_order(request.user, serializer.validated_data)
        response_data = {
            "detail": "Order placed successfully.",
            "order": OrderDetailSerializer(order, context={"request": request}).data,
            "redirect": f"/order-success/{order.number}/",
        }
        if serializer.validated_data["payment_method"] == PAYMENT_CARD:
            try:
                response_data["payment_gateway"] = esewa.build_payment_form(order)
                response_data["detail"] = "Order placed. Redirecting you to eSewa."
            except esewa.EsewaError as exc:
                # The order and stock transaction succeeded; the customer can
                # retry payment from the order page once configuration is fixed.
                logger.warning("eSewa form could not be built for order %s: %s", order.number, exc)
                response_data["payment_error"] = "The eSewa gateway is temporarily unavailable."
        return Response(response_data, status=status.HTTP_201_CREATED)


class OrderListView(generics.ListAPIView):
    permission_classes = [IsVerifiedUser]
    serializer_class = OrderListSerializer

    def get_queryset(self):
        return Order.objects.filter(user=self.request.user).prefetch_related("items")


class OrderDetailView(APIView):
    permission_classes = [IsVerifiedUser]

    def get(self, request, number):
        order = get_object_or_404(Order.objects.prefetch_related("items", "payments"), number=number, user=request.user)
        return Response(OrderDetailSerializer(order, context={"request": request}).data)


class CancelOrderView(APIView):
    permission_classes = [IsVerifiedUser]

    def post(self, request, number):
        order = get_object_or_404(Order, number=number, user=request.user)
        if order.status not in {Order.STATUS_PENDING, Order.STATUS_CONFIRMED}:
            return Response(
                {"detail": "This order can no longer be cancelled online. Please contact support.", "code": "cancel_not_allowed"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if order.payment_status == Order.PAYMENT_PAID:
            return Response(
                {"detail": "Paid orders must be cancelled through support so a refund can be arranged.", "code": "paid_order"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        change_order_status(order, Order.STATUS_CANCELLED, changed_by=request.user, note="Cancelled by customer")
        order.refresh_from_db()
        return Response({"detail": "Order cancelled and stock restored.", "order": OrderDetailSerializer(order).data})
