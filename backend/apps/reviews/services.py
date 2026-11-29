from apps.reviews.entities import ReviewData, ReviewStatus
from apps.reviews.repositories import RatingUpdater, ReviewRepository


class ReviewError(Exception):
    """Базова помилка домену reviews."""


class DuplicateReviewError(ReviewError):
    """Користувач уже залишив відгук на цей об'єкт."""


class ReviewNotFoundError(ReviewError):
    """Відгук не знайдено."""


class ReviewPermissionError(ReviewError):
    """Недостатньо прав для дії над відгуком."""


class ReviewService:
    def __init__(self, reviews: ReviewRepository, updater: RatingUpdater):
        self._reviews = reviews
        self._updater = updater

    def _validate(self, rating: int, text: str) -> str:
        if not isinstance(rating, int) or not (1 <= rating <= 5):
            raise ReviewError("Оцінка має бути цілим числом від 1 до 5.")
        cleaned_text = text.strip()
        if not cleaned_text:
            raise ReviewError("Текст відгуку не може бути порожнім.")
        return cleaned_text

    def _recalculate_rating(self, object_id: int) -> None:
        avg, count = self._reviews.get_visible_stats(object_id)
        self._updater.update_rating(object_id=object_id, avg=avg, count=count)

    def list_for_object(self, object_id: int) -> list[ReviewData]:
        return self._reviews.list_visible_by_object(object_id)

    def create(self, author_id: int, object_id: int, rating: int, text: str) -> ReviewData:
        cleaned_text = self._validate(rating, text)
        existing = self._reviews.get_by_author_and_object(author_id, object_id)
        if existing is not None:
            raise DuplicateReviewError("Ви вже залишили відгук для цього об'єкта.")

        created = self._reviews.add(
            ReviewData(
                author_id=author_id,
                object_id=object_id,
                rating=rating,
                text=cleaned_text,
                status=ReviewStatus.VISIBLE,
            )
        )
        self._recalculate_rating(object_id)
        return created

    def update(self, user_id: int, review_id: int, rating: int, text: str) -> ReviewData:
        review = self._reviews.get_by_id(review_id)
        if review is None:
            raise ReviewNotFoundError("Відгук не знайдено.")
        if review.author_id != user_id:
            raise ReviewPermissionError("Ви можете редагувати лише власні відгуки.")

        review.rating = rating
        review.text = self._validate(rating, text)
        updated = self._reviews.update(review)
        self._recalculate_rating(review.object_id)
        return updated

    def delete(self, user_id: int, review_id: int, is_moderator: bool = False) -> None:
        review = self._reviews.get_by_id(review_id)
        if review is None:
            raise ReviewNotFoundError("Відгук не знайдено.")
        if review.author_id != user_id and not is_moderator:
            raise ReviewPermissionError("Ви можете видаляти лише власні відгуки.")

        self._reviews.delete(review_id)
        self._recalculate_rating(review.object_id)

    def hide_review(self, review_id: int) -> ReviewData:
        review = self._reviews.get_by_id(review_id)
        if review is None:
            raise ReviewNotFoundError("Відгук не знайдено.")

        review.status = ReviewStatus.HIDDEN
        updated = self._reviews.update(review)
        self._recalculate_rating(review.object_id)
        return updated
