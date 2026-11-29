from apps.accounts.models import User
from apps.accounts.repositories import UserRepository


class AccountError(Exception):
    """Базова помилка домену accounts."""


class AccountService:
    def __init__(self, users: UserRepository):
        self._users = users

    def register(self, username: str, email: str, password: str) -> User:
        username = username.strip()
        email = email.strip().lower()

        if len(username) < 3:
            raise AccountError("Ім'я користувача має містити щонайменше 3 символи.")
        if len(password) < 6:
            raise AccountError("Пароль має містити щонайменше 6 символів.")
        if self._users.exists_by_username(username):
            raise AccountError("Користувач із таким ім'ям вже існує.")
        if self._users.exists_by_email(email):
            raise AccountError("Користувач із таким email вже зареєстрований.")

        return self._users.create_user(username=username, email=email, password=password)
