from django.contrib import admin

from apps.catalog.models import CatalogObject, Category


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "slug")
    prepopulated_fields = {"slug": ("name",)}


@admin.register(CatalogObject)
class CatalogObjectAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "category", "average_rating", "reviews_count", "created_at")
    list_filter = ("category",)
    search_fields = ("name", "description")
