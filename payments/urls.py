from django.urls import path

from payments import views

app_name = "payments"

urlpatterns = [
    path("payments/gateway/", views.GatewayInfoView.as_view(), name="gateway-info"),
    path("payments/order/<str:order_number>/", views.OrderPaymentView.as_view(), name="order-payment"),
    path("payments/order/<str:order_number>/select/", views.SelectPaymentMethodView.as_view(), name="select-method"),
    path("payments/order/<str:order_number>/esewa/", views.EsewaInitiateView.as_view(), name="esewa-initiate"),
    path("payments/esewa/success/<str:order_number>/", views.esewa_success, name="esewa-success"),
    path("payments/esewa/failure/<str:order_number>/", views.esewa_failure, name="esewa-failure"),
]
