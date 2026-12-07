import logging

from django.db import transaction
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.views.decorators.http import require_GET
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from core.exceptions import PaymentGatewayUnavailable
from core.permissions import IsVerifiedUser
from orders.models import PAYMENT_CARD, PAYMENT_METHOD_CHOICES, Order
from payments import esewa
from payments.esewa import EsewaError
from payments.models import Payment
from payments.serializers import PaymentSerializer


logger = logging.getLogger("voltedge")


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
        if method == PAYMENT_CARD and not esewa.is_configured():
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


class GatewayInfoView(APIView):
    """Public gateway availability and display information, with no secrets."""

    permission_classes = [AllowAny]

    def get(self, request):
        return Response(esewa.gateway_info())


class EsewaInitiateView(APIView):
    """Build the signed eSewa form for a verified customer's pending order."""

    permission_classes = [IsVerifiedUser]

    def post(self, request, order_number):
        if not esewa.is_configured():
            raise PaymentGatewayUnavailable()
        order = get_object_or_404(Order, number=order_number, user=request.user)
        if order.payment_status == Order.PAYMENT_PAID:
            return Response(
                {"detail": "This order is already paid.", "code": "already_paid"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if order.status == Order.STATUS_CANCELLED:
            return Response(
                {"detail": "This order was cancelled and cannot be paid online.", "code": "order_cancelled"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if order.status not in {Order.STATUS_PENDING, Order.STATUS_CONFIRMED}:
            return Response(
                {"detail": "Payment cannot be started at this stage.", "code": "order_locked"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if order.payment_method != PAYMENT_CARD:
            return Response(
                {"detail": "Select eSewa as the payment method first.", "code": "esewa_not_selected"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        payment = order.payments.first()
        if not payment:
            payment = Payment.objects.create(order=order, amount=order.total, method=PAYMENT_CARD)
        if payment.status == Payment.STATUS_PAID:
            return Response(
                {"detail": "This order is already paid.", "code": "already_paid"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if payment.status in {Payment.STATUS_REFUNDED}:
            return Response(
                {"detail": "This payment was refunded and cannot be restarted.", "code": "payment_refunded"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        payment.method = PAYMENT_CARD
        payment.status = Payment.STATUS_PENDING
        payment.save(update_fields=["method", "status", "updated_at"])
        if order.payment_status == Order.PAYMENT_FAILED:
            order.payment_status = Order.PAYMENT_PENDING
            order.save(update_fields=["payment_status", "updated_at"])
        try:
            form = esewa.build_payment_form(order)
        except EsewaError as exc:
            logger.warning("eSewa form could not be built for order %s: %s", order.number, exc)
            raise PaymentGatewayUnavailable()
        return Response(
            {
                "detail": "Redirecting you to eSewa to complete the payment.",
                "payment_gateway": form,
            }
        )


@require_GET
def esewa_success(request, order_number):
    """Verify eSewa's signed success callback and mark the payment paid."""
    order = Order.objects.filter(number=order_number).first()
    if not order:
        return redirect("/")
    try:
        payload = esewa.decode_callback(request.GET.get("data", ""))
        esewa.verify_for_order(payload, order)
        with transaction.atomic():
            locked_order = Order.objects.select_for_update().get(pk=order.pk)
            payment = locked_order.payments.select_for_update().first()
            if not payment or payment.method != PAYMENT_CARD:
                raise EsewaError("Payment record does not match this order.")
            if locked_order.status == Order.STATUS_CANCELLED:
                raise EsewaError("This order was cancelled.")
            if payment.status in {Payment.STATUS_REFUNDED, Payment.STATUS_CANCELLED}:
                raise EsewaError("This payment can no longer be settled.")
            if payment.status != Payment.STATUS_PAID:
                reference = str(payload.get("transaction_code") or "")[:120]
                gateway_reference = str(payload.get("transaction_code") or "")[:180]
                payment.gateway_payload = {"gateway": "esewa", "callback": payload}
                payment.reference = reference
                payment.save(update_fields=["gateway_payload", "reference", "updated_at"])
                payment.mark_paid(reference=reference, gateway_reference=gateway_reference)
                logger.info(
                    "eSewa payment confirmed for order %s (transaction %s)",
                    locked_order.number,
                    gateway_reference,
                )
    except (EsewaError, ValueError) as exc:
        logger.warning("eSewa callback rejected for order %s: %s", order.number, exc)
        return redirect(reverse("client_site:order-success", args=[order.number]) + "?payment=failed")
    return redirect(reverse("client_site:order-success", args=[order.number]) + "?payment=success")


@require_GET
def esewa_failure(request, order_number):
    """Return the customer to their order without trusting failure parameters."""
    order = Order.objects.filter(number=order_number).first()
    if not order:
        return redirect("/")
    return redirect(reverse("client_site:order-success", args=[order.number]) + "?payment=failed")
