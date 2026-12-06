"""Small factories shared by the VoltEdge test suite.

This module intentionally does not start with ``test`` so Django's test
discovery treats it as a helper, not a test module.
"""
from decimal import Decimal

from authentication.models import Address, User, UserProfile
from cart.models import Cart, CartItem
from orders.models import Order, OrderItem
from payments.models import Payment
from products.models import Brand, Category, Product


def make_user(email="customer@example.com", password="Customer@12345", verified=True, staff=False, superuser=False, **extra):
    user = User.objects.create_user(
        email=email,
        password=password,
        first_name=extra.pop("first_name", "Test"),
        last_name=extra.pop("last_name", "Customer"),
        is_staff=staff,
        is_superuser=superuser,
        **extra,
    )
    if verified:
        user.mark_email_verified()
    UserProfile.objects.get_or_create(user=user)
    return user


def make_admin(email="admin@example.com", password="Admin@12345", superuser=True):
    return make_user(email=email, password=password, staff=True, superuser=superuser)


def make_category(name="Laptops", slug=None, **extra):
    return Category.objects.create(name=name, slug=slug or name.lower().replace(" ", "-"), **extra)


def make_brand(name="Volt", slug=None, **extra):
    return Brand.objects.create(name=name, slug=slug or name.lower().replace(" ", "-"), **extra)


def make_product(name="Test Laptop", sku="TEST-001", price="1200.00", discount_price=None,
                 stock=10, category=None, brand=None, is_active=True, is_featured=False, **extra):
    category = category or Category.objects.get_or_create(
        slug="test-category", defaults={"name": "Test Category"}
    )[0]
    brand = brand or Brand.objects.get_or_create(
        slug="test-brand", defaults={"name": "Test Brand"}
    )[0]
    return Product.objects.create(
        name=name,
        sku=sku,
        category=category,
        brand=brand,
        price=Decimal(str(price)),
        discount_price=Decimal(str(discount_price)) if discount_price is not None else None,
        stock=stock,
        is_active=is_active,
        is_featured=is_featured,
        short_description=extra.pop("short_description", "A dependable piece of test hardware."),
        description=extra.pop("description", "Full product description used in automated tests."),
        **extra,
    )


def make_address(user, **extra):
    defaults = {
        "label": "Home",
        "full_name": f"{user.first_name} {user.last_name}".strip(),
        "phone": "+977 9801234567",
        "address_line1": "123 Test Avenue",
        "city": "Kathmandu",
        "state": "Bagmati",
        "postal_code": "44600",
        "country": "Nepal",
        "is_default": True,
    }
    defaults.update(extra)
    return Address.objects.create(user=user, **defaults)


def add_to_cart(user, product, quantity=1):
    cart, _ = Cart.objects.get_or_create(user=user)
    item, _ = CartItem.objects.get_or_create(cart=cart, product=product, defaults={"quantity": quantity})
    if item.quantity != quantity:
        item.quantity = quantity
        item.save(update_fields=["quantity", "updated_at"])
    return item


def make_order(user, product=None, quantity=1, status=Order.STATUS_PENDING,
               payment_status=Order.PAYMENT_PENDING, with_item=True, **extra):
    product = product or make_product()
    unit_price = product.effective_price
    subtotal = unit_price * quantity
    order = Order.objects.create(
        user=user,
        email=user.email,
        full_name=user.full_name,
        phone="+977 9801234567",
        address_line1="123 Test Avenue",
        city="Kathmandu",
        state="Bagmati",
        postal_code="44600",
        country="Nepal",
        subtotal=subtotal,
        shipping_fee=Decimal("0.00"),
        total=subtotal,
        status=status,
        payment_status=payment_status,
        payment_method="cod",
        **extra,
    )
    if with_item:
        OrderItem.objects.create(
            order=order,
            product=product,
            product_name=product.name,
            sku=product.sku,
            image=product.image.name if product.image else "",
            unit_price=unit_price,
            original_price=product.price,
            quantity=quantity,
            line_total=unit_price * quantity,
        )
    Payment.objects.create(order=order, method="cod", amount=order.total, status=payment_status)
    return order
