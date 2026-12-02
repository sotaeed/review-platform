from dataclasses import dataclass
from datetime import datetime, timezone

import pytest

from apps.moderation.models import ComplaintStatus
from apps.moderation.repositories import ComplaintRepository, UserBlocker
from apps.moderation.services import (
    ModerationError,
    ModerationNotFoundError,
    ModerationService,
)
from apps.reviews.entities import ReviewStatus
from apps.reviews.services import ReviewService
from tests.unit.test_review_service import FakeRatingUpdater, InMemoryReviewRepository


pytestmark = pytest.mark.unit


@dataclass
class FakeComplaint:
    id: int
    review_id: int
    reporter_id: int
    reason: str
    status: str = ComplaintStatus.PENDING
    resolved_by_id: int | None = None
    resolved_at: datetime | None = None


@dataclass
class FakeBlockedUser:
    id: int
    username: str
    is_blocked: bool = False


class InMemoryComplaintRepository(ComplaintRepository):
    def __init__(self):
        self._items: dict[int, FakeComplaint] = {}
        self._next_id = 1

    def add(self, review_id: int, reporter_id: int, reason: str):
        complaint = FakeComplaint(
            id=self._next_id,
            review_id=review_id,
            reporter_id=reporter_id,
            reason=reason,
            status=ComplaintStatus.PENDING,
        )
        self._items[self._next_id] = complaint
        self._next_id += 1
        return complaint

    def exists_pending(self, review_id: int, reporter_id: int) -> bool:
        return any(
            c.review_id == review_id
            and c.reporter_id == reporter_id
            and c.status == ComplaintStatus.PENDING
            for c in self._items.values()
        )

    def get_by_id(self, complaint_id: int):
        return self._items.get(complaint_id)

    def list_complaints(self, status_filter: str | None = None):
        items = list(self._items.values())
        if status_filter:
            target = status_filter.upper()
            items = [c for c in items if c.status == target]
        return items

    def mark_status(self, complaint, status: str, moderator_id: int):
        complaint.status = status
        complaint.resolved_by_id = moderator_id
        complaint.resolved_at = datetime.now(timezone.utc)
        self._items[complaint.id] = complaint
        return complaint


class FakeUserBlocker(UserBlocker):
    def __init__(self, users: dict[int, FakeBlockedUser] | None = None):
        self.users = users or {
            1: FakeBlockedUser(id=1, username="author1"),
            2: FakeBlockedUser(id=2, username="reporter2"),
            99: FakeBlockedUser(id=99, username="moderator"),
        }

    def set_blocked(self, user_id: int, is_blocked: bool):
        user = self.users.get(user_id)
        if user is None:
            return None
        user.is_blocked = is_blocked
        return user


def _make_moderation_stack():
    review_repo = InMemoryReviewRepository()
    rating_updater = FakeRatingUpdater()
    review_service = ReviewService(review_repo, rating_updater)
    complaint_repo = InMemoryComplaintRepository()
    user_blocker = FakeUserBlocker()
    mod_service = ModerationService(
        complaints=complaint_repo,
        user_blocker=user_blocker,
        review_service=review_service,
    )
    return mod_service, review_service, rating_updater, complaint_repo, user_blocker


def test_create_complaint_success_and_duplicate_pending_guard():
    mod_service, review_service, _, _, _ = _make_moderation_stack()
    review = review_service.create(author_id=1, object_id=10, rating=1, text="Спам-посилання")

    complaint = mod_service.create_complaint(
        review_id=review.id,
        reporter_id=2,
        reason="  Реклама та спам  ",
    )

    assert complaint.id == 1
    assert complaint.reason == "Реклама та спам"
    assert complaint.status == ComplaintStatus.PENDING

    # Повторна активна скарга від того ж користувача заборонена
    with pytest.raises(ModerationError, match="активну скаргу"):
        mod_service.create_complaint(review_id=review.id, reporter_id=2, reason="Ще раз спам")

    # Інший користувач може подати скаргу на той самий відгук
    c2 = mod_service.create_complaint(review_id=review.id, reporter_id=3, reason="Порушення правил")
    assert c2.id == 2


@pytest.mark.parametrize("reason", ["", "   ", "\t\n"])
def test_create_complaint_rejects_empty_reason(reason):
    mod_service, _, _, _, _ = _make_moderation_stack()

    with pytest.raises(ModerationError, match="причину скарги"):
        mod_service.create_complaint(review_id=1, reporter_id=2, reason=reason)


