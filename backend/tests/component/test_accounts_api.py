import pytest
from django.urls import reverse

from apps.accounts.models import User, UserRole


pytestmark = [pytest.mark.component, pytest.mark.django_db]


def test_health_endpoint_returns_ok_and_database_type(api_client):
    resp_no_slash = api_client.get("/api/health")
    resp_slash = api_client.get("/api/health/")

    assert resp_no_slash.status_code == 200
    assert resp_slash.status_code == 200
    assert resp_no_slash.data == {"status": "ok", "database": "sqlite"}


def test_register_creates_user_in_db_and_returns_jwt_and_profile(api_client):
    resp = api_client.post(
        reverse("accounts-register"),
        {
            "username": "  new_student  ",
            "email": "New.Student@KPI.UA",
            "password": "password123",
        },
        format="json",
    )

    assert resp.status_code == 201
    assert set(resp.data.keys()) == {"user", "access", "refresh"}
    user_payload = resp.data["user"]
    assert set(user_payload.keys()) == {
        "id",
        "username",
        "email",
        "role",
        "is_blocked",
        "date_joined",
    }
    assert user_payload["username"] == "new_student"
    assert user_payload["email"] == "new.student@kpi.ua"
    assert user_payload["role"] == UserRole.USER
    assert user_payload["is_blocked"] is False

    db_user = User.objects.get(id=user_payload["id"])
    assert db_user.username == "new_student"
    assert db_user.email == "new.student@kpi.ua"
    assert db_user.password != "password123"
    assert db_user.check_password("password123") is True
    assert str(db_user) == "new_student (USER)"


@pytest.mark.parametrize(
    "payload",
    [
        {"username": "ab", "email": "valid@kpi.ua", "password": "password123"},
        {"username": "valid_user", "email": "not-an-email", "password": "password123"},
        {"username": "valid_user", "email": "valid@kpi.ua", "password": "123"},
        {"username": "valid_user", "email": "valid@kpi.ua"},
    ],
)
def test_register_returns_400_on_invalid_payload(api_client, payload):
    resp = api_client.post(reverse("accounts-register"), payload, format="json")

    assert resp.status_code == 400
    assert User.objects.count() == 0


def test_register_returns_400_on_duplicate_username_or_email(api_client, regular_user):
    dup_username = api_client.post(
        reverse("accounts-register"),
        {
            "username": regular_user.username.upper(),
            "email": "unique@kpi.ua",
            "password": "password123",
        },
        format="json",
    )
    assert dup_username.status_code == 400
    assert "detail" in dup_username.data

    dup_email = api_client.post(
        reverse("accounts-register"),
        {
            "username": "unique_user",
            "email": regular_user.email.upper(),
            "password": "password123",
        },
        format="json",
    )
    assert dup_email.status_code == 400
    assert "detail" in dup_email.data


def test_login_and_token_refresh_success_and_invalid_credentials(api_client, regular_user):
    login_resp = api_client.post(
        reverse("accounts-login"),
        {"username": regular_user.username, "password": "secret123"},
        format="json",
    )
    assert login_resp.status_code == 200
    assert set(login_resp.data.keys()) == {"access", "refresh", "user"}
    assert login_resp.data["user"]["id"] == regular_user.id
    assert login_resp.data["user"]["role"] == UserRole.USER

    refresh_resp = api_client.post(
        reverse("accounts-token-refresh"),
        {"refresh": login_resp.data["refresh"]},
        format="json",
    )
    assert refresh_resp.status_code == 200
    assert "access" in refresh_resp.data

    bad_login = api_client.post(
        reverse("accounts-login"),
        {"username": regular_user.username, "password": "wrong_password"},
        format="json",
    )
    assert bad_login.status_code == 401

    bad_refresh = api_client.post(
        reverse("accounts-token-refresh"),
        {"refresh": "invalid.jwt.token"},
        format="json",
    )
    assert bad_refresh.status_code == 401


def test_profile_endpoint_requires_authentication(api_client, auth_client, regular_user):
    anon_resp = api_client.get(reverse("accounts-me"))
    assert anon_resp.status_code == 401

    client = auth_client(regular_user)
    auth_resp = client.get(reverse("accounts-me"))
    assert auth_resp.status_code == 200
    assert auth_resp.data["id"] == regular_user.id
    assert auth_resp.data["username"] == regular_user.username
    assert auth_resp.data["email"] == regular_user.email
    assert auth_resp.data["is_blocked"] is False
