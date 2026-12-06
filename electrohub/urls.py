from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

from client_site import views as client_views

urlpatterns = [
    path("django-admin/", admin.site.urls),
    path("api/auth/", include("authentication.urls")),
    path("api/", include("products.urls")),
    path("api/", include("cart.urls")),
    path("api/", include("orders.urls")),
    path("api/", include("payments.urls")),
    path("api/", include("core.urls")),
    path("api/admin/", include("admin_side.urls")),
    path("admin-panel/", include("admin_side.page_urls")),
    path("", include("client_site.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

handler404 = "client_site.views.error_404"
handler500 = "client_site.views.error_500"
