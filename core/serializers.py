from rest_framework import serializers

from core.models import Announcement, Banner, ContactMessage


class BannerSerializer(serializers.ModelSerializer):
    image = serializers.ImageField(write_only=True, required=False, allow_null=True)
    image_url = serializers.SerializerMethodField()

    class Meta:
        model = Banner
        fields = [
            "id", "title", "subtitle", "eyebrow", "image", "image_url", "cta_text",
            "cta_url", "placement", "accent", "is_active", "display_order",
        ]

    def get_image_url(self, obj):
        if not obj.image:
            return None
        request = self.context.get("request")
        url = obj.image.url
        return request.build_absolute_uri(url) if request else url

    def validate_image(self, value):
        from core.validators import validate_image_upload
        if value:
            validate_image_upload(value)
        return value


class AnnouncementSerializer(serializers.ModelSerializer):
    class Meta:
        model = Announcement
        fields = ["id", "message", "link_text", "link_url", "is_active", "starts_at", "ends_at"]


class ContactMessageSerializer(serializers.ModelSerializer):
    class Meta:
        model = ContactMessage
        fields = ["id", "name", "email", "phone", "subject", "message", "status", "admin_reply", "created_at"]
        read_only_fields = ["id", "status", "admin_reply", "created_at"]
