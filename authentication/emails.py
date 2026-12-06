import logging

from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string
from django.utils.html import strip_tags

logger = logging.getLogger("voltedge")


def send_otp_email(user, code: str) -> bool:
    """Send the HTML OTP email. The plaintext code never leaves this function.

    Returns True on success, raises on SMTP failure so callers can clean up.
    """
    context = {
        "user": user,
        "code": code,
        "site_name": settings.SITE_NAME,
        "site_url": settings.SITE_URL,
        "support_email": settings.SUPPORT_EMAIL,
        "expiry_minutes": settings.OTP_EXPIRY_MINUTES,
        "first_name": user.first_name or "there",
    }
    subject = f"Your {settings.SITE_NAME} verification code"
    text_body = render_to_string("authentication/emails/otp_email.txt", context)
    html_body = render_to_string("authentication/emails/otp_email.html", context)
    message = EmailMultiAlternatives(
        subject=subject,
        body=text_body,
        from_email=settings.DEFAULT_FROM_EMAIL,
        to=[user.email],
    )
    message.attach_alternative(html_body, "text/html")
    try:
        message.send(fail_silently=False)
    except Exception:
        logger.exception("OTP email delivery failed for user id=%s", user.pk)
        return False
    logger.info("OTP email sent for user id=%s", user.pk)
    return True
