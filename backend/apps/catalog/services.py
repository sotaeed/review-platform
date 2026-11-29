from django.utils.text import slugify

from apps.catalog.models import CatalogObject, Category
from apps.catalog.repositories import CatalogObjectRepository, CategoryRepository


class CatalogError(Exception):
    """Базова помилка домену catalog."""


class CatalogNotFoundError(CatalogError):
    """Об'єкт або категорію не знайдено."""


class CatalogService:
    def __init__(self, categories: CategoryRepository, objects: CatalogObjectRepository):
        self._categories = categories
        self._objects = objects

    def list_categories(self) -> list[Category]:
        return self._categories.list_all()

    def create_category(self, name: str, slug: str | None = None) -> Category:
        cleaned_name = name.strip()
        if not cleaned_name:
            raise CatalogError("Назва категорії не може бути порожньою.")
        computed_slug = (slug or slugify(cleaned_name, allow_unicode=False) or cleaned_name.lower().replace(" ", "-")).strip()
        return self._categories.create(name=cleaned_name, slug=computed_slug)

    def list_objects(
        self,
        query: str | None = None,
        category: str | None = None,
        ordering: str | None = None,
    ) -> list[CatalogObject]:
        return self._objects.search(query=query, category=category, ordering=ordering)

    def get_object(self, object_id: int) -> CatalogObject:
        obj = self._objects.get_by_id(object_id)
        if obj is None:
            raise CatalogNotFoundError("Об'єкт каталогу не знайдено.")
        return obj

    def create_object(
        self,
        name: str,
        description: str,
        category_id: int,
        location_or_url: str = "",
        created_by_id: int | None = None,
    ) -> CatalogObject:
        if self._categories.get_by_id(category_id) is None:
            raise CatalogNotFoundError("Обрану категорію не знайдено.")
        return self._objects.create(
            name=name.strip(),
            description=description.strip(),
            category_id=category_id,
            location_or_url=location_or_url.strip(),
            created_by_id=created_by_id,
        )

    def update_object(self, object_id: int, **fields) -> CatalogObject:
        obj = self.get_object(object_id)
        if "category_id" in fields and self._categories.get_by_id(fields["category_id"]) is None:
            raise CatalogNotFoundError("Обрану категорію не знайдено.")
        return self._objects.update(obj, **fields)

    def delete_object(self, object_id: int) -> None:
        self.get_object(object_id)
        self._objects.delete(object_id)
