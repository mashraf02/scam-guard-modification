from rest_framework.permissions import SAFE_METHODS, BasePermission


def role_of(user) -> str:
    if not user or not user.is_authenticated:
        return "visitor"
    if user.is_superuser:
        return "admin"
    return getattr(user, "role", "user")


def is_moderator(user) -> bool:
    return role_of(user) in {"moderator", "admin"}


def is_admin(user) -> bool:
    return role_of(user) == "admin"


class IsModerator(BasePermission):
    def has_permission(self, request, view):
        return is_moderator(request.user)


class IsAdminRole(BasePermission):
    def has_permission(self, request, view):
        return is_admin(request.user)


class IsAnalyst(BasePermission):
    def has_permission(self, request, view):
        return role_of(request.user) in {"analyst", "moderator", "admin"}


class IsOwnerOrModerator(BasePermission):
    owner_field = "author"

    def has_object_permission(self, request, view, obj):
        if request.method in SAFE_METHODS and getattr(view, "public_read", True):
            return True
        owner_id = getattr(obj, f"{getattr(view, 'owner_field', self.owner_field)}_id", None)
        return is_moderator(request.user) or (request.user.is_authenticated and owner_id == request.user.id)
