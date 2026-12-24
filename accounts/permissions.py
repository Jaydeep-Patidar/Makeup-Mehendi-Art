"""Role-based access control helpers, decorators, and class-based view mixins."""

from functools import wraps
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect

ROLE_CUSTOMER = 'Customer'
ROLE_STAFF = 'Staff'
ROLE_ADMIN = 'Admin'


def get_user_role(user) -> str:
    """Return canonical role name for an authenticated user."""
    if not user or not user.is_authenticated:
        return ''
    if user.is_superuser or user.groups.filter(name=ROLE_ADMIN).exists():
        return ROLE_ADMIN
    if user.groups.filter(name=ROLE_STAFF).exists() or hasattr(user, 'staff_profile'):
        return ROLE_STAFF
    return ROLE_CUSTOMER


def is_admin_user(user) -> bool:
    return bool(
        user
        and user.is_authenticated
        and (user.is_superuser or user.groups.filter(name=ROLE_ADMIN).exists())
    )


def is_staff_user(user) -> bool:
    if not user or not user.is_authenticated:
        return False
    if is_admin_user(user):
        return True
    return user.groups.filter(name=ROLE_STAFF).exists() or hasattr(user, 'staff_profile')


def is_customer_user(user) -> bool:
    return bool(user and user.is_authenticated and get_user_role(user) == ROLE_CUSTOMER)


def role_required(*allowed_roles: str):
    """Decorator enforcing backend RBAC using Django Groups & superuser status."""
    def decorator(view_func):
        @login_required
        @wraps(view_func)
        def _wrapped(request, *args, **kwargs):
            user_role = get_user_role(request.user)
            if request.user.is_superuser or user_role in allowed_roles:
                return view_func(request, *args, **kwargs)
            raise PermissionDenied('You do not have permission to access this page.')
        return _wrapped
    return decorator


def admin_required(view_func):
    return role_required(ROLE_ADMIN)(view_func)


def staff_required(view_func):
    return role_required(ROLE_STAFF, ROLE_ADMIN)(view_func)


def customer_required(view_func):
    return role_required(ROLE_CUSTOMER, ROLE_ADMIN)(view_func)


class RoleRequiredMixin(LoginRequiredMixin):
    """CBV mixin enforcing backend RBAC."""

    allowed_roles: tuple[str, ...] = ()

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        user_role = get_user_role(request.user)
        if request.user.is_superuser or user_role in self.allowed_roles:
            return super().dispatch(request, *args, **kwargs)
        raise PermissionDenied('You do not have permission to access this page.')


class AdminRequiredMixin(RoleRequiredMixin):
    allowed_roles = (ROLE_ADMIN,)


class StaffRequiredMixin(RoleRequiredMixin):
    allowed_roles = (ROLE_STAFF, ROLE_ADMIN)


class CustomerRequiredMixin(RoleRequiredMixin):
    allowed_roles = (ROLE_CUSTOMER, ROLE_ADMIN)


def redirect_for_role(user):
    """Return redirect response to the appropriate dashboard for the user's role."""
    role = get_user_role(user)
    if role == ROLE_ADMIN:
        return redirect('dashboard:admin_overview')
    if role == ROLE_STAFF:
        return redirect('dashboard:staff_overview')
    return redirect('dashboard:customer_overview')
