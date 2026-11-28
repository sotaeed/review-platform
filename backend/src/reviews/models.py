from dataclasses import dataclass
from enum import Enum


class ReviewStatus(Enum):
    VISIBLE = "VISIBLE"
    HIDDEN = "HIDDEN"


@dataclass
class Review:
    author_id: int
    object_id: int
    rating: int
    text: str
    status: ReviewStatus = ReviewStatus.VISIBLE
    id: int | None = None