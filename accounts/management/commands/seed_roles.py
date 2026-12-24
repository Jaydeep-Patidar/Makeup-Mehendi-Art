"""Idempotent management command to seed Django Groups and Permissions for RBAC."""

from django.contrib.auth.models import Group, Permission
from django.contrib.contenttypes.models import ContentType
from django.core.management.base import BaseCommand

ROLE_PERMISSIONS = {
    'Customer': [
        ('bookings', 'add_booking'),
        ('bookings', 'view_booking'),
        ('customers', 'view_customerprofile'),
        ('customers', 'change_customerprofile'),
        ('core', 'view_notification'),
        ('core', 'change_notification'),
    ],
    'Staff': [
        ('bookings', 'view_booking'),
        ('bookings', 'update_assigned_booking_status'),
        ('staff', 'view_staffprofile'),
        ('staff', 'change_staffprofile'),
        ('staff', 'view_staffavailability'),
        ('staff', 'add_staffavailability'),
        ('staff', 'change_staffavailability'),
        ('core', 'view_notification'),
        ('core', 'change_notification'),
    ],
    'Admin': 'ALL',
}


class Command(BaseCommand):
    help = 'Create or update Customer, Staff, and Admin groups with appropriate permissions.'

    def handle(self, *args, **options):
        app_labels = {
            'core', 'accounts', 'customers', 'staff',
            'services', 'portfolio', 'testimonials', 'bookings', 'contact',
        }
        for role_name, perms_spec in ROLE_PERMISSIONS.items():
            group, created = Group.objects.get_or_create(name=role_name)
            if perms_spec == 'ALL':
                cts = ContentType.objects.filter(app_label__in=app_labels)
                perms = Permission.objects.filter(content_type__in=cts)
                group.permissions.set(perms)
            else:
                perm_objs = []
                for app_label, codename in perms_spec:
                    perm = Permission.objects.filter(
                        content_type__app_label=app_label,
                        codename=codename,
                    ).first()
                    if perm:
                        perm_objs.append(perm)
                    else:
                        self.stdout.write(
                            self.style.WARNING(f'Permission not found: {app_label}.{codename}')
                        )
                group.permissions.set(perm_objs)
            action = 'Created' if created else 'Updated'
            self.stdout.write(
                self.style.SUCCESS(f'{action} group "{role_name}" ({group.permissions.count()} permissions).')
            )
