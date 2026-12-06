from django.urls import path

from payments import views

app_name = "payments"

urlpatterns = [
    path("payments/order/<str:order_number>/", views.OrderPaymentView.as_view(), name="order-payment"),
    path("payments/order/<str:order_number>/select/", views.SelectPaymentMethodView.as_view(), name="select-method"),
]
