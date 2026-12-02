import pytest
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from apps.accounts.models import User, UserRole
from apps.catalog.models import CatalogObject, Category


@pytest.fixture
def api_client() -> APIClient:
    return APIClient()


@pytest.fixture
def auth_client():
    """Фабрика DRF APIClient із JWT Bearer-токеном для переданого користувача."""

    def _make_client(user: User) -> APIClient:
        client = APIClient()
        refresh = RefreshToken.for_user(user)
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {refresh.access_token}")
        return client

    return _make_client


@pytest.fixture
def make_user(db):
    counter = {"n": 0}

    def _create(
        username: str | None = None,
        email: str | None = None,
        password: str = "secret123",
        role: str = UserRole.USER,
        is_blocked: bool = False,
        is_superuser: bool = False,
    ) -> User:
        counter["n"] += 1
        idx = counter["n"]
        username = username or f"user_{idx}"
        email = email or f"{username}@kpi.ua"
        user = User.objects.create_user(
            username=username,
            email=email,
            password=password,
            role=role,
            is_blocked=is_blocked,
            is_superuser=is_superuser,
        )
        return user

    return _create


@pytest.fixture
def regular_user(make_user) -> User:
    return make_user(username="student_user", email="student_user@kpi.ua", role=UserRole.USER)


@pytest.fixture
def other_user(make_user) -> User:
    return make_user(username="other_student", email="other_student@kpi.ua", role=UserRole.USER)


@pytest.fixture
def blocked_user(make_user) -> User:
    return make_user(
        username="blocked_user",
        email="blocked_user@kpi.ua",
        role=UserRole.USER,
        is_blocked=True,
    )


@pytest.fixture
def moderator_user(make_user) -> User:
    return make_user(username="moderator_user", email="moderator_user@kpi.ua", role=UserRole.MODERATOR)


@pytest.fixture
def admin_user(make_user) -> User:
    return make_user(username="admin_user", email="admin_user@kpi.ua", role=UserRole.ADMIN)


@pytest.fixture
def sample_category(db) -> Category:
    return Category.objects.create(name="Заклади", slug="places")


@pytest.fixture
def sample_object(db, sample_category, moderator_user) -> CatalogObject:
    return CatalogObject.objects.create(
        name="Кав'ярня «Політехніка»",
        description="Спешелті-кава біля кампусу КПІ.",
        category=sample_category,
        location_or_url="м. Київ, пр-т Берестейський, 37",
        created_by=moderator_user,
    )
