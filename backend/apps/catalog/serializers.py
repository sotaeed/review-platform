from rest_framework import serializers

from apps.catalog.models import CatalogObject, Category


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ("id", "name", "slug")


class CategoryCreateSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=100)
    slug = serializers.SlugField(max_length=120, required=False, allow_blank=True)


class CatalogObjectSerializer(serializers.ModelSerializer):
    category = CategorySerializer(read_only=True)
    created_by_username = serializers.CharField(source="created_by.username", read_only=True, default=None)

    class Meta:
        model = CatalogObject
        fields = (
            "id",
            "name",
            "description",
            "category",
            "location_or_url",
            "average_rating",
            "reviews_count",
            "created_by_username",
            "created_at",
        )


class CatalogObjectCreateSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=200)
    description = serializers.CharField()
    category_id = serializers.IntegerField()
    location_or_url = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")


class CatalogObjectUpdateSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=200, required=False)
    description = serializers.CharField(required=False)
    category_id = serializers.IntegerField(required=False)
    location_or_url = serializers.CharField(max_length=255, required=False, allow_blank=True)
