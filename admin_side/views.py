from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db.models import Count, F, Q, Sum
from django.db.models.deletion import ProtectedError
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import generics, mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from admin_side.serializers import (
    AdminContactMessageSerializer, AdminOrderDetailSerializer, AdminOrderListSerializer,
    AdminUserSerializer, InventoryHistorySerializer, InventoryProductSerializer,
    StockAdjustSerializer,
)
from authentication.models import User
from core.models import Announcement, Banner, ContactMessage
from core.permissions import IsAdminUser
from core.serializers import AnnouncementSerializer, BannerSerializer
from core.validators import validate_image_upload
from orders.models import InventoryHistory, Order
from orders.services import adjust_stock, change_order_status
from payments.models import Payment
from payments.serializers import PaymentAdminSerializer
from products.models import Brand, Category, Product, ProductImage, Review
from products.serializers import (
    BrandSerializer, CategorySerializer, ProductDetailSerializer, ProductWriteSerializer, ReviewSerializer,
)

User = get_user_model()


class DashboardAPIView(APIView):
    permission_classes = [IsAdminUser]

    def get(self, request):
        now = timezone.now()
        week_ago = now - timedelta(days=6)
        orders = Order.objects.all()
        customers = User.objects.filter(is_staff=False)
        non_cancelled = orders.exclude(status=Order.STATUS_CANCELLED)
        paid_revenue = Payment.objects.filter(status=Payment.STATUS_PAID).aggregate(total=Sum("amount"))["total"] or 0
        gross_revenue = non_cancelled.aggregate(total=Sum("total"))["total"] or 0

        low_stock_qs = (
            Product.objects.filter(is_active=True, stock__gt=0, stock__lte=F("low_stock_threshold"))
            .select_related("category", "brand")
            .order_by("stock")
        )
        low_stock = [
            {
                "id": product.id, "name": product.name, "sku": product.sku,
                "stock": product.stock, "threshold": product.low_stock_threshold,
                "category": product.category.name,
            }
            for product in low_stock_qs[:8]
        ]
        out_of_stock = list(
            Product.objects.filter(is_active=True, stock=0).values("id", "name", "sku")[:8]
        )

        sales_map = {}
        labels = []
        for offset in range(6, -1, -1):
            day = (now - timedelta(days=offset)).date()
            key = day.isoformat()
            labels.append(day.strftime("%a"))
            sales_map[key] = {"date": key, "label": day.strftime("%a"), "revenue": 0.0, "orders": 0}
        recent_week_orders = non_cancelled.filter(created_at__gte=week_ago).only("created_at", "total")
        for order in recent_week_orders:
            key = timezone.localtime(order.created_at).date().isoformat()
            if key in sales_map:
                sales_map[key]["revenue"] += float(order.total)
                sales_map[key]["orders"] += 1

        top_products = (
            Product.objects.filter(is_active=True)
            .annotate(sold=Sum("order_items__quantity", filter=~Q(order_items__order__status=Order.STATUS_CANCELLED)))
            .filter(sold__gt=0)
            .order_by("-sold")[:5]
        )

        recent_orders = orders.select_related("user")[:8]
        recent_users = customers.select_related("profile")[:6]

        return Response({
            "cards": {
                "total_users": customers.count(),
                "total_products": Product.objects.filter(is_active=True).count(),
                "total_categories": Category.objects.filter(is_active=True).count(),
                "total_brands": Brand.objects.filter(is_active=True).count(),
                "total_orders": orders.count(),
                "pending_orders": orders.filter(status=Order.STATUS_PENDING).count(),
                "completed_orders": orders.filter(status=Order.STATUS_DELIVERED).count(),
                "cancelled_orders": orders.filter(status=Order.STATUS_CANCELLED).count(),
                "total_revenue": float(paid_revenue),
                "gross_order_value": float(gross_revenue),
                "low_stock": Product.objects.filter(is_active=True, stock__gt=0, stock__lte=F("low_stock_threshold")).count(),
                "out_of_stock": Product.objects.filter(is_active=True, stock=0).count(),
            },
            "sales_chart": [sales_map[key] for key in sales_map],
            "order_status": [
                {"label": label, "value": orders.filter(status=value).count()}
                for value, label in Order.STATUS_CHOICES
            ],
            "recent_orders": AdminOrderListSerializer(recent_orders, many=True).data,
            "recent_users": AdminUserSerializer(recent_users, many=True, context={"request": request}).data,
            "low_stock_products": low_stock,
            "out_of_stock_products": out_of_stock,
            "top_products": [
                {"id": p.id, "name": p.name, "sold": p.sold, "stock": p.stock, "price": float(p.price)}
                for p in top_products
            ],
        })


class ProductAdminViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAdminUser]
    queryset = Product.objects.select_related("brand", "category").prefetch_related("images", "specifications")
    lookup_field = "pk"
    pagination_class = None

    def get_serializer_class(self):
        if self.action == "retrieve":
            return ProductDetailSerializer
        return ProductWriteSerializer

    def get_queryset(self):
        qs = super().get_queryset()
        params = self.request.query_params
        search = params.get("search", "").strip()
        if search:
            qs = qs.filter(Q(name__icontains=search) | Q(sku__icontains=search) | Q(brand__name__icontains=search))
        if params.get("category"):
            qs = qs.filter(category_id=params["category"])
        if params.get("brand"):
            qs = qs.filter(brand_id=params["brand"])
        if params.get("is_active") in {"0", "1"}:
            qs = qs.filter(is_active=params["is_active"] == "1")
        if params.get("featured") in {"0", "1"}:
            qs = qs.filter(is_featured=params["featured"] == "1")
        stock_filter = params.get("stock")
        if stock_filter == "low":
            qs = qs.filter(stock__gt=0, stock__lte=5)
        elif stock_filter == "out":
            qs = qs.filter(stock=0)
        return qs.order_by("-created_at")

    def perform_create(self, serializer):
        product = serializer.save()
        if product.stock:
            InventoryHistory.objects.create(
                product=product, quantity_change=product.stock, previous_stock=0,
                new_stock=product.stock, reason="Initial stock", created_by=self.request.user,
            )

    def perform_update(self, serializer):
        previous_stock = serializer.instance.stock
        product = serializer.save()
        if product.stock != previous_stock:
            InventoryHistory.objects.create(
                product=product, quantity_change=product.stock - previous_stock,
                previous_stock=previous_stock, new_stock=product.stock,
                reason="Product edit", created_by=self.request.user,
            )

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        try:
            instance.delete()
        except ProtectedError:
            return Response(
                {"detail": "This product appears in existing orders and cannot be deleted. Deactivate it instead.",
                 "code": "product_protected"},
                status=status.HTTP_409_CONFLICT,
            )
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=["post"], url_path="images", parser_classes=[MultiPartParser, FormParser])
    def upload_image(self, request, pk=None):
        product = self.get_object()
        image_file = request.FILES.get("image")
        if not image_file:
            return Response({"detail": "Choose an image to upload."}, status=status.HTTP_400_BAD_REQUEST)
        try:
            validate_image_upload(image_file)
        except Exception as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        make_primary = str(request.data.get("is_primary", "")).lower() in {"1", "true", "on"}
        cover = request.FILES.get("cover") or image_file
        if str(request.data.get("set_as_cover", "")).lower() in {"1", "true", "on"}:
            product.image = cover
            product.save(update_fields=["image", "updated_at"])
        has_images = product.images.exists()
        image = ProductImage.objects.create(
            product=product, image=image_file,
            alt_text=request.data.get("alt_text", product.name)[:180],
            is_primary=make_primary or not has_images,
            display_order=product.images.count(),
        )
        from products.serializers import ProductImageSerializer
        return Response(ProductImageSerializer(image, context={"request": request}).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["delete"], url_path=r"images/(?P<image_id>\d+)")
    def delete_image(self, request, pk=None, image_id=None):
        product = self.get_object()
        image = get_object_or_404(ProductImage, pk=image_id, product=product)
        if image.image:
            image.image.delete(save=False)
        image.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=["post"], url_path=r"images/(?P<image_id>\d+)/primary")
    def set_primary_image(self, request, pk=None, image_id=None):
        product = self.get_object()
        image = get_object_or_404(ProductImage, pk=image_id, product=product)
        image.is_primary = True
        image.save(update_fields=["is_primary"])
        return Response({"detail": "Primary image updated."})


class CategoryAdminViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAdminUser]
    serializer_class = CategorySerializer
    pagination_class = None

    def get_queryset(self):
        qs = Category.objects.annotate(product_count=Count("products")).order_by("display_order", "name")
        search = self.request.query_params.get("search", "").strip()
        if search:
            qs = qs.filter(name__icontains=search)
        return qs

    def destroy(self, request, *args, **kwargs):
        try:
            return super().destroy(request, *args, **kwargs)
        except ProtectedError:
            return Response(
                {"detail": "This category has products. Move or delete those products first.", "code": "category_protected"},
                status=status.HTTP_409_CONFLICT,
            )


class BrandAdminViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAdminUser]
    serializer_class = BrandSerializer
    pagination_class = None

    def get_queryset(self):
        qs = Brand.objects.annotate(product_count=Count("products")).order_by("name")
        search = self.request.query_params.get("search", "").strip()
        if search:
            qs = qs.filter(name__icontains=search)
        return qs

    def destroy(self, request, *args, **kwargs):
        try:
            return super().destroy(request, *args, **kwargs)
        except ProtectedError:
            return Response(
                {"detail": "This brand has products. Move or delete those products first.", "code": "brand_protected"},
                status=status.HTTP_409_CONFLICT,
            )


class UserAdminViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.DestroyModelMixin, viewsets.GenericViewSet):
    permission_classes = [IsAdminUser]
    serializer_class = AdminUserSerializer

    def get_queryset(self):
        qs = (
            User.objects.select_related("profile")
            .annotate(
                order_count=Count("orders", distinct=True),
                total_spent=Sum("orders__total", filter=~Q(orders__status=Order.STATUS_CANCELLED)),
            )
            .order_by("-date_joined")
        )
        params = self.request.query_params
        search = params.get("search", "").strip()
        if search:
            qs = qs.filter(
                Q(email__icontains=search) | Q(first_name__icontains=search)
                | Q(last_name__icontains=search) | Q(profile__phone__icontains=search)
            )
        if params.get("is_active") in {"0", "1"}:
            qs = qs.filter(is_active=params["is_active"] == "1")
        if params.get("is_blocked") in {"0", "1"}:
            qs = qs.filter(profile__is_blocked=params["is_blocked"] == "1")
        if params.get("is_staff") in {"0", "1"}:
            qs = qs.filter(is_staff=params["is_staff"] == "1")
        return qs

    def destroy(self, request, *args, **kwargs):
        if not request.user.is_superuser:
            return Response(
                {"detail": "Only a superuser can delete accounts.", "code": "superuser_required"},
                status=status.HTTP_403_FORBIDDEN,
            )
        target = self.get_object()
        if target == request.user:
            return Response({"detail": "You cannot delete your own account."}, status=status.HTTP_400_BAD_REQUEST)
        if target.is_staff and not request.user.is_superuser:
            return Response({"detail": "Staff accounts can only be removed by a superuser."}, status=status.HTTP_403_FORBIDDEN)
        target.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=["post"])
    def activate(self, request, pk=None):
        user = self.get_object()
        user.is_active = True
        user.is_email_verified = True
        user.email_verified_at = user.email_verified_at or timezone.now()
        user.save(update_fields=["is_active", "is_email_verified", "email_verified_at"])
        return Response({"detail": f"{user.email} activated."})

    @action(detail=True, methods=["post"])
    def deactivate(self, request, pk=None):
        user = self.get_object()
        if user == request.user:
            return Response({"detail": "You cannot deactivate your own account."}, status=status.HTTP_400_BAD_REQUEST)
        if user.is_superuser and not request.user.is_superuser:
            return Response({"detail": "Only a superuser can deactivate a superuser."}, status=status.HTTP_403_FORBIDDEN)
        user.is_active = False
        user.save(update_fields=["is_active"])
        return Response({"detail": f"{user.email} deactivated."})

    @action(detail=True, methods=["post"])
    def block(self, request, pk=None):
        user = self.get_object()
        if user == request.user:
            return Response({"detail": "You cannot block your own account."}, status=status.HTTP_400_BAD_REQUEST)
        if user.is_superuser and not request.user.is_superuser:
            return Response({"detail": "Only a superuser can block a superuser."}, status=status.HTTP_403_FORBIDDEN)
        reason = request.data.get("reason", "Policy violation")
        user.profile.block(reason[:255])
        return Response({"detail": f"{user.email} blocked."})

    @action(detail=True, methods=["post"])
    def unblock(self, request, pk=None):
        user = self.get_object()
        user.profile.unblock()
        return Response({"detail": f"{user.email} unblocked."})


class OrderAdminViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.UpdateModelMixin, viewsets.GenericViewSet):
    permission_classes = [IsAdminUser]
    http_method_names = ["get", "patch", "head", "options"]

    def get_queryset(self):
        qs = Order.objects.select_related("user").prefetch_related("items", "payments").order_by("-created_at")
        params = self.request.query_params
        search = params.get("search", "").strip()
        if search:
            qs = qs.filter(
                Q(number__icontains=search) | Q(email__icontains=search)
                | Q(full_name__icontains=search) | Q(phone__icontains=search)
            )
        if params.get("status"):
            qs = qs.filter(status=params["status"])
        if params.get("payment_status"):
            qs = qs.filter(payment_status=params["payment_status"])
        if params.get("date"):
            qs = qs.filter(created_at__date=params["date"])
        return qs

    def get_serializer_class(self):
        if self.action == "list":
            return AdminOrderListSerializer
        return AdminOrderDetailSerializer

    def partial_update(self, request, *args, **kwargs):
        order = self.get_object()
        new_status = request.data.get("status")
        tracking = request.data.get("tracking_number")
        admin_note = request.data.get("admin_note")
        payment_status = request.data.get("payment_status")
        if payment_status and payment_status not in dict(Payment.STATUS_CHOICES):
            return Response(
                {"detail": "Invalid payment status.", "code": "invalid_payment_status"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            if new_status and new_status != order.status:
                change_order_status(
                    order, new_status, changed_by=request.user,
                    tracking_number=tracking or "",
                    note=admin_note or "",
                )
            elif tracking is not None or admin_note is not None:
                if tracking is not None:
                    order.tracking_number = str(tracking)[:80]
                if admin_note is not None:
                    order.admin_note = str(admin_note)[:2000]
                order.save(update_fields=["tracking_number", "admin_note", "updated_at"])
            if payment_status:
                self._sync_payment(order, payment_status, request.data.get("reference", ""))
        except Exception as exc:
            from rest_framework.exceptions import ValidationError
            if isinstance(exc, ValidationError):
                raise
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        order.refresh_from_db()
        order = Order.objects.prefetch_related("items", "payments").get(pk=order.pk)
        return Response(AdminOrderDetailSerializer(order, context={"request": request}).data)

    def _sync_payment(self, order, new_status, reference=""):
        if new_status not in dict(Payment.STATUS_CHOICES):
            from rest_framework.exceptions import ValidationError
            raise ValidationError({"detail": "Invalid payment status.", "code": "invalid_payment_status"})
        payment = order.payments.order_by("-created_at").first()
        if not payment:
            payment = Payment.objects.create(order=order, method=order.payment_method, amount=order.total)
        if new_status == Payment.STATUS_PAID:
            payment.mark_paid(reference=reference)
        elif new_status == Payment.STATUS_REFUNDED:
            payment.mark_refunded(reference=reference)
        else:
            payment.status = new_status
            payment.reference = reference or payment.reference
            payment.save(update_fields=["status", "reference", "updated_at"])
            Order.objects.filter(pk=order.pk).update(payment_status=new_status)


class PaymentAdminViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.UpdateModelMixin, viewsets.GenericViewSet):
    permission_classes = [IsAdminUser]
    serializer_class = PaymentAdminSerializer
    http_method_names = ["get", "patch", "head", "options"]

    def get_queryset(self):
        qs = Payment.objects.select_related("order").order_by("-created_at")
        params = self.request.query_params
        search = params.get("search", "").strip()
        if search:
            qs = qs.filter(Q(order__number__icontains=search) | Q(order__email__icontains=search))
        if params.get("status"):
            qs = qs.filter(status=params["status"])
        if params.get("method"):
            qs = qs.filter(method=params["method"])
        return qs

    def partial_update(self, request, *args, **kwargs):
        payment = self.get_object()
        new_status = request.data.get("status", payment.status)
        reference = request.data.get("reference", payment.reference)
        if new_status not in dict(Payment.STATUS_CHOICES):
            return Response({"detail": "Invalid payment status."}, status=status.HTTP_400_BAD_REQUEST)
        if new_status == Payment.STATUS_PAID:
            payment.mark_paid(reference=reference)
        elif new_status == Payment.STATUS_REFUNDED:
            payment.mark_refunded(reference=reference)
        else:
            payment.status = new_status
            payment.reference = reference
            payment.save(update_fields=["status", "reference", "updated_at"])
            Order.objects.filter(pk=payment.order_id).update(payment_status=new_status)
        payment.refresh_from_db()
        return Response(PaymentAdminSerializer(payment).data)


class InventoryView(generics.ListAPIView):
    permission_classes = [IsAdminUser]
    serializer_class = InventoryProductSerializer

    def get_queryset(self):
        qs = Product.objects.select_related("category", "brand").order_by("stock")
        params = self.request.query_params
        search = params.get("search", "").strip()
        if search:
            qs = qs.filter(Q(name__icontains=search) | Q(sku__icontains=search))
        state = params.get("status")
        if state == "out":
            qs = qs.filter(stock=0)
        elif state == "low":
            qs = qs.filter(stock__gt=0, stock__lte=F("low_stock_threshold"))
        elif state == "in":
            qs = qs.filter(stock__gt=F("low_stock_threshold"))
        return qs


class InventorySummaryView(APIView):
    permission_classes = [IsAdminUser]

    def get(self, request):
        products = Product.objects.filter(is_active=True)
        total_units = products.aggregate(total=Sum("stock"))["total"] or 0
        stock_value = sum(float(p.price) * p.stock for p in products.only("price", "stock"))
        return Response({
            "total_units": total_units,
            "stock_value": round(stock_value, 2),
            "low_stock": products.filter(stock__gt=0, stock__lte=F("low_stock_threshold")).count(),
            "out_of_stock": products.filter(stock=0).count(),
            "total_products": products.count(),
        })


class InventoryAdjustView(APIView):
    permission_classes = [IsAdminUser]

    def post(self, request):
        serializer = StockAdjustSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        product = get_object_or_404(Product, pk=serializer.validated_data["product_id"])
        try:
            product = adjust_stock(
                product, serializer.validated_data["quantity_change"],
                serializer.validated_data["reason"], user=request.user,
            )
        except Exception as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response({
            "detail": f"Stock updated to {product.stock}.",
            "product": InventoryProductSerializer(product).data,
        })


class InventoryHistoryView(generics.ListAPIView):
    permission_classes = [IsAdminUser]
    serializer_class = InventoryHistorySerializer

    def get_queryset(self):
        qs = InventoryHistory.objects.select_related("product", "order", "created_by").order_by("-created_at")
        params = self.request.query_params
        if params.get("product"):
            qs = qs.filter(product_id=params["product"])
        if params.get("search"):
            qs = qs.filter(Q(product__name__icontains=params["search"]) | Q(reason__icontains=params["search"]))
        return qs


class ReviewAdminViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.UpdateModelMixin, mixins.DestroyModelMixin, viewsets.GenericViewSet):
    permission_classes = [IsAdminUser]
    serializer_class = ReviewSerializer
    http_method_names = ["get", "patch", "delete", "head", "options"]

    def get_queryset(self):
        qs = Review.objects.select_related("user", "product").order_by("-created_at")
        params = self.request.query_params
        if params.get("is_approved") in {"0", "1"}:
            qs = qs.filter(is_approved=params["is_approved"] == "1")
        if params.get("search"):
            qs = qs.filter(Q(product__name__icontains=params["search"]) | Q(comment__icontains=params["search"]))
        return qs

    def partial_update(self, request, *args, **kwargs):
        review = self.get_object()
        if "is_approved" in request.data:
            review.is_approved = bool(request.data["is_approved"]) if isinstance(request.data["is_approved"], bool) else str(request.data["is_approved"]).lower() in {"1", "true", "yes"}
            review.save(update_fields=["is_approved", "updated_at"])
        return Response(ReviewSerializer(review).data)


class BannerAdminViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAdminUser]
    serializer_class = BannerSerializer
    queryset = Banner.objects.all().order_by("display_order", "-created_at")
    pagination_class = None
    parser_classes = [MultiPartParser, FormParser, JSONParser]


class AnnouncementAdminViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAdminUser]
    serializer_class = AnnouncementSerializer
    queryset = Announcement.objects.all()
    pagination_class = None


class ContactMessageAdminViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.UpdateModelMixin, mixins.DestroyModelMixin, viewsets.GenericViewSet):
    permission_classes = [IsAdminUser]
    serializer_class = AdminContactMessageSerializer
    queryset = ContactMessage.objects.all()
    http_method_names = ["get", "patch", "delete", "head", "options"]

    def get_queryset(self):
        qs = super().get_queryset()
        if self.request.query_params.get("status"):
            qs = qs.filter(status=self.request.query_params["status"])
        if self.request.query_params.get("search"):
            search = self.request.query_params["search"]
            qs = qs.filter(Q(name__icontains=search) | Q(email__icontains=search) | Q(subject__icontains=search))
        return qs
