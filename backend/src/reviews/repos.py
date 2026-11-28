from abc import ABC, abstractmethod
from .models import Review


class ReviewRepository(ABC):
    @abstractmethod
    def add(self, review: Review) -> Review: ...

    @abstractmethod
    def get_by_author_and_object(self, author_id: int, object_id: int) -> Review | None: ...


class RatingUpdater(ABC):
    """Реалізує Catalog; Reviews не залежить від його моделей."""
    @abstractmethod
    def update_rating(self, object_id: int, avg: float, count: int) -> None: ...