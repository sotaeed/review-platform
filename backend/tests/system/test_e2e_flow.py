import base64
import json

import pytest
from django.urls import reverse
from rest_framework.test import APIClient

from apps.accounts.models import User, UserRole
from apps.catalog.models import CatalogObject, Category
from apps.moderation.models import ComplaintStatus
from apps.reviews.entities import ReviewStatus


pytestmark = [pytest.mark.system, pytest.mark.django_db]


def test_full_end_to_end_user_and_moderation_lifecycle(moderator_user):
    """
    Повний E2E-сценарій:
    реєстрація → логін → перегляд каталогу → додавання відгуку →
    скарга → модерація (приховування) → перевірка оновленого рейтингу → блокування порушника.
    """
    client = APIClient()

    # 0. Початкове наповнення каталогу (категорія + об'єкт)
    cat_places = Category.objects.create(name="Заклади", slug="places")
    cat_courses = Category.objects.create(name="Навчальні курси", slug="courses")
    cafe = CatalogObject.objects.create(
        name="Кав'ярня «Політехніка»",
        description="Спешелті-кава та Wi-Fi поруч із кампусом КПІ.",
        category=cat_places,
        location_or_url="м. Київ, пр-т Берестейський, 37",
        created_by=moderator_user,
    )
    CatalogObject.objects.create(
        name="Курс «Архітектура програмних систем»",
        description="SOLID, модульний моноліт, REST API.",
        category=cat_courses,
        location_or_url="https://kpi.ua",
        created_by=moderator_user,
    )

    # 1. Health check
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.data["status"] == "ok"

    # 2. Реєстрація двох користувачів (добросовісний користувач + спамер)
    reg_alice = client.post(
        reverse("accounts-register"),
        {"username": "alice_kpi", "email": "alice@kpi.ua", "password": "Password123!"},
        format="json",
    )
    assert reg_alice.status_code == 201
    assert reg_alice.data["user"]["role"] == UserRole.USER

    reg_spammer = client.post(
        reverse("accounts-register"),
        {"username": "spammer_kpi", "email": "spammer@kpi.ua", "password": "Password123!"},
        format="json",
    )
    assert reg_spammer.status_code == 201
    spammer_id = reg_spammer.data["user"]["id"]

    # 3. Логін обох користувачів та модератора (JWT)
    login_alice = client.post(
        reverse("accounts-login"),
        {"username": "alice_kpi", "password": "Password123!"},
        format="json",
    )
    assert login_alice.status_code == 200
    alice_client = APIClient()
    alice_client.credentials(HTTP_AUTHORIZATION=f"Bearer {login_alice.data['access']}")

    # Перевірка профілю та оновлення токена
    me_resp = alice_client.get(reverse("accounts-me"))
    assert me_resp.status_code == 200
    assert me_resp.data["username"] == "alice_kpi"

    refresh_resp = client.post(
        reverse("accounts-token-refresh"),
        {"refresh": login_alice.data["refresh"]},
        format="json",
    )
    assert refresh_resp.status_code == 200
    assert "access" in refresh_resp.data

    login_spammer = client.post(
        reverse("accounts-login"),
        {"username": "spammer_kpi", "password": "Password123!"},
        format="json",
    )
    assert login_spammer.status_code == 200
    spammer_client = APIClient()
    spammer_client.credentials(HTTP_AUTHORIZATION=f"Bearer {login_spammer.data['access']}")

    login_mod = client.post(
        reverse("accounts-login"),
        {"username": moderator_user.username, "password": "secret123"},
        format="json",
    )
    assert login_mod.status_code == 200
    mod_client = APIClient()
    mod_client.credentials(HTTP_AUTHORIZATION=f"Bearer {login_mod.data['access']}")

    # 4. Перегляд каталогу: категорії, пошук, фільтрація, картка об'єкта
    cats_resp = alice_client.get(reverse("catalog-categories"))
    assert cats_resp.status_code == 200
    assert len(cats_resp.data) == 2

    catalog_resp = alice_client.get(
        reverse("catalog-objects"),
        {"search": "кава", "category": "places", "ordering": "-rating"},
    )
    assert catalog_resp.status_code == 200
    assert len(catalog_resp.data) == 1
    target_object_id = catalog_resp.data[0]["id"]
    assert target_object_id == cafe.id

    detail_before = alice_client.get(
        reverse("catalog-object-detail", kwargs={"object_id": target_object_id})
    )
    assert detail_before.status_code == 200
    assert detail_before.data["average_rating"] == 0.0
    assert detail_before.data["reviews_count"] == 0

    # 5. Додавання відгуків (alice: 5, spammer: 1) -> середній рейтинг = 3.0, кількість = 2
    rev_alice = alice_client.post(
        reverse("object-reviews", kwargs={"object_id": target_object_id}),
        {"rating": 5, "text": "Дуже смачний фільтр і приємна атмосфера!"},
        format="json",
    )
    assert rev_alice.status_code == 201

    rev_spammer = spammer_client.post(
        reverse("object-reviews", kwargs={"object_id": target_object_id}),
        {"rating": 1, "text": "КУПУЙТЕ НАШ СПАМ НА http://spam.invalid"},
        format="json",
    )
    assert rev_spammer.status_code == 201
    spam_review_id = rev_spammer.data["id"]

    detail_mid = alice_client.get(
        reverse("catalog-object-detail", kwargs={"object_id": target_object_id})
    )
    assert detail_mid.data["average_rating"] == 3.0
    assert detail_mid.data["reviews_count"] == 2

    # 6. Подання скарги на спам-відгук
    complaint_resp = alice_client.post(
        reverse("moderation-complaints"),
        {"review_id": spam_review_id, "reason": "Рекламний спам із підозрілим посиланням"},
        format="json",
    )
    assert complaint_resp.status_code == 201
    complaint_id = complaint_resp.data["id"]
    assert complaint_resp.data["status"] == ComplaintStatus.PENDING

    # 7. Модератор переглядає чергу скарг і приховує відгук
    queue_resp = mod_client.get(reverse("moderation-complaints"), {"status": "PENDING"})
    assert queue_resp.status_code == 200
    assert [c["id"] for c in queue_resp.data] == [complaint_id]

    resolve_resp = mod_client.post(
        reverse("moderation-complaint-resolve", kwargs={"complaint_id": complaint_id}),
        {"action": "HIDE_REVIEW"},
        format="json",
    )
    assert resolve_resp.status_code == 200
    assert resolve_resp.data["status"] == ComplaintStatus.RESOLVED
    assert resolve_resp.data["review_status"] == ReviewStatus.HIDDEN.value
    assert resolve_resp.data["resolved_by_username"] == moderator_user.username
    assert resolve_resp.data["resolved_at"] is not None

    # 8. Перевірка оновленого рейтингу та списку видимих відгуків
    detail_after = alice_client.get(
        reverse("catalog-object-detail", kwargs={"object_id": target_object_id})
    )
    assert detail_after.status_code == 200
    assert detail_after.data["average_rating"] == 5.0
    assert detail_after.data["reviews_count"] == 1

    visible_reviews = alice_client.get(
        reverse("object-reviews", kwargs={"object_id": target_object_id})
    )
    assert visible_reviews.status_code == 200
    assert len(visible_reviews.data) == 1
    assert visible_reviews.data[0]["id"] == rev_alice.data["id"]

    # 9. Блокування порушника та перевірка обмеження прав
    block_resp = mod_client.post(
        reverse("moderation-user-block", kwargs={"user_id": spammer_id}),
        {"is_blocked": True},
        format="json",
    )
    assert block_resp.status_code == 200
    assert block_resp.data["is_blocked"] is True

    blocked_attempt = spammer_client.post(
        reverse("moderation-complaints"),
        {"review_id": rev_alice.data["id"], "reason": "Помста"},
        format="json",
    )
    assert blocked_attempt.status_code == 403


