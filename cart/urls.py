from django.urls import path

from cart import views

app_name = "cart"

urlpatterns = [
    path("cart/", views.CartView.as_view(), name="detail"),
    path("cart/add/", views.AddToCartView.as_view(), name="add"),
    path("cart/update/<int:pk>/", views.UpdateCartItemView.as_view(), name="update"),
    path("cart/remove/<int:pk>/", views.RemoveCartItemView.as_view(), name="remove"),
    path("wishlist/", views.WishlistView.as_view(), name="wishlist"),
    path("wishlist/toggle/", views.WishlistToggleView.as_view(), name="wishlist-toggle"),
    path("wishlist/remove/<int:product_id>/", views.WishlistRemoveView.as_view(), name="wishlist-remove"),
    path("wishlist/ids/", views.WishlistIdsView.as_view(), name="wishlist-ids"),
]
