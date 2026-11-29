import pytest

from apps.reviews.entities import ReviewData, ReviewStatus
from apps.reviews.repositories import RatingUpdater, ReviewRepository
from apps.reviews.services import (
    DuplicateReviewError,
    ReviewError,
    ReviewNotFoundError,
    ReviewPermissionError,
    ReviewService,
)


class InMemoryReviewRepository(ReviewRepository):
    """Тестова реалізація ReviewRepository (SOLID: LSP/DIP — взаємозамінна з DjangoReviewRepository)."""

    def __init__(self):
        self._items: dict[int, ReviewData] = {}
        self._next_id = 1

    def add(self, review: ReviewData) -> ReviewData:
        stored = ReviewData(
            id=self._next_id,
            author_id=review.author_id,
            author_username=f"user{review.author_id}",
            object_id=review.object_id,
            rating=review.rating,
            text=review.text,
            status=review.status,
        )
        self._items[self._next_id] = stored
        self._next_id += 1
        return stored

    def get_by_id(self, review_id: int) -> ReviewData | None:
        return self._items.get(review_id)

    def get_by_author_and_object(self, author_id: int, object_id: int) -> ReviewData | None:
        for item in self._items.values():
            if item.author_id == author_id and item.object_id == object_id:
                return item
        return None

    def list_visible_by_object(self, object_id: int) -> list[ReviewData]:
        return [
            item
            for item in self._items.values()
            if item.object_id == object_id and item.status == ReviewStatus.VISIBLE
        ]

    def update(self, review: ReviewData) -> ReviewData:
        self._items[review.id] = review
        return review

    def delete(self, review_id: int) -> None:
        self._items.pop(review_id, None)

    def get_visible_stats(self, object_id: int) -> tuple[float, int]:
        visible = self.list_visible_by_object(object_id)
        if not visible:
            return 0.0, 0
        avg = round(sum(r.rating for r in visible) / len(visible), 2)
        return avg, len(visible)


class FakeRatingUpdater(RatingUpdater):
    def __init__(self):
        self.ratings: dict[int, tuple[float, int]] = {}

    def update_rating(self, object_id: int, avg: float, count: int) -> None:
        self.ratings[object_id] = (avg, count)


def test_create_review_recalculates_rating():
    repo = InMemoryReviewRepository()
    updater = FakeRatingUpdater()
    service = ReviewService(repo, updater)

    r1 = service.create(author_id=1, object_id=10, rating=5, text="Чудовий заклад!")
    r2 = service.create(author_id=2, object_id=10, rating=3, text="Непогано, але черга.")

    assert r1.id == 1
    assert r2.id == 2
    assert updater.ratings[10] == (4.0, 2)


def test_duplicate_review_raises_error():
    service = ReviewService(InMemoryReviewRepository(), FakeRatingUpdater())
    service.create(author_id=1, object_id=10, rating=5, text="Перший відгук")

    with pytest.raises(DuplicateReviewError):
        service.create(author_id=1, object_id=10, rating=4, text="Дублікат")


def test_invalid_rating_or_empty_text_raises_error():
    service = ReviewService(InMemoryReviewRepository(), FakeRatingUpdater())

    with pytest.raises(ReviewError):
        service.create(author_id=1, object_id=10, rating=6, text="Некоректна оцінка")

    with pytest.raises(ReviewError):
        service.create(author_id=1, object_id=10, rating=4, text="   ")


def test_update_and_delete_review_permissions_and_rating():
    repo = InMemoryReviewRepository()
    updater = FakeRatingUpdater()
    service = ReviewService(repo, updater)

    r1 = service.create(author_id=1, object_id=10, rating=2, text="Спершу не сподобалось")
    with pytest.raises(ReviewPermissionError):
        service.update(user_id=99, review_id=r1.id, rating=5, text="Чужий редактор")

    updated = service.update(user_id=1, review_id=r1.id, rating=5, text="Оновлена думка")
    assert updated.rating == 5
    assert updater.ratings[10] == (5.0, 1)

    with pytest.raises(ReviewPermissionError):
        service.delete(user_id=99, review_id=r1.id)

    service.delete(user_id=1, review_id=r1.id)
    assert updater.ratings[10] == (0.0, 0)

    with pytest.raises(ReviewNotFoundError):
        service.delete(user_id=1, review_id=r1.id)


def test_hide_review_excludes_from_visible_rating():
    repo = InMemoryReviewRepository()
    updater = FakeRatingUpdater()
    service = ReviewService(repo, updater)

    r1 = service.create(author_id=1, object_id=10, rating=5, text="Супер")
    r2 = service.create(author_id=2, object_id=10, rating=1, text="Спам")
    assert updater.ratings[10] == (3.0, 2)

    service.hide_review(r2.id)
    assert updater.ratings[10] == (5.0, 1)
    assert [r.id for r in service.list_for_object(10)] == [r1.id]
