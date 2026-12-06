from django.urls import path

from client_site import views

app_name = "client_site"

urlpatterns = [
    path("", views.home, name="home"),
    path("products/", views.products, name="products"),
    path("products/<slug:slug>/", views.product_detail, name="product-detail"),
    path("categories/", views.categories, name="categories"),
    path("brands/", views.brands, name="brands"),
    path("about/", views.about, name="about"),
    path("contact/", views.contact, name="contact"),
    path("cart/", views.cart_page, name="cart"),
    path("checkout/", views.checkout_page, name="checkout"),
    path("order-success/<str:number>/", views.order_success_page, name="order-success"),
    path("dashboard/", views.dashboard_page, name="dashboard"),
    path("dashboard/orders/<str:number>/", views.dashboard_order_page, name="dashboard-order"),
    path("login/", views.login_page, name="login"),
    path("register/", views.register_page, name="register"),
    path("verify-otp/", views.verify_otp_page, name="verify-otp"),
    path("health/", views.health, name="health"),
]
