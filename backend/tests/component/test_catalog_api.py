import pytest
from django.core.management import call_command
from django.urls import reverse

from apps.accounts.models import User
from apps.catalog.models import CatalogObject, Category


pytestmark = [pytest.mark.component, pytest.mark.django_db]


def test_list_and_create_categories_permissions_and_persistence(
    api_client, auth_client, regular_user, moderator_user, sample_category
):
    list_resp = api_client.get(reverse("catalog-categories"))
    assert list_resp.status_code == 200
    assert len(list_resp.data) == 1
    assert set(list_resp.data[0].keys()) == {"id", "name", "slug"}
    assert str(sample_category) == "Заклади"

    # Анонімний користувач -> 401
    anon_create = api_client.post(
        reverse("catalog-categories"),
        {"name": "Курси", "slug": "courses"},
        format="json",
    )
    assert anon_create.status_code == 401

    # Звичайний користувач -> 403
    user_create = auth_client(regular_user).post(
        reverse("catalog-categories"),
        {"name": "Курси", "slug": "courses"},
        format="json",
    )
    assert user_create.status_code == 403

    # Модератор -> 201 та збереження в БД
    mod_client = auth_client(moderator_user)
    mod_create = mod_client.post(
        reverse("catalog-categories"),
        {"name": "Навчальні курси", "slug": "courses"},
        format="json",
    )
    assert mod_create.status_code == 201
    assert mod_create.data["slug"] == "courses"
    assert Category.objects.filter(slug="courses").exists()

    # Дублікат назви/slug -> 400 (IntegrityError перехоплено у view)
    dup_create = mod_client.post(
        reverse("catalog-categories"),
        {"name": "Навчальні курси", "slug": "courses"},
        format="json",
    )
    assert dup_create.status_code == 400
    assert "detail" in dup_create.data


def test_catalog_objects_search_filter_and_ordering(api_client, db):
    cat_places = Category.objects.create(name="Заклади", slug="places")
    cat_courses = Category.objects.create(name="Курси", slug="courses")

    obj_a = CatalogObject.objects.create(
        name="Alpha Coffee",
        description="Спешелті кава біля метро",
        category=cat_places,
        average_rating=4.8,
        reviews_count=10,
    )
    obj_b = CatalogObject.objects.create(
        name="Beta Course",
        description="Курс Python та архітектури",
        category=cat_courses,
        average_rating=3.5,
        reviews_count=25,
    )
    assert str(obj_a) == "Alpha Coffee (4.80)"

    # Пошук за текстом в описі
    search_resp = api_client.get(reverse("catalog-objects"), {"search": "Python"})
    assert search_resp.status_code == 200
    assert [item["id"] for item in search_resp.data] == [obj_b.id]

    # Фільтрація за slug категорії
    slug_resp = api_client.get(reverse("catalog-objects"), {"category": "places"})
    assert slug_resp.status_code == 200
    assert [item["id"] for item in slug_resp.data] == [obj_a.id]

    # Фільтрація за ID категорії
    id_resp = api_client.get(reverse("catalog-objects"), {"category": str(cat_courses.id)})
    assert id_resp.status_code == 200
    assert [item["id"] for item in id_resp.data] == [obj_b.id]

    # Сортування за рейтингом (за замовчуванням -rating), за кількістю відгуків, за назвою
    by_reviews = api_client.get(reverse("catalog-objects"), {"ordering": "reviews"})
    assert [item["id"] for item in by_reviews.data] == [obj_b.id, obj_a.id]

    by_rating_asc = api_client.get(reverse("catalog-objects"), {"ordering": "rating"})
    assert [item["id"] for item in by_rating_asc.data] == [obj_b.id, obj_a.id]

    by_name_desc = api_client.get(reverse("catalog-objects"), {"ordering": "-name"})
    assert [item["id"] for item in by_name_desc.data] == [obj_b.id, obj_a.id]


