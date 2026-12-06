from django.contrib import admin

from payments.models import Payment


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ("order", "method", "status", "amount", "paid_at", "created_at")
    list_filter = ("method", "status")
    search_fields = ("order__number", "order__email", "reference", "gateway_reference")
    readonly_fields = ("created_at", "updated_at", "gateway_payload")
