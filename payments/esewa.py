"""eSewa v2 payment integration.

Sandbox mode is free and uses eSewa's public test merchant credentials.  Live
mode requires merchant onboarding and standard eSewa merchant fees.

The storefront is priced in USD.  eSewa settles in NPR, so the order total is
converted with ``ESEWA_USD_TO_NPR_RATE`` and the converted amount is sent to
eSewa.  The order itself remains denominated in USD.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
from decimal import Decimal, ROUND_HALF_UP
from urllib.parse import urlparse

from django.conf import settings
from django.urls import reverse


PUBLIC_SANDBOX_PRODUCT_CODE = "EPAYTEST"
PUBLIC_SANDBOX_SECRET_KEY = "8gBm/:&EnhH.1/q"


class EsewaError(ValueError):
    """Raised when eSewa configuration or callback data is invalid."""


def _rate() -> Decimal:
    try:
        rate = Decimal(str(settings.ESEWA_USD_TO_NPR_RATE))
    except Exception as exc:  # pragma: no cover - defensive configuration guard
        raise EsewaError("ESEWA_USD_TO_NPR_RATE must be a number.") from exc
    if rate <= 0:
        raise EsewaError("ESEWA_USD_TO_NPR_RATE must be greater than zero.")
    return rate


def is_configured() -> bool:
    if not getattr(settings, "ESEWA_ENABLED", False):
        return False
    if settings.ESEWA_MODE not in {"sandbox", "live"}:
        return False
    if not all(
        str(getattr(settings, name, "") or "").strip()
        for name in ("ESEWA_PRODUCT_CODE", "ESEWA_SECRET_KEY", "ESEWA_FORM_URL")
    ):
        return False
    if settings.ESEWA_MODE == "live" and (
        settings.ESEWA_PRODUCT_CODE == PUBLIC_SANDBOX_PRODUCT_CODE
        or settings.ESEWA_SECRET_KEY == PUBLIC_SANDBOX_SECRET_KEY
    ):
        # Never send real money with the public sandbox test credentials.
        return False
    try:
        _rate()
    except EsewaError:
        return False
    return True


def gateway_info() -> dict:
    """Public, secret-free information used by the checkout screen."""
    return {
        "gateway": "esewa",
        "display_name": "eSewa",
        "enabled": is_configured(),
        "mode": settings.ESEWA_MODE,
        "currency": "NPR",
        "usd_to_npr_rate": str(settings.ESEWA_USD_TO_NPR_RATE),
        "form_action": settings.ESEWA_FORM_URL if is_configured() else "",
    }


def npr_amount(usd_amount) -> Decimal:
    """Convert an order total to the eSewa NPR amount, rounded to paisa."""
    return (Decimal(str(usd_amount)) * _rate()).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )


def _action_origin() -> str | None:
    parsed = urlparse(settings.ESEWA_FORM_URL)
    if parsed.scheme != "https" or not parsed.netloc:
        return None
    return f"{parsed.scheme}://{parsed.netloc}"


def _signature(message: str) -> str:
    digest = hmac.new(
        settings.ESEWA_SECRET_KEY.encode("utf-8"),
        message.encode("utf-8"),
        hashlib.sha256,
    ).digest()
    return base64.b64encode(digest).decode("ascii")


def build_payment_form(order) -> dict:
    """Build the signed eSewa v2 form for an order.

    No network call is made here.  The browser posts the returned fields to
    eSewa, which keeps card/wallet credentials out of this application.
    """
    if not is_configured():
        raise EsewaError("eSewa is not configured.")
    if _action_origin() is None:
        raise EsewaError("ESEWA_FORM_URL must be an HTTPS eSewa endpoint.")

    total = npr_amount(order.total)
    total_text = format(total, ".2f")
    transaction_uuid = order.number
    signed_names = "total_amount,transaction_uuid,product_code"
    message = (
        f"total_amount={total_text},"
        f"transaction_uuid={transaction_uuid},"
        f"product_code={settings.ESEWA_PRODUCT_CODE}"
    )
    site_url = settings.SITE_URL.rstrip("/")
    fields = {
        "amount": total_text,
        "tax_amount": "0.00",
        "total_amount": total_text,
        "transaction_uuid": transaction_uuid,
        "product_code": settings.ESEWA_PRODUCT_CODE,
        "product_service_charge": "0.00",
        "product_delivery_charge": "0.00",
        "success_url": site_url + reverse("payments:esewa-success", args=[order.number]),
        "failure_url": site_url + reverse("payments:esewa-failure", args=[order.number]),
        "signed_field_names": signed_names,
        "signature": _signature(message),
    }
    return {
        "gateway": "esewa",
        "mode": settings.ESEWA_MODE,
        "action": settings.ESEWA_FORM_URL,
        "fields": fields,
        "amount": total_text,
        "currency": "NPR",
        "usd_amount": format(Decimal(str(order.total)), ".2f"),
        "usd_to_npr_rate": str(settings.ESEWA_USD_TO_NPR_RATE),
    }


def decode_callback(data: str) -> dict:
    """Decode and verify an eSewa success callback.

    The callback is a base64-encoded JSON document signed with the merchant
    secret.  Only a valid signature, COMPLETE status and matching amount are
    accepted.
    """
    if not data:
        raise EsewaError("Missing eSewa callback data.")
    # Some query-string parsers turn base64 '+' characters into spaces.
    data = data.replace(" ", "+")
    try:
        decoded = base64.b64decode(data, validate=True).decode("utf-8")
        payload = json.loads(decoded)
    except Exception as exc:
        raise EsewaError("Invalid eSewa callback payload.") from exc
    if not isinstance(payload, dict):
        raise EsewaError("Invalid eSewa callback payload.")

    signed_names = str(payload.get("signed_field_names") or "")
    if not signed_names:
        raise EsewaError("Missing signed fields.")
    message = ",".join(
        f"{field}={payload.get(field, '')}" for field in signed_names.split(",")
    )
    expected = _signature(message)
    supplied = str(payload.get("signature") or "")
    if not supplied or not hmac.compare_digest(expected, supplied):
        raise EsewaError("eSewa signature verification failed.")
    return payload


def verify_for_order(payload: dict, order) -> None:
    """Validate a signed payload against the order it claims to pay."""
    if payload.get("status") != "COMPLETE":
        raise EsewaError("eSewa payment is not complete.")
    if str(payload.get("transaction_uuid") or "") != order.number:
        raise EsewaError("eSewa transaction does not match this order.")
    if str(payload.get("product_code") or "") != settings.ESEWA_PRODUCT_CODE:
        raise EsewaError("eSewa product code does not match.")
    try:
        received = Decimal(str(payload.get("total_amount")))
    except Exception as exc:
        raise EsewaError("Invalid eSewa amount.") from exc
    if received != npr_amount(order.total):
        raise EsewaError("eSewa amount does not match this order.")
    if not str(payload.get("transaction_code") or "").strip():
        raise EsewaError("Missing eSewa transaction code.")
