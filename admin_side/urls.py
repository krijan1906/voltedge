from django.urls import include, path
from rest_framework.routers import DefaultRouter

from admin_side import views

app_name = "admin_side"

router = DefaultRouter()
router.register("products", views.ProductAdminViewSet, basename="product")
router.register("categories", views.CategoryAdminViewSet, basename="category")
router.register("brands", views.BrandAdminViewSet, basename="brand")
router.register("users", views.UserAdminViewSet, basename="user")
router.register("orders", views.OrderAdminViewSet, basename="order")
router.register("payments", views.PaymentAdminViewSet, basename="payment")
router.register("reviews", views.ReviewAdminViewSet, basename="review")
router.register("banners", views.BannerAdminViewSet, basename="banner")
router.register("announcements", views.AnnouncementAdminViewSet, basename="announcement")
router.register("contact-messages", views.ContactMessageAdminViewSet, basename="contact-message")

urlpatterns = [
    path("dashboard/", views.DashboardAPIView.as_view(), name="dashboard"),
    path("inventory/", views.InventoryView.as_view(), name="inventory"),
    path("inventory/summary/", views.InventorySummaryView.as_view(), name="inventory-summary"),
    path("inventory/adjust/", views.InventoryAdjustView.as_view(), name="inventory-adjust"),
    path("inventory/history/", views.InventoryHistoryView.as_view(), name="inventory-history"),
    path("", include(router.urls)),
]