def test_create_object_json_structure_db_persistence_and_access_control(
    api_client, auth_client, regular_user, blocked_user, sample_category
):
    payload = {
        "name": "Сервіс FixLab",
        "description": "Швидкий ремонт ноутбуків",
        "category_id": sample_category.id,
        "location_or_url": "м. Київ, вул. Політехнічна, 14",
    }

    # Анонімний -> 401
    assert api_client.post(reverse("catalog-objects"), payload, format="json").status_code == 401

    # Заблокований користувач -> 403
    assert auth_client(blocked_user).post(reverse("catalog-objects"), payload, format="json").status_code == 403

    # Неіснуюча категорія -> 404
    user_client = auth_client(regular_user)
    missing_cat = user_client.post(
        reverse("catalog-objects"),
        {**payload, "category_id": 9999},
        format="json",
    )
    assert missing_cat.status_code == 404

    # Невалідний payload -> 400
    bad_payload = user_client.post(reverse("catalog-objects"), {"name": "Без опису"}, format="json")
    assert bad_payload.status_code == 400

    # Успішне створення -> 201 та збереження в БД
    resp = user_client.post(reverse("catalog-objects"), payload, format="json")
    assert resp.status_code == 201
    expected_keys = {
        "id",
        "name",
        "description",
        "category",
        "location_or_url",
        "average_rating",
        "reviews_count",
        "created_by_username",
        "created_at",
    }
    assert set(resp.data.keys()) == expected_keys
    assert resp.data["created_by_username"] == regular_user.username
    assert resp.data["average_rating"] == 0.0
    assert resp.data["reviews_count"] == 0
    assert CatalogObject.objects.filter(id=resp.data["id"], created_by=regular_user).exists()


def test_object_detail_patch_and_delete_permissions_and_404(
    api_client, auth_client, regular_user, moderator_user, sample_object
):
    detail_url = reverse("catalog-object-detail", kwargs={"object_id": sample_object.id})
    missing_url = reverse("catalog-object-detail", kwargs={"object_id": 99999})

    # GET деталі -> 200, неіснуючий -> 404
    get_resp = api_client.get(detail_url)
    assert get_resp.status_code == 200
    assert get_resp.data["id"] == sample_object.id
    assert api_client.get(missing_url).status_code == 404

    # PATCH / DELETE для аноніма (401) і звичайного користувача (403)
    assert api_client.patch(detail_url, {"name": "New"}, format="json").status_code == 401
    assert auth_client(regular_user).patch(detail_url, {"name": "New"}, format="json").status_code == 403
    assert auth_client(regular_user).delete(detail_url).status_code == 403

    # PATCH модератором -> 200 та оновлення в БД
    mod_client = auth_client(moderator_user)
    patch_resp = mod_client.patch(detail_url, {"name": "Оновлена кав'ярня"}, format="json")
    assert patch_resp.status_code == 200
    assert patch_resp.data["name"] == "Оновлена кав'ярня"
    sample_object.refresh_from_db()
    assert sample_object.name == "Оновлена кав'ярня"

    # PATCH із неіснуючою категорією -> 404
    assert mod_client.patch(detail_url, {"category_id": 99999}, format="json").status_code == 404

    # DELETE модератором -> 204 та видалення з БД
    del_resp = mod_client.delete(detail_url)
    assert del_resp.status_code == 204
    assert not CatalogObject.objects.filter(id=sample_object.id).exists()
    assert mod_client.delete(detail_url).status_code == 404


def test_seed_demo_management_command_is_idempotent(db):
    call_command("seed_demo")
    assert Category.objects.count() == 4
    assert CatalogObject.objects.count() == 4
    assert User.objects.filter(username="moderator").exists()

    # Повторний запуск не створює дублікатів
    call_command("seed_demo")
    assert Category.objects.count() == 4
    assert CatalogObject.objects.count() == 4
