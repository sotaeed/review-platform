from apps.moderation.models import Complaint, ComplaintStatus
from apps.moderation.repositories import ComplaintRepository, UserBlocker
from apps.reviews.services import ReviewNotFoundError, ReviewService


class ModerationError(Exception):
    """Базова помилка домену moderation."""


class ModerationNotFoundError(ModerationError):
    """Скаргу, відгук або користувача не знайдено."""


class ModerationService:
    def __init__(
        self,
        complaints: ComplaintRepository,
        user_blocker: UserBlocker,
        review_service: ReviewService,
    ):
        self._complaints = complaints
        self._user_blocker = user_blocker
        self._review_service = review_service

    def create_complaint(self, review_id: int, reporter_id: int, reason: str) -> Complaint:
        cleaned_reason = reason.strip()
        if not cleaned_reason:
            raise ModerationError("Вкажіть причину скарги.")
        if self._complaints.exists_pending(review_id=review_id, reporter_id=reporter_id):
            raise ModerationError("Ви вже подали активну скаргу на цей відгук.")
        return self._complaints.add(
            review_id=review_id,
            reporter_id=reporter_id,
            reason=cleaned_reason,
        )

    def list_complaints(self, status_filter: str | None = None) -> list[Complaint]:
        return self._complaints.list_complaints(status_filter=status_filter)

    def resolve_complaint(
        self, complaint_id: int, moderator_id: int, action: str
    ) -> Complaint:
        complaint = self._complaints.get_by_id(complaint_id)
        if complaint is None:
            raise ModerationNotFoundError("Скаргу не знайдено.")
        if complaint.status != ComplaintStatus.PENDING:
            raise ModerationError("Цю скаргу вже розглянуто.")

        if action == "HIDE_REVIEW":
            try:
                self._review_service.hide_review(complaint.review_id)
            except ReviewNotFoundError as exc:
                raise ModerationNotFoundError(str(exc)) from exc
            return self._complaints.mark_status(
                complaint, ComplaintStatus.RESOLVED, moderator_id
            )

        if action == "REJECT":
            return self._complaints.mark_status(
                complaint, ComplaintStatus.REJECTED, moderator_id
            )

        raise ModerationError("Невідома дія модерації. Використовуйте HIDE_REVIEW або REJECT.")

    def set_user_blocked(self, target_user_id: int, moderator_id: int, is_blocked: bool):
        if target_user_id == moderator_id:
            raise ModerationError("Модератор не може заблокувати власний акаунт.")
        user = self._user_blocker.set_blocked(user_id=target_user_id, is_blocked=is_blocked)
        if user is None:
            raise ModerationNotFoundError("Користувача не знайдено.")
        return user
