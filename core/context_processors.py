"""Global template context processor for business configuration, role info, and notifications."""

from accounts.permissions import get_user_role, is_admin_user, is_staff_user
from .models import BusinessSettings, Notification


def site_context(request):
    """Inject singleton BusinessSettings, role helpers, and unread count into templates."""
    business = BusinessSettings.objects.first()
    if business is None:
        business = BusinessSettings.get_solo()

    unread_count = 0
    user_role = ''
    if request.user.is_authenticated:
        user_role = get_user_role(request.user)
        unread_count = Notification.objects.filter(
            recipient=request.user, is_read=False
        ).count()

    return {
        'business': business,
        'user_role': user_role,
        'is_admin_role': is_admin_user(request.user),
        'is_staff_role': is_staff_user(request.user),
        'unread_notifications_count': unread_count,
    }
