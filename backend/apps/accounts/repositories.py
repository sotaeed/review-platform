from abc import ABC, abstractmethod

from apps.accounts.models import User, UserRole


class UserRepository(ABC):
    @abstractmethod
    def get_by_id(self, user_id: int) -> User | None: ...

    @abstractmethod
    def exists_by_username(self, username: str) -> bool: ...

    @abstractmethod
    def exists_by_email(self, email: str) -> bool: ...

    @abstractmethod
    def create_user(self, username: str, email: str, password: str) -> User: ...

    @abstractmethod
    def set_blocked(self, user_id: int, is_blocked: bool) -> User | None: ...


class DjangoUserRepository(UserRepository):
    def get_by_id(self, user_id: int) -> User | None:
        return User.objects.filter(id=user_id).first()

    def exists_by_username(self, username: str) -> bool:
        return User.objects.filter(username__iexact=username).exists()

    def exists_by_email(self, email: str) -> bool:
        return User.objects.filter(email__iexact=email).exists()

    def create_user(self, username: str, email: str, password: str) -> User:
        return User.objects.create_user(
            username=username,
            email=email,
            password=password,
            role=UserRole.USER,
        )

    def set_blocked(self, user_id: int, is_blocked: bool) -> User | None:
        user = self.get_by_id(user_id)
        if user is None:
            return None
        user.is_blocked = is_blocked
        user.save(update_fields=["is_blocked"])
        return user
