from django.urls import path

from core import views

app_name = "core"

urlpatterns = [
    path("home/", views.HomeAPIView.as_view(), name="home-data"),
    path("chrome/", views.ChromeView.as_view(), name="chrome"),
    path("contact/", views.ContactMessageCreateView.as_view(), name="contact"),
    path("config/", views.SiteConfigView.as_view(), name="config"),
]
