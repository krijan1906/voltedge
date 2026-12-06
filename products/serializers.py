from decimal import Decimal

from django.db.models import Avg, Count, Q
from rest_framework import serializers

from core.validators import validate_image_upload
from products.models import Brand, Category, Product, ProductImage, ProductSpecification, Review


def image_url(obj, request, field="image"):
    image = getattr(obj, field, None)
    if not image:
        return None
    return request.build_absolute_uri(image.url) if request else image.url


class CategorySerializer(serializers.ModelSerializer):
    image_url = serializers.SerializerMethodField()
    product_count = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = Category
        fields = ["id", "name", "slug", "description", "image", "image_url", "icon", "parent", "is_active", "display_order", "product_count"]
        read_only_fields = ["id"]
        extra_kwargs = {"image": {"write_only": True, "required": False}}

    def get_image_url(self, obj):
        return image_url(obj, self.context.get("request"))

    def validate_image(self, value):
        if value:
            validate_image_upload(value)
        return value


class CategorySimpleSerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ["id", "name", "slug"]


class BrandSerializer(serializers.ModelSerializer):
    logo_url = serializers.SerializerMethodField()
    product_count = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = Brand
        fields = ["id", "name", "slug", "description", "logo", "logo_url", "website", "is_active", "product_count"]
        read_only_fields = ["id"]
        extra_kwargs = {"logo": {"write_only": True, "required": False}}

    def get_logo_url(self, obj):
        return image_url(obj, self.context.get("request"), "logo")

    def validate_logo(self, value):
        if value:
            validate_image_upload(value)
        return value


class BrandSimpleSerializer(serializers.ModelSerializer):
    class Meta:
        model = Brand
        fields = ["id", "name", "slug"]


class ProductImageSerializer(serializers.ModelSerializer):
    image_url = serializers.SerializerMethodField()

    class Meta:
        model = ProductImage
        fields = ["id", "image", "image_url", "alt_text", "is_primary", "display_order"]
        extra_kwargs = {"image": {"write_only": True}}

    def get_image_url(self, obj):
        return image_url(obj, self.context.get("request"))

    def validate_image(self, value):
        validate_image_upload(value)
        return value


class ProductSpecificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductSpecification
        fields = ["id", "name", "value", "display_order"]


class ProductCardSerializer(serializers.ModelSerializer):
    brand = BrandSimpleSerializer(read_only=True)
    category = CategorySimpleSerializer(read_only=True)
    image_url = serializers.SerializerMethodField()
    price = serializers.DecimalField(max_digits=12, decimal_places=2, coerce_to_string=False)
    discount_price = serializers.DecimalField(max_digits=12, decimal_places=2, coerce_to_string=False, allow_null=True)
    effective_price = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True, coerce_to_string=False)
    discount_percent = serializers.IntegerField(read_only=True)
    rating = serializers.FloatField(read_only=True)
    in_stock = serializers.BooleanField(read_only=True)
    stock_status = serializers.CharField(read_only=True)

    class Meta:
        model = Product
        fields = [
            "id", "name", "slug", "sku", "brand", "category", "short_description",
            "price", "discount_price", "effective_price", "discount_percent",
            "image_url", "stock", "stock_status", "in_stock", "rating", "review_count",
            "is_featured", "created_at",
        ]

    def get_image_url(self, obj):
        request = self.context.get("request")
        image = obj.primary_image()
        if not image:
            return None
        return request.build_absolute_uri(image.url) if request else image.url


class ProductDetailSerializer(ProductCardSerializer):
    images = ProductImageSerializer(many=True, read_only=True)
    specifications = ProductSpecificationSerializer(many=True, read_only=True)
    related = serializers.SerializerMethodField()

    class Meta(ProductCardSerializer.Meta):
        fields = ProductCardSerializer.Meta.fields + [
            "description", "warranty", "color", "images", "specifications", "related", "views_count",
            "low_stock_threshold", "sold_count",
        ]

    def get_related(self, obj):
        products = (
            Product.objects.filter(is_active=True, category=obj.category)
            .exclude(pk=obj.pk)
            .select_related("brand", "category")
            .prefetch_related("images")[:4]
        )
        return ProductCardSerializer(products, many=True, context=self.context).data

    def to_representation(self, instance):
        data = super().to_representation(instance)
        # Ensure the main image appears in the gallery response even when no
        # ProductImage rows exist.
        if not data["images"] and instance.image:
            request = self.context.get("request")
            data["images"] = [{
                "id": None,
                "image": None,
                "image_url": request.build_absolute_uri(instance.image.url) if request else instance.image.url,
                "alt_text": instance.name,
                "is_primary": True,
                "display_order": 0,
            }]
        return data


