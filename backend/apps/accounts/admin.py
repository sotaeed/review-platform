from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from apps.accounts.models import User


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    list_display = ("username", "email", "role", "is_blocked", "is_staff")
    list_filter = ("role", "is_blocked", "is_staff")
    fieldsets = UserAdmin.fieldsets + (
        ("Платформа відгуків", {"fields": ("role", "is_blocked")}),
    )
