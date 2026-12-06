from django.conf import settings


def site_context(request):
    """Values shared by every template."""
    return {
        "site_name": settings.SITE_NAME,
        "site_tagline": settings.SITE_TAGLINE,
        "support_email": settings.SUPPORT_EMAIL,
        "currency_symbol": settings.CURRENCY_SYMBOL,
        "free_shipping_threshold": settings.FREE_SHIPPING_THRESHOLD,
        "standard_shipping_fee": settings.STANDARD_SHIPPING_FEE,
        "current_year": __import__("datetime").date.today().year,
    }
