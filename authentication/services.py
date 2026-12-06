import secrets

from django.conf import settings
from django.core.cache import cache
from django.db import transaction
from django.utils import timezone
from rest_framework import status
from rest_framework.exceptions import APIException

from authentication.emails import send_otp_email
from authentication.models import EmailOTP


class OTPCooldown(APIException):
    status_code = status.HTTP_429_TOO_MANY_REQUESTS
    default_detail = "Please wait before requesting another code."
    default_code = "otp_cooldown"

    def __init__(self, retry_after: int):
        super().__init__(detail=f"Please wait {retry_after} seconds before requesting another code.")
        self.retry_after = retry_after


class OTPRateLimited(APIException):
    status_code = status.HTTP_429_TOO_MANY_REQUESTS
    default_detail = "Too many code requests. Please try again later."
    default_code = "otp_rate_limited"


class OTPDeliveryFailed(APIException):
    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    default_detail = "We could not send the verification email. Please check the address and try again."
    default_code = "otp_delivery_failed"


def generate_code() -> str:
    """Cryptographically secure four-digit code."""
    upper_bound = 10 ** settings.OTP_LENGTH
    return str(secrets.randbelow(upper_bound)).zfill(settings.OTP_LENGTH)


def latest_otp(user, purpose=EmailOTP.PURPOSE_REGISTRATION):
    return user.otps.filter(purpose=purpose).order_by("-created_at").first()


def cooldown_seconds_remaining(user, purpose=EmailOTP.PURPOSE_REGISTRATION) -> int:
    otp = latest_otp(user, purpose)
    if not otp:
        return 0
    elapsed = (timezone.now() - otp.created_at).total_seconds()
    return max(0, int(settings.OTP_RESEND_COOLDOWN_SECONDS - elapsed))


def _ip_guard(ip: str):
    """Limit OTP requests per IP, independently of per-account limits."""
    if not ip:
        return
    key = f"otp:requests:{ip}"
    try:
        count = cache.incr(key)
    except ValueError:
        cache.set(key, 1, timeout=3600)
        count = 1
    if count > settings.OTP_MAX_REQUESTS_PER_HOUR * 3:
        raise OTPRateLimited()


def issue_otp(user, purpose=EmailOTP.PURPOSE_REGISTRATION, ip=None, enforce_cooldown=True):
    """Create a hashed OTP and email the plaintext code.

    Returns the EmailOTP record. Raises OTPCooldown/OTPRateLimited/OTPDeliveryFailed.
    """
    _ip_guard(ip)
    if enforce_cooldown:
        remaining = cooldown_seconds_remaining(user, purpose)
        if remaining > 0:
            raise OTPCooldown(remaining)
    hourly_count = user.otps.filter(
        purpose=purpose, created_at__gte=timezone.now() - timezone.timedelta(hours=1)
    ).count()
    if hourly_count >= settings.OTP_MAX_REQUESTS_PER_HOUR:
        raise OTPRateLimited()

    code = generate_code()
    with transaction.atomic():
        user.otps.filter(purpose=purpose, is_used=False).update(
            is_used=True, used_at=timezone.now()
        )
        otp = EmailOTP.objects.create(
            user=user,
            purpose=purpose,
            code_hash="",  # filled below, never the plaintext
            expires_at=timezone.now() + timezone.timedelta(minutes=settings.OTP_EXPIRY_MINUTES),
            max_attempts=settings.OTP_MAX_ATTEMPTS,
            request_ip=ip,
        )
        otp.code_hash = make_otp_hash(code)
        otp.save(update_fields=["code_hash"])

    if not send_otp_email(user, code):
        raise OTPDeliveryFailed()
    # Never log the code.
    return otp


def make_otp_hash(code: str) -> str:
    from django.contrib.auth.hashers import make_password

    return make_password(code)


def check_otp_hash(code: str, hashed: str) -> bool:
    from django.contrib.auth.hashers import check_password

    return check_password(code, hashed)
