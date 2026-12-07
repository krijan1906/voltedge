from decimal import Decimal

from django.conf import settings
from django.db import models

from core.models import TimeStampedModel
from orders.models import PAYMENT_METHOD_CHOICES


class Payment(TimeStampedModel):
    STATUS_PENDING = "pending"
    STATUS_PAID = "paid"
    STATUS_FAILED = "failed"
    STATUS_REFUNDED = "refunded"
    STATUS_CANCELLED = "cancelled"
    STATUS_CHOICES = [
        (STATUS_PENDING, "Pending"),
        (STATUS_PAID, "Paid"),
        (STATUS_FAILED, "Failed"),
        (STATUS_REFUNDED, "Refunded"),
        (STATUS_CANCELLED, "Cancelled"),
    ]

    order = models.ForeignKey("orders.Order", on_delete=models.CASCADE, related_name="payments")
    method = models.CharField(max_length=20, choices=PAYMENT_METHOD_CHOICES, default="cod")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_PENDING, db_index=True)
    amount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    reference = models.CharField(max_length=120, blank=True, help_text="Customer or bank reference")
    gateway_reference = models.CharField(max_length=180, blank=True)
    gateway_payload = models.JSONField(default=dict, blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    refunded_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["order", "-created_at"]),
            models.Index(fields=["status", "-created_at"]),
        ]

    def __str__(self):
        return f"Payment {self.pk} — {self.order.number} — {self.status}"

    @property
    def method_label(self):
        return dict(PAYMENT_METHOD_CHOICES).get(self.method, self.method)

    @property
    def status_label(self):
        return dict(self.STATUS_CHOICES).get(self.status, self.status)

    @property
    def instructions(self):
        if self.method == "cod":
            return "Pay in cash when your order is delivered. Please keep the exact amount ready."
        if self.method == "bank_transfer":
            return (
                f"{settings.BANK_TRANSFER_DETAILS}. Add the reference {self.order.number} to the "
                "transfer and contact support. The order is marked paid only after the payment is verified."
            )
        if self.method == "card":
            from payments.esewa import is_configured, npr_amount

            if self.status == self.STATUS_PAID:
                reference = self.gateway_reference or self.reference
                suffix = f" Transaction reference: {reference}." if reference else ""
                return f"Paid through eSewa.{suffix}"
            if not is_configured():
                return "Online eSewa payments are not enabled on this deployment."
            amount = format(npr_amount(self.order.total), ".2f")
            return (
                f"Pay NPR {amount} securely through eSewa. The order is marked paid only "
                "after eSewa confirms the transaction. Use the Pay with eSewa button if the "
                "payment was not completed."
            )
        return "Choose a valid payment method."

    def mark_paid(self, reference="", gateway_reference=""):
        from django.utils import timezone
        from orders.models import Order

        self.status = self.STATUS_PAID
        self.paid_at = timezone.now()
        if reference:
            self.reference = reference
        if gateway_reference:
            self.gateway_reference = gateway_reference
        self.save()
        Order.objects.filter(pk=self.order_id).update(payment_status=Order.PAYMENT_PAID)
        return self

    def mark_refunded(self, reference=""):
        from django.utils import timezone
        from orders.models import Order

        self.status = self.STATUS_REFUNDED
        self.refunded_at = timezone.now()
        if reference:
            self.reference = reference
        self.save()
        Order.objects.filter(pk=self.order_id).update(payment_status=Order.PAYMENT_REFUNDED)
        return self
