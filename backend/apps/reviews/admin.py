from django.contrib import admin

from apps.reviews.models import Review


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ("id", "catalog_object", "author", "rating", "status", "created_at")
    list_filter = ("status", "rating")
    search_fields = ("text", "author__username", "catalog_object__name")
