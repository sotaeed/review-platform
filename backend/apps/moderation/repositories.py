from abc import ABC, abstractmethod
from django.utils import timezone

from apps.accounts.repositories import DjangoUserRepository
from apps.moderation.models import Complaint, ComplaintStatus


class ComplaintRepository(ABC):
    @abstractmethod
    def add(self, review_id: int, reporter_id: int, reason: str) -> Complaint: ...

    @abstractmethod
    def exists_pending(self, review_id: int, reporter_id: int) -> bool: ...

    @abstractmethod
    def get_by_id(self, complaint_id: int) -> Complaint | None: ...

    @abstractmethod
    def list_complaints(self, status_filter: str | None = None) -> list[Complaint]: ...

    @abstractmethod
    def mark_status(
        self, complaint: Complaint, status: str, moderator_id: int
    ) -> Complaint: ...


class UserBlocker(ABC):
    """Вузький інтерфейс блокування користувача (SOLID: ISP/DIP)."""

    @abstractmethod
    def set_blocked(self, user_id: int, is_blocked: bool): ...


class DjangoComplaintRepository(ComplaintRepository):
    def add(self, review_id: int, reporter_id: int, reason: str) -> Complaint:
        complaint = Complaint.objects.create(
            review_id=review_id,
            reporter_id=reporter_id,
            reason=reason,
            status=ComplaintStatus.PENDING,
        )
        return self.get_by_id(complaint.id)

    def exists_pending(self, review_id: int, reporter_id: int) -> bool:
        return Complaint.objects.filter(
            review_id=review_id,
            reporter_id=reporter_id,
            status=ComplaintStatus.PENDING,
        ).exists()

    def get_by_id(self, complaint_id: int) -> Complaint | None:
        return (
            Complaint.objects.select_related(
                "review",
                "review__author",
                "review__catalog_object",
                "reporter",
                "resolved_by",
            )
            .filter(id=complaint_id)
            .first()
        )

    def list_complaints(self, status_filter: str | None = None) -> list[Complaint]:
        qs = Complaint.objects.select_related(
            "review",
            "review__author",
            "review__catalog_object",
            "reporter",
            "resolved_by",
        )
        if status_filter:
            qs = qs.filter(status=status_filter.upper())
        return list(qs)

    def mark_status(
        self, complaint: Complaint, status: str, moderator_id: int
    ) -> Complaint:
        complaint.status = status
        complaint.resolved_by_id = moderator_id
        complaint.resolved_at = timezone.now()
        complaint.save(update_fields=["status", "resolved_by", "resolved_at"])
        return self.get_by_id(complaint.id)


class DjangoUserBlocker(UserBlocker):
    def __init__(self):
        self._users = DjangoUserRepository()

    def set_blocked(self, user_id: int, is_blocked: bool):
        return self._users.set_blocked(user_id=user_id, is_blocked=is_blocked)
