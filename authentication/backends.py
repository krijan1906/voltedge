from django.contrib.auth import get_user_model
from django.contrib.auth.backends import ModelBackend

User = get_user_model()


class EmailBackend(ModelBackend):
    """Authenticate with an email address instead of Django's username."""

    def authenticate(self, request, username=None, password=None, **kwargs):
        email = kwargs.get("email") or username
        if not email or password is None:
            return None
        try:
            user = User.objects.select_related("profile").get(email__iexact=email.strip())
        except User.DoesNotExist:
            # Run the hasher to reduce timing differences between unknown and
            # known email addresses.
            User().set_password(password)
            return None
        if not user.check_password(password):
            return None
        if not self.user_can_authenticate(user):
            return None
        if not user.is_email_verified:
            return None
        profile = getattr(user, "profile", None)
        if profile and profile.is_blocked:
            return None
        return user

    def get_user(self, user_id):
        try:
            return User.objects.select_related("profile").get(pk=user_id)
        except User.DoesNotExist:
            return None
