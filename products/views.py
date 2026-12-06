from django.db.models import Count, F, Q
from django.db.models.functions import Coalesce
from django.shortcuts import get_object_or_404
from rest_framework import status, viewsets
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from core.permissions import IsVerifiedUser
from products.models import Brand, Category, Product, Review
from products.serializers import (
    BrandSerializer, CategorySerializer, ProductCardSerializer, ProductDetailSerializer,
    ReviewCreateSerializer, ReviewSerializer,
)


class ProductViewSet(viewsets.ReadOnlyModelViewSet):
    """Public catalog. Filtering is applied to effective (sale) prices."""

    permission_classes = [AllowAny]
    lookup_field = "slug"

    def get_queryset(self):
        qs = (
            Product.objects.filter(is_active=True)
            .select_related("brand", "category")
            .prefetch_related("images", "specifications")
            .annotate(order_count=Count("order_items"), effective_sort=Coalesce("discount_price", "price"))
        )
        params = self.request.query_params
        search = params.get("search", "").strip()
        if search:
            qs = qs.filter(
                Q(name__icontains=search)
                | Q(brand__name__icontains=search)
                | Q(category__name__icontains=search)
                | Q(short_description__icontains=search)
                | Q(sku__icontains=search)
            )
        category = params.get("category", "").strip()
        if category:
            qs = qs.filter(Q(category__slug=category) | Q(category__parent__slug=category))
        brand = params.get("brand", "").strip()
        if brand:
            qs = qs.filter(brand__slug=brand)
        try:
            if params.get("min_price"):
                qs = qs.filter(effective_sort__gte=params["min_price"])
            if params.get("max_price"):
                qs = qs.filter(effective_sort__lte=params["max_price"])
        except (TypeError, ValueError):
            pass
        availability = params.get("availability", "")
        if availability == "in_stock":
            qs = qs.filter(stock__gt=0)
        elif availability == "out_of_stock":
            qs = qs.filter(stock=0)
        elif availability == "low_stock":
            qs = qs.filter(stock__gt=0, stock__lte=F("low_stock_threshold"))
        if params.get("featured") in {"1", "true", "True"}:
            qs = qs.filter(is_featured=True)
        if params.get("discounted") in {"1", "true", "True"}:
            qs = qs.filter(discount_price__isnull=False)
        ordering = params.get("ordering", "newest")
        ordering_map = {
            "newest": "-created_at",
            "oldest": "created_at",
            "price_low": "effective_sort",
            "price_high": "-effective_sort",
            "name": "name",
            "name_desc": "-name",
            "rating": "-rating_cache",
            "popular": "-order_count",
        }
        return qs.order_by(ordering_map.get(ordering, "-created_at"))

    def get_serializer_class(self):
        return ProductDetailSerializer if self.action == "retrieve" else ProductCardSerializer

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        Product.objects.filter(pk=instance.pk).update(views_count=F("views_count") + 1)
        instance.refresh_from_db(fields=["views_count"])
        serializer = self.get_serializer(instance)
        return Response(serializer.data)


class CategoryViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [AllowAny]
    lookup_field = "slug"
    serializer_class = CategorySerializer

    def get_queryset(self):
        return (
            Category.objects.filter(is_active=True)
            .annotate(product_count=Count("products", filter=Q(products__is_active=True)))
            .order_by("display_order", "name")
        )


class BrandViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [AllowAny]
    lookup_field = "slug"
    serializer_class = BrandSerializer

    def get_queryset(self):
        return (
            Brand.objects.filter(is_active=True)
            .annotate(product_count=Count("products", filter=Q(products__is_active=True)))
            .order_by("name")
        )


class ProductReviewView(APIView):
    """List approved reviews, or submit a new review (moderated)."""

    def get_permissions(self):
        if self.request.method == "POST":
            return [IsVerifiedUser()]
        return [AllowAny()]

    def get(self, request, slug):
        product = get_object_or_404(Product, slug=slug, is_active=True)
        reviews = product.reviews.filter(is_approved=True).select_related("user", "product")
        return Response(ReviewSerializer(reviews, many=True).data)

    def post(self, request, slug):
        product = get_object_or_404(Product, slug=slug, is_active=True)
        if Review.objects.filter(product=product, user=request.user).exists():
            return Response(
                {"detail": "You have already reviewed this product.", "code": "review_exists"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        serializer = ReviewCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        review = serializer.save(product=product, user=request.user, is_approved=False)
        return Response(
            {
                "detail": "Thanks! Your review is awaiting moderation.",
                "review": ReviewSerializer(review).data,
            },
            status=status.HTTP_201_CREATED,
        )
