from django.db import models
from django.utils import timezone


class TimeStampedModel(models.Model):
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class Banner(TimeStampedModel):
    PLACEMENT_HERO = "hero"
    PLACEMENT_PROMO = "promo"
    PLACEMENT_CHOICES = [
        (PLACEMENT_HERO, "Homepage hero"),
        (PLACEMENT_PROMO, "Promotional strip"),
    ]

    title = models.CharField(max_length=150)
    subtitle = models.CharField(max_length=255, blank=True)
    eyebrow = models.CharField(max_length=80, blank=True, help_text="Small label above the title")
    image = models.ImageField(upload_to="banners/", blank=True)
    cta_text = models.CharField(max_length=60, blank=True)
    cta_url = models.CharField(max_length=255, blank=True, default="/products/")
    placement = models.CharField(max_length=20, choices=PLACEMENT_CHOICES, default=PLACEMENT_HERO, db_index=True)
    accent = models.CharField(max_length=20, default="#2563eb", help_text="Hex accent colour")
    is_active = models.BooleanField(default=True, db_index=True)
    display_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["display_order", "-created_at"]
        indexes = [models.Index(fields=["placement", "is_active", "display_order"])]

    def __str__(self):
        return self.title


class Announcement(TimeStampedModel):
    message = models.CharField(max_length=255)
    link_text = models.CharField(max_length=60, blank=True)
    link_url = models.CharField(max_length=255, blank=True)
    is_active = models.BooleanField(default=True, db_index=True)
    starts_at = models.DateTimeField(null=True, blank=True)
    ends_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.message

    @property
    def is_live(self):
        now = timezone.now()
        if not self.is_active:
            return False
        if self.starts_at and self.starts_at > now:
            return False
        if self.ends_at and self.ends_at < now:
            return False
        return True


class ContactMessage(TimeStampedModel):
    STATUS_NEW = "new"
    STATUS_READ = "read"
    STATUS_REPLIED = "replied"
    STATUS_CHOICES = [
        (STATUS_NEW, "New"),
        (STATUS_READ, "Read"),
        (STATUS_REPLIED, "Replied"),
    ]

    name = models.CharField(max_length=120)
    email = models.EmailField()
    phone = models.CharField(max_length=30, blank=True)
    subject = models.CharField(max_length=180)
    message = models.TextField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_NEW, db_index=True)
    admin_reply = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["status", "-created_at"])]

    def __str__(self):
        return f"{self.subject} — {self.name}"
