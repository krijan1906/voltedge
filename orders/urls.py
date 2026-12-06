from django.urls import path

from orders import views

app_name = "orders"

urlpatterns = [
    path("orders/create/", views.CreateOrderView.as_view(), name="create"),
    path("orders/", views.OrderListView.as_view(), name="list"),
    path("orders/<str:number>/", views.OrderDetailView.as_view(), name="detail"),
    path("orders/<str:number>/cancel/", views.CancelOrderView.as_view(), name="cancel"),
]
