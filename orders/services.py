from decimal import Decimal

from django.conf import settings
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from core.utils import money, shipping_fee_for
from orders.models import InventoryHistory, Order, OrderItem
from products.models import Product


def _address_snapshot(user, data):
    address_id = data.get("address_id")
    if address_id:
        address = user.addresses.filter(pk=address_id).first()
        if not address:
            raise ValidationError({"address_id": "Address not found."})
        return {
            "full_name": address.full_name,
            "phone": address.phone,
            "email": user.email,
            "address_line1": address.address_line1,
            "address_line2": address.address_line2,
            "city": address.city,
            "state": address.state,
            "postal_code": address.postal_code,
            "country": address.country,
        }
    required = ["full_name", "phone", "address_line1", "city"]
    missing = [field for field in required if not str(data.get(field, "")).strip()]
    if missing:
        raise ValidationError({field: "This field is required." for field in missing})
    return {
        "full_name": data["full_name"].strip(),
        "phone": data["phone"].strip(),
        "email": (data.get("email") or user.email).strip().lower(),
        "address_line1": data["address_line1"].strip(),
        "address_line2": (data.get("address_line2") or "").strip(),
        "city": data["city"].strip(),
        "state": (data.get("state") or "").strip(),
        "postal_code": (data.get("postal_code") or "").strip(),
        "country": (data.get("country") or "Nepal").strip(),
    }


def create_order(user, data):
    """Create an order and decrement stock atomically. Never oversells."""
    from cart.models import Cart
    from payments.models import Payment

    with transaction.atomic():
        cart = Cart.objects.select_for_update().filter(user=user).first()
        if not cart:
            raise ValidationError({"detail": "Your cart is empty."})
        cart_items = list(cart.items.select_related("product").order_by("id"))
        if not cart_items:
            raise ValidationError({"detail": "Your cart is empty."})

        product_ids = [item.product_id for item in cart_items]
        locked = {
            product.pk: product
            for product in Product.objects.select_for_update().filter(pk__in=product_ids)
        }
        available_products = []
        subtotal = Decimal("0.00")
        discount_total = Decimal("0.00")
        for item in cart_items:
            product = locked.get(item.product_id)
            if not product or not product.is_active:
                raise ValidationError({"detail": f"{item.product.name} is no longer available."})
            if item.quantity > product.stock:
                raise ValidationError(
                    {
                        "detail": f"Only {product.stock} of {product.name} remain in stock.",
                        "code": "insufficient_stock",
                    }
                )
            unit_price = product.effective_price
            subtotal += unit_price * item.quantity
            if product.discount_price is not None:
                discount_total += (product.price - product.discount_price) * item.quantity
            available_products.append((product, item.quantity, unit_price))

        subtotal = money(subtotal)
        discount_total = money(discount_total)
        shipping = shipping_fee_for(subtotal)
        total = money(subtotal + shipping)
        snapshot = _address_snapshot(user, data)

        order = Order.objects.create(
            user=user,
            subtotal=subtotal,
            discount_total=discount_total,
            shipping_fee=shipping,
            total=total,
            payment_method=data.get("payment_method", "cod"),
            notes=(data.get("notes") or "").strip()[:1000],
            **snapshot,
        )
        for product, quantity, unit_price in available_products:
            image = product.primary_image()
            OrderItem.objects.create(
                order=order,
                product=product,
                product_name=product.name,
                sku=product.sku,
                image=image.name if image else "",
                unit_price=unit_price,
                original_price=product.price,
                quantity=quantity,
                line_total=money(unit_price * quantity),
            )
            previous = product.stock
            product.stock -= quantity
            product.sold_count += quantity
            product.save(update_fields=["stock", "sold_count", "updated_at"])
            InventoryHistory.objects.create(
                product=product,
                order=order,
                quantity_change=-quantity,
                previous_stock=previous,
                new_stock=product.stock,
                reason=f"Order {order.number} placed",
                created_by=user,
            )

        cart.items.all().delete()
        Payment.objects.create(
            order=order,
            method=order.payment_method,
            amount=order.total,
            status=Payment.STATUS_PENDING,
        )
        return order


def change_order_status(order, new_status, changed_by=None, tracking_number="", note=""):
    """Apply an administrative status change. Cancelling restores stock once."""
    allowed = Order.ALLOWED_TRANSITIONS.get(order.status, set())
    if new_status not in allowed:
        raise ValidationError(
            {"detail": f"Cannot change status from {order.status} to {new_status}.", "code": "invalid_transition"}
        )

    with transaction.atomic():
        order = Order.objects.select_for_update().get(pk=order.pk)
        now = timezone.now()
        if new_status == Order.STATUS_CANCELLED:
            for item in order.items.select_related("product"):
                product = Product.objects.select_for_update().get(pk=item.product_id)
                previous = product.stock
                product.stock += item.quantity
                product.sold_count = max(0, product.sold_count - item.quantity)
                product.save(update_fields=["stock", "sold_count", "updated_at"])
                InventoryHistory.objects.create(
                    product=product,
                    order=order,
                    quantity_change=item.quantity,
                    previous_stock=previous,
                    new_stock=product.stock,
                    reason=f"Order {order.number} cancelled — stock restored",
                    created_by=changed_by,
                )
            order.cancelled_at = now
            if order.payment_status == Order.PAYMENT_PENDING:
                order.payment_status = Order.PAYMENT_CANCELLED
            from payments.models import Payment
            Payment.objects.filter(order=order, status=Payment.STATUS_PENDING).update(status=Payment.STATUS_CANCELLED)
        if new_status == Order.STATUS_CONFIRMED:
            order.confirmed_at = now
        if new_status == Order.STATUS_SHIPPED:
            order.shipped_at = now
            if tracking_number:
                order.tracking_number = tracking_number
        if new_status == Order.STATUS_DELIVERED:
            order.delivered_at = now
        order.status = new_status
        if note:
            order.admin_note = note[:2000]
        order.save()
        return order


def adjust_stock(product, delta, reason, user=None, order=None):
    with transaction.atomic():
        product = Product.objects.select_for_update().get(pk=product.pk)
        new_stock = product.stock + delta
        if new_stock < 0:
            raise ValidationError({"detail": "Stock cannot become negative."})
        previous = product.stock
        product.stock = new_stock
        product.save(update_fields=["stock", "updated_at"])
        InventoryHistory.objects.create(
            product=product,
            order=order,
            quantity_change=delta,
            previous_stock=previous,
            new_stock=new_stock,
            reason=reason,
            created_by=user,
        )
        return product
