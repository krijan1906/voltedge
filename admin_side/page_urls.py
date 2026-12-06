from django.urls import path

from admin_side import page_views

app_name = "admin_pages"

urlpatterns = [
    path("login/", page_views.login_page, name="login"),
    path("", page_views.dashboard_page, name="dashboard"),
    path("products/", page_views.products_page, name="products"),
    path("products/new/", page_views.product_form_page, name="product-create"),
    path("products/<int:pk>/edit/", page_views.product_form_page, name="product-edit"),
    path("categories/", page_views.categories_page, name="categories"),
    path("brands/", page_views.brands_page, name="brands"),
    path("orders/", page_views.orders_page, name="orders"),
    path("orders/<int:pk>/", page_views.order_detail_page, name="order-detail"),
    path("users/", page_views.users_page, name="users"),
    path("inventory/", page_views.inventory_page, name="inventory"),
    path("reviews/", page_views.reviews_page, name="reviews"),
    path("content/", page_views.content_page, name="content"),
    path("messages/", page_views.messages_page, name="messages"),
]
