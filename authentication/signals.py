from django.db.models.signals import post_save
from django.dispatch import receiver

from authentication.models import User, UserProfile


@receiver(post_save, sender=User)
def ensure_profile(sender, instance, created, **kwargs):
    if created:
        UserProfile.objects.create(
            user=instance,
            phone=getattr(instance, "phone_number", "") or "",
        )
