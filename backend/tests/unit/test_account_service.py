from dataclasses import dataclass

import pytest

from apps.accounts.models import UserRole
from apps.accounts.repositories import UserRepository
from apps.accounts.services import AccountError, AccountService


pytestmark = pytest.mark.unit


@dataclass
class FakeUser:
    id: int
    username: str
    email: str
    password: str
    role: str = UserRole.USER
    is_blocked: bool = False


class InMemoryUserRepository(UserRepository):
    """Ізольована тестова реалізація UserRepository без звернення до БД (DIP/LSP)."""

    def __init__(self):
        self._users: dict[int, FakeUser] = {}
        self._next_id = 1

    def get_by_id(self, user_id: int):
        return self._users.get(user_id)

    def exists_by_username(self, username: str) -> bool:
        target = username.lower()
        return any(u.username.lower() == target for u in self._users.values())

    def exists_by_email(self, email: str) -> bool:
        target = email.lower()
        return any(u.email.lower() == target for u in self._users.values())

    def create_user(self, username: str, email: str, password: str):
        user = FakeUser(
            id=self._next_id,
            username=username,
            email=email,
            password=password,
            role=UserRole.USER,
            is_blocked=False,
        )
        self._users[self._next_id] = user
        self._next_id += 1
        return user

    def set_blocked(self, user_id: int, is_blocked: bool):
        user = self._users.get(user_id)
        if user is None:
            return None
        user.is_blocked = is_blocked
        return user


def test_register_success_normalizes_username_and_email():
    repo = InMemoryUserRepository()
    service = AccountService(repo)

    user = service.register("  oleksandr  ", "  Oleksandr@KPI.UA  ", "secret123")

    assert user.id == 1
    assert user.username == "oleksandr"
    assert user.email == "oleksandr@kpi.ua"
    assert user.role == UserRole.USER
    assert user.is_blocked is False


def test_register_accepts_boundary_lengths():
    service = AccountService(InMemoryUserRepository())

    user = service.register("abc", "a@b.ua", "123456")

    assert user.username == "abc"
    assert user.password == "123456"


@pytest.mark.parametrize("username", ["", "   ", "ab", "  ab  "])
def test_register_rejects_short_or_blank_username(username):
    service = AccountService(InMemoryUserRepository())

    with pytest.raises(AccountError, match="щонайменше 3 символи"):
        service.register(username, "valid@kpi.ua", "secret123")


@pytest.mark.parametrize("password", ["", "12345", "abc"])
def test_register_rejects_short_password(password):
    service = AccountService(InMemoryUserRepository())

    with pytest.raises(AccountError, match="щонайменше 6 символів"):
        service.register("validuser", "valid@kpi.ua", password)


def test_register_rejects_duplicate_username_case_insensitive():
    service = AccountService(InMemoryUserRepository())
    service.register("StudentKPI", "s1@kpi.ua", "secret123")

    with pytest.raises(AccountError, match="ім'ям вже існує"):
        service.register("studentkpi", "s2@kpi.ua", "secret123")


def test_register_rejects_duplicate_email_case_insensitive():
    service = AccountService(InMemoryUserRepository())
    service.register("student1", "Student@KPI.UA", "secret123")

    with pytest.raises(AccountError, match="email вже зареєстрований"):
        service.register("student2", "  student@kpi.ua ", "secret123")
