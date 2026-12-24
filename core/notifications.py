"""Safe email and in-app notification helpers with graceful failure handling."""

import logging
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.mail import send_mail
from django.db.models import Q
from .models import BusinessSettings, Notification

logger = logging.getLogger(__name__)
User = get_user_model()


def create_notification(
    recipient,
    title: str,
    message: str,
    notification_type: str = Notification.NotificationType.SYSTEM,
    link_url: str = '',
) -> Notification | None:
    """Create an in-app notification safely."""
    if recipient is None:
        return None
    try:
        return Notification.objects.create(
            recipient=recipient,
            title=title[:150],
            message=message,
            notification_type=notification_type,
            link_url=link_url[:255],
        )
    except Exception:
        logger.exception('Failed to create in-app notification for user %s', getattr(recipient, 'pk', None))
        return None


def notify_admins(
    title: str,
    message: str,
    notification_type: str = Notification.NotificationType.SYSTEM,
    link_url: str = '',
) -> int:
    """Create in-app notifications for all superusers and Admin group members."""
    admins = User.objects.filter(
        Q(is_superuser=True) | Q(groups__name='Admin'),
        is_active=True,
    ).distinct()
    count = 0
    for admin_user in admins:
        if create_notification(admin_user, title, message, notification_type, link_url):
            count += 1
    return count


def send_safe_email(subject: str, body: str, recipient_list: list[str], from_email: str | None = None) -> bool:
    """
    Send email without raising exceptions so SMTP outages never crash user flows.
    Returns True on success, False on failure or skipped empty recipients.
    """
    recipients = [addr.strip() for addr in recipient_list if addr and addr.strip()]
    if not recipients:
        logger.info('Email skipped (no recipients): %s', subject)
        return False

    sender = (from_email or getattr(settings, 'DEFAULT_FROM_EMAIL', '') or '').strip()
    if not sender or '@' not in sender:
        sender = 'no-reply@example.com'

    try:
        send_mail(
            subject=subject,
            message=body,
            from_email=sender,
            recipient_list=recipients,
            fail_silently=False,
        )
        return True
    except Exception:
        logger.exception('Email delivery failed for subject "%s" to %s', subject, recipients)
        return False


def get_admin_notification_emails() -> list[str]:
    """Return configured admin email(s) from settings and BusinessSettings."""
    emails = []
    env_admin = getattr(settings, 'ADMIN_EMAIL', '').strip()
    if env_admin and '@' in env_admin:
        emails.append(env_admin)
    business = BusinessSettings.objects.first()
    if business and business.email and business.email not in emails:
        emails.append(business.email)
    return emails
