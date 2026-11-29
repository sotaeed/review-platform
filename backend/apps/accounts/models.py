from django.contrib.auth.models import AbstractUser
from django.db import models


class UserRole(models.TextChoices):
    USER = "USER", "Користувач"
    MODERATOR = "MODERATOR", "Модератор"
    ADMIN = "ADMIN", "Адміністратор"


class User(AbstractUser):
    email = models.EmailField(unique=True)
    role = models.CharField(
        max_length=20,
        choices=UserRole.choices,
        default=UserRole.USER,
    )
    is_blocked = models.BooleanField(default=False)

    @property
    def is_moderator_or_admin(self) -> bool:
        return self.is_superuser or self.role in (UserRole.MODERATOR, UserRole.ADMIN)

    def __str__(self) -> str:
        return f"{self.username} ({self.role})"
