from django.conf import settings
from django.db.models import Q
from rest_framework import serializers
from django.contrib.auth import get_user_model, password_validation

from authentication.models import Address, UserProfile
from core.validators import validate_image_upload

User = get_user_model()


class UserProfileSerializer(serializers.ModelSerializer):
    avatar_url = serializers.SerializerMethodField()

    class Meta:
        model = UserProfile
        fields = ["phone", "avatar", "avatar_url", "city", "country", "is_blocked", "blocked_reason", "created_at"]
        read_only_fields = ["is_blocked", "blocked_reason", "created_at"]

    def get_avatar_url(self, obj):
        if not obj.avatar:
            return None
        request = self.context.get("request")
        return request.build_absolute_uri(obj.avatar.url) if request else obj.avatar.url

    def validate_avatar(self, value):
        validate_image_upload(value)
        return value


class UserSerializer(serializers.ModelSerializer):
    profile = UserProfileSerializer(read_only=True)
    full_name = serializers.CharField(read_only=True)

    class Meta:
        model = User
        fields = [
            "id", "first_name", "last_name", "full_name", "email", "is_staff",
            "is_superuser", "is_email_verified", "is_active", "date_joined", "last_login", "profile",
        ]
        read_only_fields = fields


class ProfileUpdateSerializer(serializers.Serializer):
    first_name = serializers.CharField(max_length=80, required=False)
    last_name = serializers.CharField(max_length=80, required=False)
    phone = serializers.CharField(max_length=30, required=False, allow_blank=True)
    city = serializers.CharField(max_length=80, required=False, allow_blank=True)
    country = serializers.CharField(max_length=80, required=False, allow_blank=True)
    avatar = serializers.ImageField(required=False, allow_null=True)

    def validate_phone(self, value):
        if value and not all(ch.isdigit() or ch in "+- ()" for ch in value):
            raise serializers.ValidationError("Enter a valid phone number.")
        digits = sum(ch.isdigit() for ch in value)
        if value and not 7 <= digits <= 15:
            raise serializers.ValidationError("Phone number must contain 7–15 digits.")
        return value.strip()

    def validate_avatar(self, value):
        if value is not None:
            validate_image_upload(value)
        return value

    def update(self, instance, validated_data):
        profile_data = {}
        for field in ("phone", "city", "country", "avatar"):
            if field in validated_data:
                profile_data[field] = validated_data.pop(field)
        for field, value in validated_data.items():
            setattr(instance, field, value)
        instance.save()
        profile, _ = UserProfile.objects.get_or_create(user=instance)
        for field, value in profile_data.items():
            setattr(profile, field, value)
        profile.save()
        return instance


class RegisterSerializer(serializers.Serializer):
    first_name = serializers.CharField(max_length=80)
    last_name = serializers.CharField(max_length=80)
    email = serializers.EmailField()
    phone = serializers.CharField(max_length=30)
    password = serializers.CharField(write_only=True, min_length=8)
    confirm_password = serializers.CharField(write_only=True)

    def validate_first_name(self, value):
        value = value.strip()
        if len(value) < 2:
            raise serializers.ValidationError("First name is too short.")
        return value

    def validate_last_name(self, value):
        value = value.strip()
        if len(value) < 1:
            raise serializers.ValidationError("Last name is required.")
        return value

    def validate_email(self, value):
        value = value.strip().lower()
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError("An account with this email already exists.")
        return value

    def validate_phone(self, value):
        value = value.strip()
        digits = sum(ch.isdigit() for ch in value)
        if not all(ch.isdigit() or ch in "+- ()" for ch in value) or not 7 <= digits <= 15:
            raise serializers.ValidationError("Enter a valid phone number (7–15 digits).")
        return value

    def validate(self, attrs):
        if attrs["password"] != attrs["confirm_password"]:
            raise serializers.ValidationError({"confirm_password": "Passwords do not match."})
        candidate = User(
            email=attrs["email"],
            first_name=attrs["first_name"],
            last_name=attrs["last_name"],
        )
        try:
            password_validation.validate_password(attrs["password"], candidate)
        except serializers.ValidationError as exc:
            raise serializers.ValidationError({"password": list(exc.messages)})
        except Exception as exc:  # django ValidationError
            raise serializers.ValidationError({"password": list(getattr(exc, "messages", [str(exc)]))})
        return attrs


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, trim_whitespace=False)
    remember = serializers.BooleanField(required=False, default=False)


class VerifyOTPSerializer(serializers.Serializer):
    email = serializers.EmailField(required=False)
    otp = serializers.RegexField(r"^\d{4}$", error_messages={"invalid": "Enter the four-digit code."})


class ResendOTPSerializer(serializers.Serializer):
    email = serializers.EmailField(required=False)


class ChangePasswordSerializer(serializers.Serializer):
    current_password = serializers.CharField(write_only=True)
    new_password = serializers.CharField(write_only=True, min_length=8)
    confirm_password = serializers.CharField(write_only=True)

    def validate_current_password(self, value):
        user = self.context["request"].user
        if not user.check_password(value):
            raise serializers.ValidationError("Current password is incorrect.")
        return value

    def validate(self, attrs):
        if attrs["new_password"] != attrs["confirm_password"]:
            raise serializers.ValidationError({"confirm_password": "Passwords do not match."})
        if attrs["new_password"] == attrs["current_password"]:
            raise serializers.ValidationError({"new_password": "Choose a password different from the current one."})
        try:
            password_validation.validate_password(attrs["new_password"], self.context["request"].user)
        except Exception as exc:
            raise serializers.ValidationError({"new_password": list(getattr(exc, "messages", [str(exc)]))})
        return attrs


class AddressSerializer(serializers.ModelSerializer):
    class Meta:
        model = Address
        fields = [
            "id", "label", "full_name", "phone", "address_line1", "address_line2",
            "city", "state", "postal_code", "country", "is_default", "created_at",
        ]
        read_only_fields = ["id", "created_at"]

    def validate_phone(self, value):
        digits = sum(ch.isdigit() for ch in value)
        if not 7 <= digits <= 15:
            raise serializers.ValidationError("Enter a valid phone number.")
        return value
