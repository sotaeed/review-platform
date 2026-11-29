from django.contrib import admin

from apps.moderation.models import Complaint


@admin.register(Complaint)
class ComplaintAdmin(admin.ModelAdmin):
    list_display = ("id", "review", "reporter", "status", "resolved_by", "created_at")
    list_filter = ("status",)
    search_fields = ("reason", "reporter__username")
