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


pytestmark = pytest.mark.unit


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
        self.calls: list[tuple[int, float, int]] = []

    def update_rating(self, object_id: int, avg: float, count: int) -> None:
        self.ratings[object_id] = (avg, count)
        self.calls.append((object_id, avg, count))


def test_create_review_recalculates_rating_and_trims_text():
    repo = InMemoryReviewRepository()
    updater = FakeRatingUpdater()
    service = ReviewService(repo, updater)

    r1 = service.create(author_id=1, object_id=10, rating=5, text="  Чудовий заклад!  ")
    r2 = service.create(author_id=2, object_id=10, rating=4, text="Дуже добре.")
    r3 = service.create(author_id=3, object_id=10, rating=4, text="Непогано.")

    assert r1.id == 1
    assert r1.text == "Чудовий заклад!"
    assert r1.status == ReviewStatus.VISIBLE
    assert r2.id == 2
    assert r3.id == 3
    # (5 + 4 + 4) / 3 = 4.333... -> 4.33
    assert updater.ratings[10] == (4.33, 3)


def test_boundary_ratings_1_and_5_are_valid():
    updater = FakeRatingUpdater()
    service = ReviewService(InMemoryReviewRepository(), updater)

    r_min = service.create(author_id=1, object_id=20, rating=1, text="Мінімальна оцінка")
    r_max = service.create(author_id=2, object_id=20, rating=5, text="Максимальна оцінка")

    assert r_min.rating == 1
    assert r_max.rating == 5
    assert updater.ratings[20] == (3.0, 2)


def test_duplicate_review_raises_error_but_different_objects_allowed():
    updater = FakeRatingUpdater()
    service = ReviewService(InMemoryReviewRepository(), updater)
    service.create(author_id=1, object_id=10, rating=5, text="Перший відгук")

    with pytest.raises(DuplicateReviewError):
        service.create(author_id=1, object_id=10, rating=4, text="Дублікат")

    # Той самий автор може залишити відгук на інший об'єкт
    second_obj_review = service.create(author_id=1, object_id=11, rating=4, text="Інший об'єкт")
    assert second_obj_review.object_id == 11
    assert updater.ratings[10] == (5.0, 1)
    assert updater.ratings[11] == (4.0, 1)


@pytest.mark.parametrize("invalid_rating", [0, -1, 6, 100, 4.5, "5", None])
def test_invalid_rating_raises_review_error(invalid_rating):
    service = ReviewService(InMemoryReviewRepository(), FakeRatingUpdater())

    with pytest.raises(ReviewError, match="від 1 до 5"):
        service.create(author_id=1, object_id=10, rating=invalid_rating, text="Текст")


@pytest.mark.parametrize("blank_text", ["", "   ", "\n\t  "])
def test_empty_or_whitespace_text_raises_review_error(blank_text):
    service = ReviewService(InMemoryReviewRepository(), FakeRatingUpdater())

    with pytest.raises(ReviewError, match="не може бути порожнім"):
        service.create(author_id=1, object_id=10, rating=4, text=blank_text)


def test_update_review_permissions_validation_and_rating_recalculation():
    repo = InMemoryReviewRepository()
    updater = FakeRatingUpdater()
    service = ReviewService(repo, updater)

    r1 = service.create(author_id=1, object_id=10, rating=2, text="Спершу не сподобалось")
    service.create(author_id=2, object_id=10, rating=4, text="Нормально")
    assert updater.ratings[10] == (3.0, 2)

    with pytest.raises(ReviewPermissionError):
        service.update(user_id=99, review_id=r1.id, rating=5, text="Чужий редактор")

    with pytest.raises(ReviewNotFoundError):
        service.update(user_id=1, review_id=999, rating=5, text="Неіснуючий")

    with pytest.raises(ReviewError):
        service.update(user_id=1, review_id=r1.id, rating=0, text="Некоректна оцінка")

    with pytest.raises(ReviewError):
        service.update(user_id=1, review_id=r1.id, rating=5, text="   ")

    updated = service.update(user_id=1, review_id=r1.id, rating=5, text="  Оновлена думка  ")
    assert updated.rating == 5
    assert updated.text == "Оновлена думка"
    assert updater.ratings[10] == (4.5, 2)


def test_delete_review_by_owner_and_by_moderator():
    repo = InMemoryReviewRepository()
    updater = FakeRatingUpdater()
    service = ReviewService(repo, updater)

    r1 = service.create(author_id=1, object_id=10, rating=5, text="Відгук 1")
    r2 = service.create(author_id=2, object_id=10, rating=1, text="Відгук 2")
    assert updater.ratings[10] == (3.0, 2)

    # Чужий звичайний користувач не може видалити
    with pytest.raises(ReviewPermissionError):
        service.delete(user_id=99, review_id=r1.id, is_moderator=False)

    # Модератор може видалити чужий відгук
    service.delete(user_id=99, review_id=r2.id, is_moderator=True)
    assert updater.ratings[10] == (5.0, 1)

    # Власник видаляє останній відгук -> рейтинг скидається у (0.0, 0)
    service.delete(user_id=1, review_id=r1.id)
    assert updater.ratings[10] == (0.0, 0)

    # Повторне видалення неіснуючого відгуку
    with pytest.raises(ReviewNotFoundError):
        service.delete(user_id=1, review_id=r1.id)


def test_hide_review_excludes_from_visible_list_and_recalculates_rating():
    repo = InMemoryReviewRepository()
    updater = FakeRatingUpdater()
    service = ReviewService(repo, updater)

    r1 = service.create(author_id=1, object_id=10, rating=5, text="Супер")
    r2 = service.create(author_id=2, object_id=10, rating=1, text="Спам")
    assert updater.ratings[10] == (3.0, 2)

    hidden = service.hide_review(r2.id)
    assert hidden.status == ReviewStatus.HIDDEN
    assert updater.ratings[10] == (5.0, 1)
    assert [r.id for r in service.list_for_object(10)] == [r1.id]

    # Приховування останнього видимого відгуку обнуляє рейтинг
    service.hide_review(r1.id)
    assert updater.ratings[10] == (0.0, 0)
    assert service.list_for_object(10) == []

    with pytest.raises(ReviewNotFoundError):
        service.hide_review(999)
