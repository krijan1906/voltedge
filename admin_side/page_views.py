from django.shortcuts import redirect, render
from django.urls import reverse

from admin_side.decorators import admin_page, staff_login_page


@staff_login_page
def login_page(request):
    return render(request, "admin/login.html", {"page_title": "Admin sign in"})


@admin_page
def dashboard_page(request):
    return render(request, "admin/dashboard.html", {"page_title": "Dashboard", "active": "dashboard"})


@admin_page
def products_page(request):
    return render(request, "admin/products.html", {"page_title": "Products", "active": "products"})


@admin_page
def product_form_page(request, pk=None):
    return render(request, "admin/product_form.html", {
        "page_title": "Edit product" if pk else "Add product",
        "active": "products",
        "product_id": pk,
    })


@admin_page
def categories_page(request):
    return render(request, "admin/categories.html", {"page_title": "Categories", "active": "categories"})


@admin_page
def brands_page(request):
    return render(request, "admin/brands.html", {"page_title": "Brands", "active": "brands"})


@admin_page
def orders_page(request):
    return render(request, "admin/orders.html", {"page_title": "Orders", "active": "orders"})


@admin_page
def order_detail_page(request, pk):
    return render(request, "admin/order_detail.html", {"page_title": "Order detail", "active": "orders", "order_id": pk})


@admin_page
def users_page(request):
    return render(request, "admin/users.html", {"page_title": "Customers", "active": "users"})


@admin_page
def inventory_page(request):
    return render(request, "admin/inventory.html", {"page_title": "Inventory", "active": "inventory"})


@admin_page
def reviews_page(request):
    return render(request, "admin/reviews.html", {"page_title": "Reviews", "active": "reviews"})


@admin_page
def content_page(request):
    return render(request, "admin/content.html", {"page_title": "Site content", "active": "content"})


@admin_page
def messages_page(request):
    return render(request, "admin/messages.html", {"page_title": "Messages", "active": "messages"})


def admin_logout_page(request):
    return redirect("/")