def test_resolve_complaint_hide_review_recalculates_rating_and_records_audit():
    mod_service, review_service, updater, _, _ = _make_moderation_stack()
    r1 = review_service.create(author_id=1, object_id=10, rating=5, text="Відмінна кава")
    r2 = review_service.create(author_id=2, object_id=10, rating=1, text="Образливий спам")
    assert updater.ratings[10] == (3.0, 2)

    complaint = mod_service.create_complaint(review_id=r2.id, reporter_id=1, reason="Образи")
    resolved = mod_service.resolve_complaint(
        complaint_id=complaint.id,
        moderator_id=99,
        action="HIDE_REVIEW",
    )

    assert resolved.status == ComplaintStatus.RESOLVED
    assert resolved.resolved_by_id == 99
    assert resolved.resolved_at is not None
    # Відгук приховано, рейтинг перераховано лише за видимим r1
    assert updater.ratings[10] == (5.0, 1)
    assert [r.id for r in review_service.list_for_object(10)] == [r1.id]


def test_resolve_complaint_reject_keeps_review_visible_and_allows_re_report():
    mod_service, review_service, updater, _, _ = _make_moderation_stack()
    review = review_service.create(author_id=1, object_id=10, rating=4, text="Коректний відгук")
    complaint = mod_service.create_complaint(review_id=review.id, reporter_id=2, reason="Не згоден")

    rejected = mod_service.resolve_complaint(
        complaint_id=complaint.id,
        moderator_id=99,
        action="REJECT",
    )

    assert rejected.status == ComplaintStatus.REJECTED
    assert rejected.resolved_by_id == 99
    assert updater.ratings[10] == (4.0, 1)
    assert review_service.list_for_object(10)[0].status == ReviewStatus.VISIBLE

    # Повторна скарга після відхилення попередньої вже не блокується як PENDING
    new_complaint = mod_service.create_complaint(
        review_id=review.id,
        reporter_id=2,
        reason="Нова причина",
    )
    assert new_complaint.status == ComplaintStatus.PENDING


def test_resolve_complaint_edge_cases():
    mod_service, review_service, _, complaint_repo, _ = _make_moderation_stack()
    review = review_service.create(author_id=1, object_id=10, rating=2, text="Текст")
    c1 = mod_service.create_complaint(review_id=review.id, reporter_id=2, reason="Спам")

    # Неіснуюча скарга
    with pytest.raises(ModerationNotFoundError, match="Скаргу не знайдено"):
        mod_service.resolve_complaint(complaint_id=999, moderator_id=99, action="REJECT")

    # Невідома дія
    with pytest.raises(ModerationError, match="Невідома дія модерації"):
        mod_service.resolve_complaint(complaint_id=c1.id, moderator_id=99, action="DELETE_ALL")

    # Успішний розгляд + спроба повторного розгляду
    mod_service.resolve_complaint(complaint_id=c1.id, moderator_id=99, action="REJECT")
    with pytest.raises(ModerationError, match="вже розглянуто"):
        mod_service.resolve_complaint(complaint_id=c1.id, moderator_id=99, action="HIDE_REVIEW")

    # Скарга на вже видалений відгук -> ModerationNotFoundError при HIDE_REVIEW
    orphan = complaint_repo.add(review_id=777, reporter_id=2, reason="Відгук видалено")
    with pytest.raises(ModerationNotFoundError, match="Відгук не знайдено"):
        mod_service.resolve_complaint(complaint_id=orphan.id, moderator_id=99, action="HIDE_REVIEW")


def test_list_complaints_with_and_without_status_filter():
    mod_service, review_service, _, _, _ = _make_moderation_stack()
    r1 = review_service.create(author_id=1, object_id=10, rating=1, text="Спам 1")
    r2 = review_service.create(author_id=2, object_id=10, rating=2, text="Спам 2")

    c1 = mod_service.create_complaint(review_id=r1.id, reporter_id=2, reason="Причина 1")
    mod_service.create_complaint(review_id=r2.id, reporter_id=1, reason="Причина 2")
    mod_service.resolve_complaint(complaint_id=c1.id, moderator_id=99, action="HIDE_REVIEW")

    assert len(mod_service.list_complaints()) == 2
    assert len(mod_service.list_complaints(status_filter="PENDING")) == 1
    assert len(mod_service.list_complaints(status_filter="resolved")) == 1
    assert len(mod_service.list_complaints(status_filter="REJECTED")) == 0


def test_set_user_blocked_success_self_block_and_not_found():
    mod_service, _, _, _, _ = _make_moderation_stack()

    blocked = mod_service.set_user_blocked(target_user_id=1, moderator_id=99, is_blocked=True)
    assert blocked.is_blocked is True

    unblocked = mod_service.set_user_blocked(target_user_id=1, moderator_id=99, is_blocked=False)
    assert unblocked.is_blocked is False

    with pytest.raises(ModerationError, match="власний акаунт"):
        mod_service.set_user_blocked(target_user_id=99, moderator_id=99, is_blocked=True)

    with pytest.raises(ModerationNotFoundError, match="Користувача не знайдено"):
        mod_service.set_user_blocked(target_user_id=404, moderator_id=99, is_blocked=True)