class ProductWriteSerializer(serializers.ModelSerializer):
    specifications = serializers.JSONField(write_only=True, required=False)
    image_url = serializers.SerializerMethodField()
    category_name = serializers.CharField(source="category.name", read_only=True)
    brand_name = serializers.CharField(source="brand.name", read_only=True)

    class Meta:
        model = Product
        fields = [
            "id", "name", "slug", "sku", "category", "category_name", "brand", "brand_name",
            "short_description", "description", "price", "discount_price", "stock",
            "low_stock_threshold", "image", "image_url", "warranty", "color", "is_active",
            "is_featured", "created_at", "updated_at", "specifications",
        ]
        read_only_fields = ["id", "slug", "created_at", "updated_at", "image_url"]

    def get_image_url(self, obj):
        return image_url(obj, self.context.get("request"))

    def validate_image(self, value):
        if value:
            validate_image_upload(value)
        return value

    def validate_sku(self, value):
        value = value.strip().upper()
        qs = Product.objects.filter(sku=value)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("This SKU is already used by another product.")
        return value

    def validate(self, attrs):
        price = attrs.get("price", getattr(self.instance, "price", None))
        discount = attrs.get("discount_price", getattr(self.instance, "discount_price", None))
        if discount is not None and price is not None and discount >= price:
            raise serializers.ValidationError({"discount_price": "Discount price must be lower than the regular price."})
        specs = attrs.get("specifications")
        if specs is not None:
            if not isinstance(specs, list):
                raise serializers.ValidationError({"specifications": "Provide a list of {name, value} objects."})
            cleaned = []
            for item in specs:
                if not isinstance(item, dict):
                    raise serializers.ValidationError({"specifications": "Each specification must be an object."})
                name = str(item.get("name", "")).strip()
                value = str(item.get("value", "")).strip()
                if name and value:
                    cleaned.append({"name": name[:100], "value": value[:255]})
            attrs["specifications"] = cleaned
        return attrs

    def _save_specs(self, product, specs):
        if specs is None:
            return
        product.specifications.all().delete()
        ProductSpecification.objects.bulk_create(
            [ProductSpecification(product=product, name=item["name"], value=item["value"], display_order=i)
             for i, item in enumerate(specs)]
        )

    def create(self, validated_data):
        specs = validated_data.pop("specifications", None)
        product = Product.objects.create(**validated_data)
        self._save_specs(product, specs)
        return product

    def update(self, instance, validated_data):
        specs = validated_data.pop("specifications", None)
        for field, value in validated_data.items():
            setattr(instance, field, value)
        instance.save()
        self._save_specs(instance, specs)
        return instance


class ReviewSerializer(serializers.ModelSerializer):
    user_name = serializers.SerializerMethodField()
    product_name = serializers.CharField(source="product.name", read_only=True)
    product_slug = serializers.CharField(source="product.slug", read_only=True)

    class Meta:
        model = Review
        fields = ["id", "product", "product_name", "product_slug", "user", "user_name", "rating", "title", "comment", "is_approved", "created_at"]
        read_only_fields = ["id", "product", "user", "user_name", "product_name", "product_slug", "is_approved", "created_at"]

    def get_user_name(self, obj):
        name = obj.user.first_name or "Customer"
        return f"{name} {obj.user.last_name[:1]}."


class ReviewCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Review
        fields = ["rating", "title", "comment"]

    def validate_rating(self, value):
        if not 1 <= value <= 5:
            raise serializers.ValidationError("Rating must be between 1 and 5.")
        return value

    def validate_comment(self, value):
        value = value.strip()
        if len(value) < 5:
            raise serializers.ValidationError("Please write at least 5 characters.")
        return value