def test_security_and_cors_nfr_validation(api_client):
    """Валідація NFR-01 (безпека паролів і JWT) та NFR-04 (CORS-заголовки для SPA)."""
    # NFR-04: CORS-заголовок для дозволеного origin фронтенду
    cors_resp = api_client.get("/api/health", HTTP_ORIGIN="http://localhost:5173")
    assert cors_resp.status_code == 200
    assert cors_resp["Access-Control-Allow-Origin"] == "http://localhost:5173"

    # NFR-01: Хешування паролів (PBKDF2) та відсутність пароля у JWT payload
    reg = api_client.post(
        reverse("accounts-register"),
        {"username": "sec_user", "email": "sec@kpi.ua", "password": "MySecretPassword!"},
        format="json",
    )
    assert reg.status_code == 201
    user = User.objects.get(username="sec_user")
    assert user.password.startswith("pbkdf2_sha256$")
    assert "MySecretPassword!" not in user.password

    access_token = reg.data["access"]
    payload_segment = access_token.split(".")[1]
    padded = payload_segment + "=" * (-len(payload_segment) % 4)
    decoded_payload = json.loads(base64.urlsafe_b64decode(padded).decode("utf-8"))
    assert "password" not in decoded_payload
    assert str(user.id) == str(decoded_payload["user_id"])
