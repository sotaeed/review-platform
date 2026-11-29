from abc import ABC, abstractmethod
from django.db.models import Q

from apps.catalog.models import CatalogObject, Category
from apps.reviews.repositories import RatingUpdater


class CategoryRepository(ABC):
    @abstractmethod
    def list_all(self) -> list[Category]: ...

    @abstractmethod
    def get_by_id(self, category_id: int) -> Category | None: ...

    @abstractmethod
    def create(self, name: str, slug: str) -> Category: ...


class CatalogObjectRepository(ABC):
    @abstractmethod
    def search(
        self,
        query: str | None = None,
        category: str | None = None,
        ordering: str | None = None,
    ) -> list[CatalogObject]: ...

    @abstractmethod
    def get_by_id(self, object_id: int) -> CatalogObject | None: ...

    @abstractmethod
    def create(
        self,
        name: str,
        description: str,
        category_id: int,
        location_or_url: str = "",
        created_by_id: int | None = None,
    ) -> CatalogObject: ...

    @abstractmethod
    def update(self, obj: CatalogObject, **fields) -> CatalogObject: ...

    @abstractmethod
    def delete(self, object_id: int) -> None: ...


class DjangoCategoryRepository(CategoryRepository):
    def list_all(self) -> list[Category]:
        return list(Category.objects.all())

    def get_by_id(self, category_id: int) -> Category | None:
        return Category.objects.filter(id=category_id).first()

    def create(self, name: str, slug: str) -> Category:
        return Category.objects.create(name=name, slug=slug)


class DjangoCatalogObjectRepository(CatalogObjectRepository):
    ALLOWED_ORDERINGS = {
        "rating": "average_rating",
        "-rating": "-average_rating",
        "newest": "-created_at",
        "oldest": "created_at",
        "name": "name",
        "-name": "-name",
        "reviews": "-reviews_count",
    }

    def search(
        self,
        query: str | None = None,
        category: str | None = None,
        ordering: str | None = None,
    ) -> list[CatalogObject]:
        qs = CatalogObject.objects.select_related("category", "created_by")

        if query:
            cleaned = query.strip()
            qs = qs.filter(Q(name__icontains=cleaned) | Q(description__icontains=cleaned))

        if category:
            cat = str(category).strip()
            if cat.isdigit():
                qs = qs.filter(category_id=int(cat))
            else:
                qs = qs.filter(category__slug__iexact=cat)

        order_field = self.ALLOWED_ORDERINGS.get(ordering or "-rating", "-average_rating")
        return list(qs.order_by(order_field, "-created_at"))

    def get_by_id(self, object_id: int) -> CatalogObject | None:
        return CatalogObject.objects.select_related("category", "created_by").filter(id=object_id).first()

    def create(
        self,
        name: str,
        description: str,
        category_id: int,
        location_or_url: str = "",
        created_by_id: int | None = None,
    ) -> CatalogObject:
        obj = CatalogObject.objects.create(
            name=name,
            description=description,
            category_id=category_id,
            location_or_url=location_or_url,
            created_by_id=created_by_id,
        )
        return self.get_by_id(obj.id)

    def update(self, obj: CatalogObject, **fields) -> CatalogObject:
        for key, value in fields.items():
            setattr(obj, key, value)
        obj.save()
        return self.get_by_id(obj.id)

    def delete(self, object_id: int) -> None:
        CatalogObject.objects.filter(id=object_id).delete()


class DjangoRatingUpdater(RatingUpdater):
    """Реалізація RatingUpdater на боці Catalog (SOLID: ISP/DIP)."""

    def update_rating(self, object_id: int, avg: float, count: int) -> None:
        CatalogObject.objects.filter(id=object_id).update(
            average_rating=round(avg, 2),
            reviews_count=count,
        )
