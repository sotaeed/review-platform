from .models import Review
from .repos import RatingUpdater, ReviewRepository


class ReviewService:
    def __init__(self, reviews: ReviewRepository, updater: RatingUpdater):
        self._reviews = reviews
        self._updater = updater

    def create(self, author_id: int, object_id: int, rating: int, text: str) -> Review:
        raise NotImplementedError

    def update(self, user_id: int, review_id: int, rating: int, text: str) -> Review:
        raise NotImplementedError

    def delete(self, user_id: int, review_id: int) -> None:
        raise NotImplementedError