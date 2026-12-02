import time

import pytest
from django.urls import reverse

from apps.accounts.models import UserRole
from apps.catalog.models import CatalogObject, Category
from apps.moderation.models import Complaint
from apps.reviews.models import Review


pytestmark = [pytest.mark.system, pytest.mark.django_db]


def _measure_ms(func, iterations: int = 5) -> tuple[float, float]:
    """Виконує запит задану кількість разів і повертає (avg_ms, max_ms)."""
    # Один прогрівальний запуск для ініціалізації маршрутизатора та з'єднання
    func()
    samples: list[float] = []
    for _ in range(iterations):
        start = time.perf_counter()
        func()
        elapsed_ms = (time.perf_counter() - start) * 1000.0
        samples.append(elapsed_ms)
    return sum(samples) / len(samples), max(samples)


@pytest.fixture
def populated_dataset(db, make_user):
    """Наповнює тестову БД реалістичним обсягом даних для вимірювання продуктивності NFR."""
    moderator = make_user(username="perf_mod", email="perf_mod@kpi.ua", role=UserRole.MODERATOR)
    categories = [
        Category.objects.create(name="Заклади", slug="places"),
        Category.objects.create(name="Товари", slug="products"),
        Category.objects.create(name="Послуги", slug="services"),
        Category.objects.create(name="Курси", slug="courses"),
    ]

    authors = [
        make_user(username=f"perf_user_{i}", email=f"perf_user_{i}@kpi.ua")
        for i in range(15)
    ]

    objects = []
    for i in range(50):
        objects.append(
            CatalogObject.objects.create(
                name=f"Об'єкт каталогу #{i + 1}",
                description=f"Детальний опис об'єкта #{i + 1} для тестування пошуку КПІ.",
                category=categories[i % len(categories)],
                location_or_url=f"м. Київ, вул. Тестова, {i + 1}",
                average_rating=round(3.0 + (i % 20) * 0.1, 2),
                reviews_count=5 if i < 10 else 0,
                created_by=moderator,
            )
        )

    # 100 відгуків для перших 10 об'єктів (по 10 відгуків на об'єкт)
    reviews = []
    for obj_idx in range(10):
        for user_idx in range(10):
            reviews.append(
                Review.objects.create(
                    author=authors[user_idx],
                    catalog_object=objects[obj_idx],
                    rating=(user_idx % 5) + 1,
                    text=f"Відгук користувача {user_idx} про об'єкт {obj_idx}.",
                )
            )

    # 20 активних скарг для черги модерації
    complaints = []
    for idx in range(20):
        complaints.append(
            Complaint.objects.create(
                review=reviews[idx],
                reporter=authors[14],
                reason=f"Тестова скарга #{idx + 1} для перевірки продуктивності.",
            )
        )

    return {
        "moderator": moderator,
        "authors": authors,
        "categories": categories,
        "objects": objects,
        "reviews": reviews,
        "complaints": complaints,
    }


