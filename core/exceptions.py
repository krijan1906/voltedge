from rest_framework import status
from rest_framework.exceptions import APIException, ErrorDetail, PermissionDenied
from rest_framework.views import exception_handler


class EmailNotVerified(APIException):
    status_code = status.HTTP_403_FORBIDDEN
    default_detail = "Please verify your email address before continuing."
    default_code = "email_not_verified"


class AccountInactive(APIException):
    status_code = status.HTTP_403_FORBIDDEN
    default_detail = "This account has been deactivated. Please contact support."
    default_code = "account_inactive"


class AccountBlocked(APIException):
    status_code = status.HTTP_403_FORBIDDEN
    default_detail = "This account has been blocked. Please contact support."
    default_code = "account_blocked"


class PaymentGatewayUnavailable(APIException):
    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    default_detail = "The online payment gateway is not configured. Please choose cash on delivery or bank transfer."
    default_code = "gateway_not_configured"


def api_exception_handler(exc, context):
    """Keep a stable `code` field alongside DRF's human-readable detail."""
    response = exception_handler(exc, context)
    if response is None:
        return response
    data = response.data
    if isinstance(data, dict) and "detail" in data and "code" not in data:
        detail = data["detail"]
        if isinstance(detail, ErrorDetail):
            data["code"] = detail.code
        elif hasattr(exc, "get_codes"):
            data["code"] = str(exc.get_codes())
    if hasattr(exc, "retry_after"):
        data["retry_after"] = exc.retry_after
        response["Retry-After"] = str(exc.retry_after)
    if isinstance(exc, PermissionDenied) and "detail" not in data:
        data = {"detail": "You do not have permission to perform this action.", "code": "permission_denied"}
        response.data = data
    return response
