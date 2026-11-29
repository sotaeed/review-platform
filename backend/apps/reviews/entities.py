from dataclasses import dataclass
from datetime import datetime
from enum import Enum


class ReviewStatus(str, Enum):
    VISIBLE = "VISIBLE"
    HIDDEN = "HIDDEN"


@dataclass
class ReviewData:
    author_id: int
    object_id: int
    rating: int
    text: str
    status: ReviewStatus = ReviewStatus.VISIBLE
    id: int | None = None
    author_username: str = ""
    created_at: datetime | None = None
    updated_at: datetime | None = None
