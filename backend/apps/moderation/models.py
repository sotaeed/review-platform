from django.conf import settings
from django.db import models


class ComplaintStatus(models.TextChoices):
    PENDING = "PENDING", "Очікує розгляду"
    RESOLVED = "RESOLVED", "Задоволено (відгук приховано)"
    REJECTED = "REJECTED", "Відхилено"


class Complaint(models.Model):
    review = models.ForeignKey(
        "reviews.Review",
        on_delete=models.CASCADE,
        related_name="complaints",
    )
    reporter = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="filed_complaints",
    )
    reason = models.TextField()
    status = models.CharField(
        max_length=16,
        choices=ComplaintStatus.choices,
        default=ComplaintStatus.PENDING,
    )
    resolved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="resolved_complaints",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"Complaint #{self.id} on review #{self.review_id} [{self.status}]"
