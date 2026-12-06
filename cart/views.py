from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from cart.models import Cart, CartItem, Wishlist, WishlistItem
from cart.serializers import CartSerializer, WishlistItemSerializer
from core.permissions import IsVerifiedUser
from products.models import Product


def get_cart(user):
    cart, _ = Cart.objects.get_or_create(user=user)
    return cart


def get_wishlist(user):
    wishlist, _ = Wishlist.objects.get_or_create(user=user)
    return wishlist


class CartView(APIView):
    permission_classes = [IsVerifiedUser]

    def get(self, request):
        return Response(CartSerializer(get_cart(request.user)).data)

    def delete(self, request):
        cart = get_cart(request.user)
        cart.items.all().delete()
        return Response(CartSerializer(cart).data)


class AddToCartView(APIView):
    permission_classes = [IsVerifiedUser]

    def post(self, request):
        product_id = request.data.get("product_id")
        try:
            quantity = int(request.data.get("quantity", 1))
        except (TypeError, ValueError):
            return Response({"detail": "Quantity must be a number."}, status=status.HTTP_400_BAD_REQUEST)
        if quantity < 1:
            return Response({"detail": "Quantity must be at least 1."}, status=status.HTTP_400_BAD_REQUEST)
        product = get_object_or_404(Product, pk=product_id, is_active=True)
        if product.stock <= 0:
            return Response({"detail": "This product is out of stock.", "code": "out_of_stock"}, status=status.HTTP_400_BAD_REQUEST)
        cart = get_cart(request.user)
        with transaction.atomic():
            item = (
                CartItem.objects.select_for_update()
                .filter(cart=cart, product=product)
                .first()
            )
            new_quantity = (item.quantity if item else 0) + quantity
            if new_quantity > product.stock:
                return Response(
                    {
                        "detail": f"Only {product.stock} unit{'s' if product.stock != 1 else ''} available.",
                        "code": "insufficient_stock",
                        "available": product.stock,
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if item:
                item.quantity = new_quantity
                item.save(update_fields=["quantity", "updated_at"])
                created = False
            else:
                CartItem.objects.create(cart=cart, product=product, quantity=new_quantity)
                created = True
        cart.refresh_from_db()
        return Response(
            {"detail": f"{product.name} added to cart.", "cart": CartSerializer(cart).data},
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )


class UpdateCartItemView(APIView):
    permission_classes = [IsVerifiedUser]

    def patch(self, request, pk):
        try:
            quantity = int(request.data.get("quantity"))
        except (TypeError, ValueError):
            return Response({"detail": "Quantity must be a number."}, status=status.HTTP_400_BAD_REQUEST)
        cart = get_cart(request.user)
        item = cart.items.select_related("product").filter(pk=pk).first()
        if not item:
            return Response({"detail": "Cart item not found."}, status=status.HTTP_404_NOT_FOUND)
        if quantity < 1:
            return Response({"detail": "Quantity must be at least 1. Use remove to delete the item."}, status=status.HTTP_400_BAD_REQUEST)
        product = Product.objects.get(pk=item.product_id)
        if quantity > product.stock:
            return Response(
                {
                    "detail": f"Only {product.stock} unit{'s' if product.stock != 1 else ''} available.",
                    "code": "insufficient_stock",
                    "available": product.stock,
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        item.quantity = quantity
        item.save(update_fields=["quantity", "updated_at"])
        return Response({"detail": "Cart updated.", "cart": CartSerializer(cart).data})


class RemoveCartItemView(APIView):
    permission_classes = [IsVerifiedUser]

    def delete(self, request, pk):
        cart = get_cart(request.user)
        deleted, _ = cart.items.filter(pk=pk).delete()
        if not deleted:
            return Response({"detail": "Cart item not found."}, status=status.HTTP_404_NOT_FOUND)
        return Response({"detail": "Item removed from cart.", "cart": CartSerializer(cart).data})


class WishlistView(APIView):
    permission_classes = [IsVerifiedUser]

    def get(self, request):
        wishlist = get_wishlist(request.user)
        items = wishlist.items.select_related("product", "product__brand", "product__category").prefetch_related("product__images")
        return Response(WishlistItemSerializer(items, many=True).data)


class WishlistToggleView(APIView):
    permission_classes = [IsVerifiedUser]

    def post(self, request):
        product_id = request.data.get("product_id")
        product = get_object_or_404(Product, pk=product_id, is_active=True)
        wishlist = get_wishlist(request.user)
        item = WishlistItem.objects.filter(wishlist=wishlist, product=product).first()
        if item:
            item.delete()
            return Response({"detail": "Removed from wishlist.", "wishlisted": False})
        WishlistItem.objects.create(wishlist=wishlist, product=product)
        return Response({"detail": "Added to wishlist.", "wishlisted": True}, status=status.HTTP_201_CREATED)


class WishlistRemoveView(APIView):
    permission_classes = [IsVerifiedUser]

    def delete(self, request, product_id):
        wishlist = get_wishlist(request.user)
        deleted, _ = wishlist.items.filter(product_id=product_id).delete()
        if not deleted:
            return Response({"detail": "Product is not in your wishlist."}, status=status.HTTP_404_NOT_FOUND)
        return Response({"detail": "Removed from wishlist."})


class WishlistIdsView(APIView):
    permission_classes = [IsVerifiedUser]

    def get(self, request):
        return Response({"product_ids": list(get_wishlist(request.user).items.values_list("product_id", flat=True))})
