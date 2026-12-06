from django.contrib.auth import authenticate, login, logout, update_session_auth_hash
from django.db import transaction
from django.utils import timezone
from rest_framework import status
from rest_framework.exceptions import AuthenticationFailed, ValidationError
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from authentication.models import EmailOTP, User
from authentication.serializers import (
    AddressSerializer, ChangePasswordSerializer, LoginSerializer, ProfileUpdateSerializer,
    RegisterSerializer, ResendOTPSerializer, UserSerializer, VerifyOTPSerializer,
)
from authentication.services import (
    OTPCooldown, OTPDeliveryFailed, OTPRateLimited, check_otp_hash, cooldown_seconds_remaining,
    issue_otp,
)
from core.exceptions import AccountBlocked, EmailNotVerified
from core.utils import client_ip


def _session_pending_email(request):
    return request.session.get("pending_email", "")


def _redirect_for(user):
    return "/admin-panel/" if user.is_staff else "/dashboard/"


class RegisterView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth_register"

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        user = User.objects.create_user(
            email=data["email"],
            password=data["password"],
            first_name=data["first_name"],
            last_name=data["last_name"],
            is_active=False,
            is_email_verified=False,
        )
        user.profile.phone = data["phone"]
        user.profile.save(update_fields=["phone"])
        try:
            issue_otp(user, EmailOTP.PURPOSE_REGISTRATION, client_ip(request))
        except (OTPDeliveryFailed, OTPCooldown, OTPRateLimited):
            user.delete()
            raise
        request.session["pending_email"] = user.email
        request.session.set_expiry(60 * 30)
        return Response(
            {
                "detail": "Account created. Enter the four-digit code sent to your email.",
                "email": user.email,
                "redirect": "/verify-otp/",
                "expires_in": 300,
                "resend_in": 60,
            },
            status=status.HTTP_201_CREATED,
        )


