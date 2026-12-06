from decimal import Decimal, ROUND_HALF_UP

from django.conf import settings


def money(value) -> Decimal:
    return Decimal(value or 0).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def shipping_fee_for(subtotal: Decimal) -> Decimal:
    if subtotal <= 0:
        return Decimal("0.00")
    threshold = Decimal(str(settings.FREE_SHIPPING_THRESHOLD))
    return Decimal("0.00") if subtotal >= threshold else money(settings.STANDARD_SHIPPING_FEE)


def client_ip(request) -> str:
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR", "") or "0.0.0.0"


def get_primary_image(obj):
    """Return the primary gallery image, falling back to the first image."""
    if not obj:
        return None
    return obj.images.filter(is_primary=True).first() or obj.images.first()
