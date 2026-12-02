from dataclasses import dataclass

import pytest

from apps.catalog.repositories import CatalogObjectRepository, CategoryRepository
from apps.catalog.services import CatalogError, CatalogNotFoundError, CatalogService


pytestmark = pytest.mark.unit


@dataclass
class FakeCategory:
    id: int
    name: str
    slug: str


@dataclass
class FakeCatalogObject:
    id: int
    name: str
    description: str
    category_id: int
    location_or_url: str = ""
    created_by_id: int | None = None
    average_rating: float = 0.0
    reviews_count: int = 0


class InMemoryCategoryRepository(CategoryRepository):
    def __init__(self):
        self._items: dict[int, FakeCategory] = {}
        self._next_id = 1

    def list_all(self):
        return list(self._items.values())

    def get_by_id(self, category_id: int):
        return self._items.get(category_id)

    def create(self, name: str, slug: str):
        cat = FakeCategory(id=self._next_id, name=name, slug=slug)
        self._items[self._next_id] = cat
        self._next_id += 1
        return cat


class InMemoryCatalogObjectRepository(CatalogObjectRepository):
    def __init__(self):
        self._items: dict[int, FakeCatalogObject] = {}
        self._next_id = 1
        self.last_search_args: dict | None = None

    def search(self, query=None, category=None, ordering=None):
        self.last_search_args = {
            "query": query,
            "category": category,
            "ordering": ordering,
        }
        items = list(self._items.values())
        if query:
            q = query.strip().lower()
            items = [
                item for item in items
                if q in item.name.lower() or q in item.description.lower()
            ]
        if category and str(category).isdigit():
            cat_id = int(category)
            items = [item for item in items if item.category_id == cat_id]
        return items

    def get_by_id(self, object_id: int):
        return self._items.get(object_id)

    def create(self, name, description, category_id, location_or_url="", created_by_id=None):
        obj = FakeCatalogObject(
            id=self._next_id,
            name=name,
            description=description,
            category_id=category_id,
            location_or_url=location_or_url,
            created_by_id=created_by_id,
        )
        self._items[self._next_id] = obj
        self._next_id += 1
        return obj

    def update(self, obj, **fields):
        for key, value in fields.items():
            setattr(obj, key, value)
        self._items[obj.id] = obj
        return obj

    def delete(self, object_id: int) -> None:
        self._items.pop(object_id, None)


def _make_service():
    cat_repo = InMemoryCategoryRepository()
    obj_repo = InMemoryCatalogObjectRepository()
    return CatalogService(cat_repo, obj_repo), cat_repo, obj_repo


def test_create_and_list_categories_with_explicit_and_auto_slug():
    service, _, _ = _make_service()

    c1 = service.create_category("  Coffee Shops  ")
    c2 = service.create_category("Заклади", slug="  places  ")
    c3 = service.create_category("Навчальні курси")

    assert c1.name == "Coffee Shops"
    assert c1.slug == "coffee-shops"
    assert c2.name == "Заклади"
    assert c2.slug == "places"
    # Кириличний fallback без явного slug
    assert c3.slug == "навчальні-курси"
    assert len(service.list_categories()) == 3


@pytest.mark.parametrize("name", ["", "   ", "\t\n"])
def test_create_category_rejects_empty_name(name):
    service, _, _ = _make_service()

    with pytest.raises(CatalogError, match="не може бути порожньою"):
        service.create_category(name)


def test_create_object_trims_fields_and_requires_existing_category():
    service, _, _ = _make_service()
    cat = service.create_category("Послуги", slug="services")

    obj = service.create_object(
        name="  FixLab  ",
        description="  Ремонт ноутбуків  ",
        category_id=cat.id,
        location_or_url="  м. Київ  ",
        created_by_id=7,
    )

    assert obj.id == 1
    assert obj.name == "FixLab"
    assert obj.description == "Ремонт ноутбуків"
    assert obj.location_or_url == "м. Київ"
    assert obj.category_id == cat.id
    assert obj.created_by_id == 7


def test_create_object_with_missing_category_raises_not_found():
    service, _, _ = _make_service()

    with pytest.raises(CatalogNotFoundError, match="категорію не знайдено"):
        service.create_object(name="Test", description="Desc", category_id=999)


def test_get_object_and_not_found():
    service, _, _ = _make_service()
    cat = service.create_category("Товари", slug="products")
    created = service.create_object(name="KeyPro 75", description="Клавіатура", category_id=cat.id)

    fetched = service.get_object(created.id)
    assert fetched.id == created.id

    with pytest.raises(CatalogNotFoundError, match="Об'єкт каталогу не знайдено"):
        service.get_object(404)


def test_list_objects_delegates_filters_and_ordering():
    service, _, obj_repo = _make_service()
    cat = service.create_category("Заклади", slug="places")
    service.create_object(name="Політехніка", description="Кав'ярня", category_id=cat.id)
    service.create_object(name="Бібліотека", description="Читальна зала", category_id=cat.id)

    result = service.list_objects(query="кав", category=str(cat.id), ordering="name")

    assert len(result) == 1
    assert result[0].name == "Політехніка"
    assert obj_repo.last_search_args == {
        "query": "кав",
        "category": str(cat.id),
        "ordering": "name",
    }


def test_update_object_success_and_validation_errors():
    service, _, _ = _make_service()
    cat1 = service.create_category("Заклади", slug="places")
    cat2 = service.create_category("Курси", slug="courses")
    obj = service.create_object(name="Стара назва", description="Опис", category_id=cat1.id)

    updated = service.update_object(obj.id, name="Нова назва", category_id=cat2.id)
    assert updated.name == "Нова назва"
    assert updated.category_id == cat2.id

    with pytest.raises(CatalogNotFoundError, match="категорію не знайдено"):
        service.update_object(obj.id, category_id=999)

    with pytest.raises(CatalogNotFoundError, match="Об'єкт каталогу не знайдено"):
        service.update_object(999, name="Ghost")


def test_delete_object_removes_item_and_raises_on_missing():
    service, _, _ = _make_service()
    cat = service.create_category("Послуги", slug="services")
    obj = service.create_object(name="Service X", description="Опис", category_id=cat.id)

    service.delete_object(obj.id)

    with pytest.raises(CatalogNotFoundError):
        service.get_object(obj.id)

    with pytest.raises(CatalogNotFoundError):
        service.delete_object(obj.id)
