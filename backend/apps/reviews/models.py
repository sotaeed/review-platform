from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from apps.reviews.entities import ReviewStatus


class Review(models.Model):
    STATUS_CHOICES = [
        (ReviewStatus.VISIBLE.value, "Видимий"),
        (ReviewStatus.HIDDEN.value, "Прихований"),
    ]

    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="reviews",
    )
    catalog_object = models.ForeignKey(
        "catalog.CatalogObject",
        on_delete=models.CASCADE,
        related_name="reviews",
    )
    rating = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)]
    )
    text = models.TextField()
    status = models.CharField(
        max_length=16,
        choices=STATUS_CHOICES,
        default=ReviewStatus.VISIBLE.value,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["author", "catalog_object"],
                name="unique_review_per_author_and_object",
            )
        ]

    def __str__(self) -> str:
        return f"Review #{self.id} ({self.rating}/5) by {self.author_id} on object {self.catalog_object_id}"