class VerifyOTPView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth_otp"

    def post(self, request):
        serializer = VerifyOTPSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = (serializer.validated_data.get("email") or _session_pending_email(request)).strip().lower()
        code = serializer.validated_data["otp"]
        generic = {"detail": "Invalid or expired verification code.", "code": "otp_invalid"}
        if not email:
            return Response(generic, status=status.HTTP_400_BAD_REQUEST)

        user = User.objects.filter(email__iexact=email).first()
        if not user or user.is_email_verified:
            return Response(generic, status=status.HTTP_400_BAD_REQUEST)

        with transaction.atomic():
            otp = (
                EmailOTP.objects.select_for_update()
                .filter(user=user, purpose=EmailOTP.PURPOSE_REGISTRATION)
                .order_by("-created_at")
                .first()
            )
            if not otp or otp.is_used:
                return Response(generic, status=status.HTTP_400_BAD_REQUEST)
            if otp.is_expired:
                otp.invalidate()
                return Response(
                    {"detail": "This code has expired. Request a new one.", "code": "otp_expired"},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if otp.is_locked:
                otp.invalidate()
                return Response(
                    {"detail": "Too many incorrect attempts. Request a new code.", "code": "otp_locked"},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if not check_otp_hash(code, otp.code_hash):
                otp.attempts += 1
                if otp.attempts >= otp.max_attempts:
                    otp.is_used = True
                    otp.used_at = timezone.now()
                otp.save(update_fields=["attempts", "is_used", "used_at"])
                remaining = max(0, otp.max_attempts - otp.attempts)
                if remaining == 0:
                    return Response(
                        {"detail": "Too many incorrect attempts. Request a new code.", "code": "otp_locked"},
                        status=status.HTTP_400_BAD_REQUEST,
                    )
                return Response(
                    {
                        "detail": f"Incorrect code. {remaining} attempt{'s' if remaining != 1 else ''} remaining.",
                        "code": "otp_invalid",
                        "attempts_remaining": remaining,
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )
            otp.is_used = True
            otp.used_at = timezone.now()
            otp.save(update_fields=["is_used", "used_at"])

        user.mark_email_verified()
        login(request, user, backend="authentication.backends.EmailBackend")
        request.session.pop("pending_email", None)
        return Response(
            {
                "detail": "Email verified. Welcome to VoltEdge.",
                "user": UserSerializer(user, context={"request": request}).data,
                "redirect": _redirect_for(user),
            }
        )


class ResendOTPView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth_otp"

    def post(self, request):
        serializer = ResendOTPSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = (serializer.validated_data.get("email") or _session_pending_email(request)).strip().lower()
        masked = {"detail": "If a pending account exists for this address, a new code has been sent."}
        if not email:
            return Response(masked)

        user = User.objects.filter(email__iexact=email).first()
        if not user or user.is_email_verified:
            return Response(masked)

        try:
            issue_otp(user, EmailOTP.PURPOSE_REGISTRATION, client_ip(request), enforce_cooldown=True)
        except OTPCooldown:
            raise
        except OTPRateLimited:
            raise
        except OTPDeliveryFailed:
            raise
        request.session["pending_email"] = user.email
        request.session.set_expiry(60 * 30)
        return Response(
            {
                "detail": "A new verification code has been sent.",
                "email": user.email,
                "resend_in": 60,
                "expires_in": 300,
            }
        )


class LoginView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth_login"

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data["email"].strip().lower()
        password = serializer.validated_data["password"]
        remember = serializer.validated_data.get("remember", False)

        user_record = User.objects.select_related("profile").filter(email__iexact=email).first()
        if user_record and user_record.check_password(password):
            profile = getattr(user_record, "profile", None)
            if profile and profile.is_blocked:
                raise AccountBlocked()
            if not user_record.is_active or not user_record.is_email_verified:
                if not user_record.is_email_verified and not user_record.is_active:
                    request.session["pending_email"] = user_record.email
                    raise EmailNotVerified()
                raise AuthenticationFailed("This account is inactive. Contact support.")
        user = authenticate(request, username=email, password=password)
        if user is None:
            raise AuthenticationFailed("Incorrect email or password.")
        login(request, user)
        if remember:
            request.session.set_expiry(60 * 60 * 24 * 14)
        else:
            request.session.set_expiry(0)
        return Response(
            {
                "detail": f"Welcome back, {user.first_name or user.email}.",
                "user": UserSerializer(user, context={"request": request}).data,
                "redirect": _redirect_for(user),
            }
        )


class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        logout(request)
        return Response({"detail": "Signed out successfully.", "redirect": "/"})


class SessionView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        if not request.user.is_authenticated:
            return Response({"authenticated": False, "user": None})
        return Response(
            {
                "authenticated": True,
                "user": UserSerializer(request.user, context={"request": request}).data,
                "redirect": _redirect_for(request.user),
            }
        )


class ProfileView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(UserSerializer(request.user, context={"request": request}).data)

    def patch(self, request):
        serializer = ProfileUpdateSerializer(request.user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        return Response(
            {"detail": "Profile updated.", "user": UserSerializer(user, context={"request": request}).data}
        )


class ChangePasswordView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        request.user.set_password(serializer.validated_data["new_password"])
        request.user.save(update_fields=["password"])
        update_session_auth_hash(request, request.user)
        return Response({"detail": "Password changed successfully."})


class AddressViewSet(APIView):
    """Simple list/create endpoint; detail handled by AddressDetailView."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        addresses = request.user.addresses.all()
        return Response(AddressSerializer(addresses, many=True).data)

    def post(self, request):
        serializer = AddressSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        address = serializer.save(user=request.user)
        if not request.user.addresses.exclude(pk=address.pk).exists():
            address.is_default = True
            address.save(update_fields=["is_default"])
        return Response(AddressSerializer(address).data, status=status.HTTP_201_CREATED)


class AddressDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get_object(self, request, pk):
        address = request.user.addresses.filter(pk=pk).first()
        if not address:
            from rest_framework.exceptions import NotFound
            raise NotFound("Address not found.")
        return address

    def patch(self, request, pk):
        address = self.get_object(request, pk)
        serializer = AddressSerializer(address, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(AddressSerializer(address).data)

    def delete(self, request, pk):
        address = self.get_object(request, pk)
        was_default = address.is_default
        address.delete()
        if was_default:
            replacement = request.user.addresses.first()
            if replacement:
                replacement.is_default = True
                replacement.save(update_fields=["is_default"])
        return Response(status=status.HTTP_204_NO_CONTENT)


class SetDefaultAddressView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        address = request.user.addresses.filter(pk=pk).first()
        if not address:
            from rest_framework.exceptions import NotFound
            raise NotFound("Address not found.")
        address.is_default = True
        address.save(update_fields=["is_default"])
        return Response({"detail": "Default address updated.", "address": AddressSerializer(address).data})


class DashboardSummaryView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        from cart.models import Cart, Wishlist
        from orders.models import Order

        user = request.user
        orders = Order.objects.filter(user=user)
        cart = Cart.objects.filter(user=user).first()
        wishlist = Wishlist.objects.filter(user=user).first()
        from orders.serializers import OrderListSerializer

        return Response(
            {
                "user": UserSerializer(user, context={"request": request}).data,
                "stats": {
                    "total_orders": orders.count(),
                    "active_orders": orders.filter(
                        status__in=["pending", "confirmed", "processing", "shipped"]
                    ).count(),
                    "completed_orders": orders.filter(status="delivered").count(),
                    "wishlist_items": wishlist.items.count() if wishlist else 0,
                    "cart_items": sum(item.quantity for item in cart.items.all()) if cart else 0,
                    "addresses": user.addresses.count(),
                },
                "recent_orders": OrderListSerializer(orders[:5], many=True).data,
            }
        )
