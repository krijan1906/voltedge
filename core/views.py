from django.contrib.auth import get_user_model
from django.db.models import Avg, Count, Min, Q
from rest_framework import generics, status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from core.models import Announcement, Banner, ContactMessage
from core.serializers import AnnouncementSerializer, BannerSerializer, ContactMessageSerializer


class HomeAPIView(APIView):
    """Single aggregate request powering the storefront homepage."""

    permission_classes = [AllowAny]

    def get(self, request):
        from products.models import Brand, Category, Product, Review
        from products.serializers import (
            BrandSerializer, CategorySerializer, ProductCardSerializer, ReviewSerializer,
        )

        base = Product.objects.filter(is_active=True).select_related("brand", "category").prefetch_related("images")
        featured = base.filter(is_featured=True).order_by("-created_at")[:8]
        latest = base.order_by("-created_at")[:8]
        best = base.annotate(sold=Count("order_items")).filter(sold__gt=0).order_by("-sold")[:8]
        if not best:
            best = base.order_by("-rating_cache", "-created_at")[:8]
        discounted = base.filter(discount_price__isnull=False).order_by("-created_at")[:8]
        categories = Category.objects.filter(is_active=True).annotate(product_count=Count("products", filter=Q(products__is_active=True))).order_by("display_order", "name")[:10]
        brands = Brand.objects.filter(is_active=True).annotate(product_count=Count("products", filter=Q(products__is_active=True))).order_by("-product_count")[:10]
        reviews = Review.objects.filter(is_approved=True).select_related("user", "product").order_by("-created_at")[:6]
        banners = Banner.objects.filter(is_active=True, placement=Banner.PLACEMENT_HERO)
        promos = Banner.objects.filter(is_active=True, placement=Banner.PLACEMENT_PROMO)[:3]
        announcements = [a for a in Announcement.objects.filter(is_active=True)[:4] if a.is_live]

        return Response({
            "site": {"name": "VoltEdge", "tagline": "Power up your world."},
            "banners": BannerSerializer(banners, many=True, context={"request": request}).data,
            "promos": BannerSerializer(promos, many=True, context={"request": request}).data,
            "announcements": AnnouncementSerializer(announcements, many=True).data,
            "featured": ProductCardSerializer(featured, many=True, context={"request": request}).data,
            "latest": ProductCardSerializer(latest, many=True, context={"request": request}).data,
            "best_sellers": ProductCardSerializer(best, many=True, context={"request": request}).data,
            "discounted": ProductCardSerializer(discounted, many=True, context={"request": request}).data,
            "categories": CategorySerializer(categories, many=True, context={"request": request}).data,
            "brands": BrandSerializer(brands, many=True, context={"request": request}).data,
            "reviews": ReviewSerializer(reviews, many=True, context={"request": request}).data,
            "stats": {
                "products": base.count(),
                "customers": get_user_model().objects.filter(is_staff=False, is_active=True).count(),
                "avg_rating": round(base.aggregate(avg=Avg("rating_cache"))["avg"] or 0, 1),
                "min_price": base.aggregate(min=Min("price"))["min"] or 0,
            },
        })


class ChromeView(APIView):
    """Small payload used by the header/footer on every page."""

    permission_classes = [AllowAny]

    def get(self, request):
        from django.db.models import Count, Q
        from products.models import Category
        from products.serializers import CategorySerializer

        categories = (
            Category.objects.filter(is_active=True)
            .annotate(product_count=Count("products", filter=Q(products__is_active=True)))
            .order_by("display_order", "name")[:12]
        )
        announcements = [a for a in Announcement.objects.filter(is_active=True)[:5] if a.is_live]
        return Response({
            "announcements": AnnouncementSerializer(announcements, many=True).data,
            "categories": CategorySerializer(categories, many=True, context={"request": request}).data,
        })


class ContactMessageCreateView(generics.CreateAPIView):
    queryset = ContactMessage.objects.all()
    serializer_class = ContactMessageSerializer
    permission_classes = [AllowAny]
    throttle_scope = "contact"


class SiteConfigView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        from django.conf import settings
        return Response({
            "site_name": settings.SITE_NAME,
            "tagline": settings.SITE_TAGLINE,
            "support_email": settings.SUPPORT_EMAIL,
            "currency": settings.CURRENCY,
            "currency_symbol": settings.CURRENCY_SYMBOL,
            "free_shipping_threshold": settings.FREE_SHIPPING_THRESHOLD,
            "shipping_fee": settings.STANDARD_SHIPPING_FEE,
            "otp_length": settings.OTP_LENGTH,
        })
