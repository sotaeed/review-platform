import pytest
from django.urls import reverse

from apps.catalog.models import CatalogObject
from apps.reviews.entities import ReviewStatus
from apps.reviews.models import Review


pytestmark = [pytest.mark.component, pytest.mark.django_db]


def test_list_object_reviews_returns_only_visible_and_404_for_missing_object(
    api_client, regular_user, other_user, sample_object
):
    Review.objects.create(
        author=regular_user,
        catalog_object=sample_object,
        rating=5,
        text="Видимий відгук",
        status=ReviewStatus.VISIBLE.value,
    )
    hidden = Review.objects.create(
        author=other_user,
        catalog_object=sample_object,
        rating=1,
        text="Прихований спам",
        status=ReviewStatus.HIDDEN.value,
    )
    assert f"Review #{hidden.id}" in str(hidden)

    url = reverse("object-reviews", kwargs={"object_id": sample_object.id})
    resp = api_client.get(url)
    assert resp.status_code == 200
    assert len(resp.data) == 1
    assert set(resp.data[0].keys()) == {
        "id",
        "author_id",
        "author_username",
        "object_id",
        "rating",
        "text",
        "status",
        "created_at",
        "updated_at",
    }
    assert resp.data[0]["status"] == "VISIBLE"
    assert resp.data[0]["author_username"] == regular_user.username

    missing_resp = api_client.get(reverse("object-reviews", kwargs={"object_id": 99999}))
    assert missing_resp.status_code == 404


def test_create_review_updates_catalog_rating_and_enforces_rules(
    api_client, auth_client, regular_user, other_user, blocked_user, sample_object
):
    url = reverse("object-reviews", kwargs={"object_id": sample_object.id})

    # Анонімний -> 401
    assert api_client.post(url, {"rating": 5, "text": "Анонім"}, format="json").status_code == 401

    # Заблокований користувач -> 403
    assert (
        auth_client(blocked_user).post(url, {"rating": 5, "text": "Блок"}, format="json").status_code
        == 403
    )

    user1_client = auth_client(regular_user)

    # Неіснуючий об'єкт -> 404
    missing_resp = user1_client.post(
        reverse("object-reviews", kwargs={"object_id": 99999}),
        {"rating": 5, "text": "Неіснуючий"},
        format="json",
    )
    assert missing_resp.status_code == 404

    # Невалідна оцінка / порожній текст -> 400
    assert user1_client.post(url, {"rating": 6, "text": "Зависока"}, format="json").status_code == 400
    assert user1_client.post(url, {"rating": 0, "text": "Занизька"}, format="json").status_code == 400
    assert user1_client.post(url, {"rating": 4, "text": "   "}, format="json").status_code == 400

    # Створення першого відгуку -> 201 + оновлення CatalogObject у БД
    r1 = user1_client.post(url, {"rating": 5, "text": "Смачна кава!"}, format="json")
    assert r1.status_code == 201
    assert Review.objects.filter(id=r1.data["id"]).exists()

    sample_object.refresh_from_db()
    assert sample_object.average_rating == 5.0
    assert sample_object.reviews_count == 1

    # Повторний відгук того ж автора на той самий об'єкт -> 409 Conflict
    dup = user1_client.post(url, {"rating": 4, "text": "Другий відгук"}, format="json")
    assert dup.status_code == 409
    assert "detail" in dup.data

    # Другий користувач додає відгук (оцінка 3) -> середній рейтинг стає 4.0
    r2 = auth_client(other_user).post(url, {"rating": 3, "text": "Нормально"}, format="json")
    assert r2.status_code == 201

    refreshed = CatalogObject.objects.get(id=sample_object.id)
    assert refreshed.average_rating == 4.0
    assert refreshed.reviews_count == 2


def test_update_and_delete_review_permissions_and_rating_recalculation(
    api_client, auth_client, regular_user, other_user, blocked_user, moderator_user, sample_object
):
    create_url = reverse("object-reviews", kwargs={"object_id": sample_object.id})
    user1_client = auth_client(regular_user)
    user2_client = auth_client(other_user)

    r1 = user1_client.post(create_url, {"rating": 2, "text": "Посередньо"}, format="json")
    r2 = user2_client.post(create_url, {"rating": 4, "text": "Добре"}, format="json")
    review1_url = reverse("review-detail", kwargs={"review_id": r1.data["id"]})
    review2_url = reverse("review-detail", kwargs={"review_id": r2.data["id"]})
    missing_url = reverse("review-detail", kwargs={"review_id": 99999})

    # Анонім -> 401, чужий користувач -> 403, заблокований -> 403, неіснуючий -> 404
    assert api_client.patch(review1_url, {"rating": 5, "text": "x"}, format="json").status_code == 401
    assert user2_client.patch(review1_url, {"rating": 5, "text": "Чужий"}, format="json").status_code == 403
    assert auth_client(blocked_user).patch(review1_url, {"rating": 5, "text": "Блок"}, format="json").status_code == 403
    assert user1_client.patch(missing_url, {"rating": 5, "text": "Ghost"}, format="json").status_code == 404
    assert user1_client.patch(review1_url, {"rating": 5, "text": "   "}, format="json").status_code == 400

    # Автор оновлює свій відгук (2 -> 5) -> середній рейтинг (5 + 4)/2 = 4.5
    upd = user1_client.patch(review1_url, {"rating": 5, "text": "Змінив думку, супер!"}, format="json")
    assert upd.status_code == 200
    assert upd.data["rating"] == 5
    sample_object.refresh_from_db()
    assert sample_object.average_rating == 4.5
    assert sample_object.reviews_count == 2

    # Чужий звичайний користувач не може видалити -> 403
    assert user2_client.delete(review1_url).status_code == 403

    # Модератор може видалити чужий відгук (r2, rating=4) -> 204, рейтинг стає 5.0
    mod_del = auth_client(moderator_user).delete(review2_url)
    assert mod_del.status_code == 204
    assert not Review.objects.filter(id=r2.data["id"]).exists()
    sample_object.refresh_from_db()
    assert sample_object.average_rating == 5.0
    assert sample_object.reviews_count == 1

    # Власник видаляє останній відгук -> 204, рейтинг скидається у 0.0 / 0
    own_del = user1_client.delete(review1_url)
    assert own_del.status_code == 204
    sample_object.refresh_from_db()
    assert sample_object.average_rating == 0.0
    assert sample_object.reviews_count == 0

    # Повторне видалення -> 404
    assert user1_client.delete(review1_url).status_code == 404
