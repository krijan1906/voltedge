from django.urls import include, path
from rest_framework.routers import DefaultRouter

from products import views

app_name = "products"

router = DefaultRouter()
router.register("products", views.ProductViewSet, basename="product")
router.register("categories", views.CategoryViewSet, basename="category")
router.register("brands", views.BrandViewSet, basename="brand")

urlpatterns = [
    path("products/<slug:slug>/reviews/", views.ProductReviewView.as_view(), name="product-reviews"),
    path("", include(router.urls)),
]
