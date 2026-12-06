from functools import wraps

from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_GET

from admin_side.decorators import staff_login_page


def page(view_func):
    return ensure_csrf_cookie(view_func)


def customer_required(view_func):
    @wraps(view_func)
    @login_required(login_url="/login/")
    def wrapper(request, *args, **kwargs):
        if request.user.is_staff:
            return redirect("/admin-panel/")
        return view_func(request, *args, **kwargs)

    return wrapper


def customer_page(view_func):
    return ensure_csrf_cookie(customer_required(view_func))


@page
def home(request):
    return render(request, "client/home.html", {"page_title": "Premium electronics", "active": "home"})


@page
def products(request):
    return render(request, "client/products.html", {"page_title": "All products", "active": "products"})


@page
def product_detail(request, slug):
    return render(request, "client/product_detail.html", {
        "page_title": "Product detail", "active": "products", "product_slug": slug,
    })


@page
def categories(request):
    return render(request, "client/categories.html", {"page_title": "Categories", "active": "categories"})


@page
def brands(request):
    return render(request, "client/brands.html", {"page_title": "Brands", "active": "brands"})


@page
def about(request):
    return render(request, "client/about.html", {"page_title": "About us", "active": "about"})


@page
def contact(request):
    return render(request, "client/contact.html", {"page_title": "Contact us", "active": "contact"})


@customer_page
def cart_page(request):
    return render(request, "client/cart.html", {"page_title": "Shopping cart", "active": "cart"})


@customer_page
def checkout_page(request):
    return render(request, "client/checkout.html", {"page_title": "Checkout", "active": "checkout"})


@customer_page
def order_success_page(request, number):
    return render(request, "client/order_success.html", {
        "page_title": "Order confirmed", "active": "orders", "order_number": number,
    })


@customer_page
def dashboard_page(request):
    return render(request, "client/dashboard.html", {"page_title": "My account", "active": "dashboard"})


@customer_page
def dashboard_order_page(request, number):
    return render(request, "client/order_detail.html", {
        "page_title": "Order detail", "active": "orders", "order_number": number,
    })


@staff_login_page
def login_page(request):
    if request.user.is_authenticated and request.user.is_staff:
        return redirect("/admin-panel/")
    if request.user.is_authenticated:
        return redirect("/dashboard/")
    return render(request, "auth/login.html", {"page_title": "Sign in", "next": request.GET.get("next", "")})


@staff_login_page
def register_page(request):
    if request.user.is_authenticated and request.user.is_staff:
        return redirect("/admin-panel/")
    if request.user.is_authenticated:
        return redirect("/dashboard/")
    return render(request, "auth/register.html", {"page_title": "Create account"})


@page
def verify_otp_page(request):
    if request.user.is_authenticated and request.user.is_email_verified:
        return redirect("/admin-panel/" if request.user.is_staff else "/dashboard/")
    pending = request.session.get("pending_email", "")
    return render(request, "auth/verify_otp.html", {
        "page_title": "Verify your email",
        "pending_email": pending,
        "otp_length": 4,
    })


@require_GET
def health(request):
    return render(request, "client/404.html", status=200)


def error_404(request, exception):
    return render(request, "client/404.html", status=404)


def error_500(request):
    return render(request, "client/500.html", status=500)
