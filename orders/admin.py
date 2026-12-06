from django.contrib import admin

from orders.models import InventoryHistory, Order, OrderItem


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = ("product", "product_name", "sku", "unit_price", "quantity", "line_total")


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ("number", "full_name", "email", "status", "payment_status", "total", "created_at")
    list_filter = ("status", "payment_status", "payment_method")
    search_fields = ("number", "email", "full_name", "phone")
    readonly_fields = ("number", "created_at", "updated_at", "confirmed_at", "shipped_at", "delivered_at", "cancelled_at")
    inlines = [OrderItemInline]


@admin.register(InventoryHistory)
class InventoryHistoryAdmin(admin.ModelAdmin):
    list_display = ("product", "quantity_change", "previous_stock", "new_stock", "reason", "created_at")
    list_filter = ("reason",)
    search_fields = ("product__name", "reason")
