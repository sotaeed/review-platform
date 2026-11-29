from abc import ABC, abstractmethod

from apps.reviews.entities import ReviewData, ReviewStatus


class ReviewRepository(ABC):
    @abstractmethod
    def add(self, review: ReviewData) -> ReviewData: ...

    @abstractmethod
    def get_by_id(self, review_id: int) -> ReviewData | None: ...

    @abstractmethod
    def get_by_author_and_object(self, author_id: int, object_id: int) -> ReviewData | None: ...

    @abstractmethod
    def list_visible_by_object(self, object_id: int) -> list[ReviewData]: ...

    @abstractmethod
    def update(self, review: ReviewData) -> ReviewData: ...

    @abstractmethod
    def delete(self, review_id: int) -> None: ...

    @abstractmethod
    def get_visible_stats(self, object_id: int) -> tuple[float, int]: ...


class RatingUpdater(ABC):
    """Інтерфейс оновлення рейтингу об'єкта. Реалізує Catalog; Reviews не залежить від моделей Catalog."""

    @abstractmethod
    def update_rating(self, object_id: int, avg: float, count: int) -> None: ...


class DjangoReviewRepository(ReviewRepository):
    @staticmethod
    def _to_entity(obj) -> ReviewData:
        return ReviewData(
            id=obj.id,
            author_id=obj.author_id,
            author_username=obj.author.username,
            object_id=obj.catalog_object_id,
            rating=obj.rating,
            text=obj.text,
            status=ReviewStatus(obj.status),
            created_at=obj.created_at,
            updated_at=obj.updated_at,
        )

    def add(self, review: ReviewData) -> ReviewData:
        from apps.reviews.models import Review

        obj = Review.objects.create(
            author_id=review.author_id,
            catalog_object_id=review.object_id,
            rating=review.rating,
            text=review.text,
            status=review.status.value,
        )
        obj = Review.objects.select_related("author").get(id=obj.id)
        return self._to_entity(obj)

    def get_by_id(self, review_id: int) -> ReviewData | None:
        from apps.reviews.models import Review

        obj = Review.objects.select_related("author").filter(id=review_id).first()
        return self._to_entity(obj) if obj else None

    def get_by_author_and_object(self, author_id: int, object_id: int) -> ReviewData | None:
        from apps.reviews.models import Review

        obj = (
            Review.objects.select_related("author")
            .filter(author_id=author_id, catalog_object_id=object_id)
            .first()
        )
        return self._to_entity(obj) if obj else None

    def list_visible_by_object(self, object_id: int) -> list[ReviewData]:
        from apps.reviews.models import Review

        qs = Review.objects.select_related("author").filter(
            catalog_object_id=object_id,
            status=ReviewStatus.VISIBLE.value,
        )
        return [self._to_entity(item) for item in qs]

    def update(self, review: ReviewData) -> ReviewData:
        from apps.reviews.models import Review

        obj = Review.objects.select_related("author").get(id=review.id)
        obj.rating = review.rating
        obj.text = review.text
        obj.status = review.status.value
        obj.save(update_fields=["rating", "text", "status", "updated_at"])
        return self._to_entity(obj)

    def delete(self, review_id: int) -> None:
        from apps.reviews.models import Review

        Review.objects.filter(id=review_id).delete()

    def get_visible_stats(self, object_id: int) -> tuple[float, int]:
        from django.db.models import Avg, Count
        from apps.reviews.models import Review

        agg = Review.objects.filter(
            catalog_object_id=object_id,
            status=ReviewStatus.VISIBLE.value,
        ).aggregate(avg=Avg("rating"), count=Count("id"))
        count = agg["count"] or 0
        avg = round(float(agg["avg"]), 2) if agg["avg"] is not None else 0.0
        return avg, count
