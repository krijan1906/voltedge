from functools import wraps

from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect
from django.urls import reverse
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_http_methods


def admin_required(view_func):
    @wraps(view_func)
    @login_required(login_url="/admin-panel/login/")
    def wrapper(request, *args, **kwargs):
        if not request.user.is_staff:
            return redirect("/")
        return view_func(request, *args, **kwargs)

    return wrapper


def admin_page(view_func):
    return ensure_csrf_cookie(admin_required(view_func))


def staff_login_page(view_func):
    @ensure_csrf_cookie
    def wrapper(request, *args, **kwargs):
        if request.user.is_authenticated and request.user.is_staff:
            return redirect("/admin-panel/")
        return view_func(request, *args, **kwargs)

    return wrapper