def test_key_read_endpoints_latency_within_nfr(api_client, auth_client, populated_dataset):
    """
    NFR-тест продуктивності (читання):
    ключові GET-ендпоїнти мають відповідати швидше за 200 мс (max < 500 мс).
    """
    target_obj = populated_dataset["objects"][0]
    mod_client = auth_client(populated_dataset["moderator"])

    checks = [
        ("GET /api/health", lambda: api_client.get("/api/health"), 200.0),
        ("GET /api/catalog/categories/", lambda: api_client.get(reverse("catalog-categories")), 200.0),
        ("GET /api/catalog/objects/", lambda: api_client.get(reverse("catalog-objects")), 200.0),
        (
            "GET /api/catalog/objects/?search=КПІ&category=places&ordering=-rating",
            lambda: api_client.get(
                reverse("catalog-objects"),
                {"search": "КПІ", "category": "places", "ordering": "-rating"},
            ),
            200.0,
        ),
        (
            "GET /api/catalog/objects/<id>/",
            lambda: api_client.get(
                reverse("catalog-object-detail", kwargs={"object_id": target_obj.id})
            ),
            200.0,
        ),
        (
            "GET /api/reviews/object/<id>/",
            lambda: api_client.get(
                reverse("object-reviews", kwargs={"object_id": target_obj.id})
            ),
            200.0,
        ),
        (
            "GET /api/moderation/complaints/?status=PENDING",
            lambda: mod_client.get(reverse("moderation-complaints"), {"status": "PENDING"}),
            200.0,
        ),
    ]

    for label, call_fn, avg_limit_ms in checks:
        def _verified_call():
            resp = call_fn()
            assert resp.status_code == 200, f"{label} повернув {resp.status_code}"
            return resp

        avg_ms, max_ms = _measure_ms(_verified_call, iterations=5)
        print(f"[NFR PERF] {label}: avg={avg_ms:.2f} ms, max={max_ms:.2f} ms")
        assert avg_ms < avg_limit_ms, f"{label}: avg {avg_ms:.2f} ms >= {avg_limit_ms} ms"
        assert max_ms < 500.0, f"{label}: max {max_ms:.2f} ms >= 500 ms"


def test_key_write_and_auth_endpoints_latency_within_nfr(api_client, auth_client, populated_dataset):
    """
    NFR-тест продуктивності (автентифікація та запис):
    POST-ендпоїнти (логін, створення відгуку з перерахунком рейтингу, розгляд скарги)
    мають вкладатися у поріг < 500 мс.
    """
    author = populated_dataset["authors"][11]
    author_client = auth_client(author)
    mod_client = auth_client(populated_dataset["moderator"])
    fresh_objects = populated_dataset["objects"][10:16]
    complaints = populated_dataset["complaints"][:6]

    # 1. POST /api/accounts/login/ (включно з перевіркою PBKDF2-хешу та генерацією JWT)
    def _login_call():
        resp = api_client.post(
            reverse("accounts-login"),
            {"username": author.username, "password": "secret123"},
            format="json",
        )
        assert resp.status_code == 200
        return resp

    login_avg, login_max = _measure_ms(_login_call, iterations=3)
    print(f"[NFR PERF] POST /api/accounts/login/: avg={login_avg:.2f} ms, max={login_max:.2f} ms")
    assert login_avg < 500.0
    assert login_max < 500.0

    # 2. POST /api/reviews/object/<id>/ (створення відгуку + агрегація та оновлення рейтингу)
    idx_rev = {"i": 0}

    def _create_review_call():
        obj = fresh_objects[idx_rev["i"]]
        idx_rev["i"] += 1
        resp = author_client.post(
            reverse("object-reviews", kwargs={"object_id": obj.id}),
            {"rating": 5, "text": "Швидкий відгук для NFR-перевірки."},
            format="json",
        )
        assert resp.status_code == 201
        return resp

    rev_avg, rev_max = _measure_ms(_create_review_call, iterations=5)
    print(f"[NFR PERF] POST /api/reviews/object/<id>/: avg={rev_avg:.2f} ms, max={rev_max:.2f} ms")
    assert rev_avg < 200.0
    assert rev_max < 500.0

    # 3. POST /api/moderation/complaints/<id>/resolve/ (приховування відгуку + перерахунок рейтингу)
    idx_comp = {"i": 0}

    def _resolve_call():
        comp = complaints[idx_comp["i"]]
        idx_comp["i"] += 1
        resp = mod_client.post(
            reverse("moderation-complaint-resolve", kwargs={"complaint_id": comp.id}),
            {"action": "HIDE_REVIEW"},
            format="json",
        )
        assert resp.status_code == 200
        return resp

    res_avg, res_max = _measure_ms(_resolve_call, iterations=5)
    print(
        f"[NFR PERF] POST /api/moderation/complaints/<id>/resolve/: avg={res_avg:.2f} ms, max={res_max:.2f} ms"
    )
    assert res_avg < 200.0
    assert res_max < 500.0
