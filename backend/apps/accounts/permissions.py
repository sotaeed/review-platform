from rest_framework.permissions import BasePermission


class IsModeratorOrAdmin(BasePermission):
    message = "Доступ дозволено лише модератору або адміністратору."

    def has_permission(self, request, view) -> bool:
        user = request.user
        return bool(user and user.is_authenticated and user.is_moderator_or_admin)


class IsNotBlocked(BasePermission):
    message = "Ваш обліковий запис заблоковано модератором."

    def has_permission(self, request, view) -> bool:
        user = request.user
        return bool(user and user.is_authenticated and not user.is_blocked)
