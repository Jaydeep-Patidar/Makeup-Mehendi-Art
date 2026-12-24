import re
from urllib.parse import quote_plus
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models


class BusinessSettings(models.Model):
    """Singleton business configuration editable by Admin."""

    business_name = models.CharField(max_length=120, default='Makeup & Mehendi Art')
    tagline = models.CharField(max_length=200, blank=True, default='')
    email = models.EmailField(blank=True, default='')
    phone = models.CharField(max_length=30, blank=True, default='')
    whatsapp_number = models.CharField(
        max_length=20,
        blank=True,
        default='',
        help_text='Digits only with country code (e.g., 9198XXXXXXXX).',
    )
    instagram_url = models.URLField(blank=True, default='')
    address = models.TextField(blank=True, default='')
    google_maps_embed_url = models.TextField(
        blank=True,
        default='',
        help_text='Paste Google Maps → Share → Embed a map URL or the full <iframe> HTML. Leave blank to auto-map from Address.',
    )
    google_maps_link = models.URLField(
        blank=True,
        default='',
        max_length=500,
        help_text='Regular Google Maps share link for the "Open Maps" button (maps.app.goo.gl links work here).',
    )
    slot_interval_minutes = models.PositiveIntegerField(default=30)
    default_service_duration_minutes = models.PositiveIntegerField(default=60)
    min_cancellation_hours = models.PositiveIntegerField(default=24)
    max_advance_booking_days = models.PositiveIntegerField(default=90)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Business Settings'
        verbose_name_plural = 'Business Settings'

    def __str__(self) -> str:
        return self.business_name

    def clean(self) -> None:
        if self.slot_interval_minutes < 15:
            raise ValidationError({'slot_interval_minutes': 'Slot interval must be at least 15 minutes.'})
        if self.default_service_duration_minutes < 15:
            raise ValidationError(
                {'default_service_duration_minutes': 'Default duration must be at least 15 minutes.'}
            )
        if not self.pk and BusinessSettings.objects.exists():
            raise ValidationError('Only one BusinessSettings instance is allowed.')
        # Normalize Google Maps embed field whether pasted as URL or full <iframe> HTML
        raw = (self.google_maps_embed_url or '').strip()
        if raw:
            if '<iframe' in raw.lower():
                match = re.search(r'src=["\']([^"\']+)["\']', raw, re.IGNORECASE)
                if not match:
                    raise ValidationError(
                        {'google_maps_embed_url': 'Could not find a src="..." URL inside the pasted iframe code.'}
                    )
                raw = match.group(1).strip()
            if 'maps.app.goo.gl' in raw or 'goo.gl/maps' in raw:
                raise ValidationError({
                    'google_maps_embed_url': (
                        'Short share links (maps.app.goo.gl) cannot be embedded. Put that link in '
                        '"Google maps link" instead, and use Share → Embed a map (or leave blank to auto-map from Address).'
                    )
                })
            if not (raw.startswith('https://') and ('google.com/maps/embed' in raw or 'output=embed' in raw)):
                raise ValidationError({
                    'google_maps_embed_url': (
                        'Please paste a valid Google Maps embed URL (https://www.google.com/maps/embed?...) '
                        'or full <iframe> embed code, or leave blank to auto-map from Address.'
                    )
                })
            self.google_maps_embed_url = raw

    @classmethod
    def get_solo(cls) -> 'BusinessSettings':
        obj = cls.objects.first()
        if obj is not None:
            return obj
        defaults = getattr(settings, 'BUSINESS_DEFAULTS', {})
        return cls.objects.create(
            business_name=defaults.get('business_name', 'Makeup & Mehendi Art'),
            phone=defaults.get('phone', ''),
            email=defaults.get('email', ''),
            whatsapp_number=defaults.get('whatsapp_number', ''),
            instagram_url=defaults.get('instagram_url', ''),
            address=defaults.get('address', ''),
            google_maps_embed_url=defaults.get('google_maps_embed_url', ''),
            google_maps_link=defaults.get('google_maps_link', ''),
        )

    @property
    def whatsapp_url(self) -> str:
        digits = ''.join(ch for ch in self.whatsapp_number if ch.isdigit())
        return f'https://wa.me/{digits}' if digits else ''

    @property
    def safe_maps_embed_url(self) -> str:
        """
        Return a valid iframe-embeddable Google Maps URL.
        Short share links (maps.app.goo.gl) are blocked by Google in iframes, so
        fall back to an address-based embed URL when no proper embed URL is saved.
        """
        url = (self.google_maps_embed_url or '').strip()
        if 'google.com/maps/embed' in url or ('google.' in url and 'output=embed' in url):
            return url
        if self.address and self.address.strip():
            return f'https://maps.google.com/maps?q={quote_plus(self.address.strip())}&z=15&output=embed'
        return ''


class BusinessHours(models.Model):
    """Weekly operating hours for the studio."""

    class DayOfWeek(models.IntegerChoices):
        MONDAY = 0, 'Monday'
        TUESDAY = 1, 'Tuesday'
        WEDNESDAY = 2, 'Wednesday'
        THURSDAY = 3, 'Thursday'
        FRIDAY = 4, 'Friday'
        SATURDAY = 5, 'Saturday'
        SUNDAY = 6, 'Sunday'

    day_of_week = models.PositiveSmallIntegerField(choices=DayOfWeek.choices, unique=True)
    open_time = models.TimeField(null=True, blank=True)
    close_time = models.TimeField(null=True, blank=True)
    is_closed = models.BooleanField(default=False)

    class Meta:
        verbose_name = 'Business Hours'
        verbose_name_plural = 'Business Hours'
        ordering = ['day_of_week']

    def __str__(self) -> str:
        day_label = self.get_day_of_week_display()
        if self.is_closed:
            return f'{day_label}: Closed'
        return f'{day_label}: {self.open_time} - {self.close_time}'

    def clean(self) -> None:
        if not self.is_closed:
            if not self.open_time or not self.close_time:
                raise ValidationError('Open and close times are required when the studio is open.')
            if self.close_time <= self.open_time:
                raise ValidationError({'close_time': 'Close time must be after open time.'})


class BusinessHoliday(models.Model):
    """Dates when the studio is closed for appointments."""

    date = models.DateField(unique=True)
    reason = models.CharField(max_length=150)
    is_recurring_yearly = models.BooleanField(default=False)

    class Meta:
        verbose_name = 'Business Holiday'
        verbose_name_plural = 'Business Holidays'
        ordering = ['date']

    def __str__(self) -> str:
        return f'{self.date} - {self.reason}'


class TimeSlot(models.Model):
    """Configurable appointment slot templates."""

    start_time = models.TimeField()
    end_time = models.TimeField()
    label = models.CharField(max_length=60, blank=True, default='')
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['start_time', 'end_time']
        constraints = [
            models.UniqueConstraint(fields=['start_time', 'end_time'], name='unique_time_slot_window'),
        ]

    def __str__(self) -> str:
        prefix = f'{self.label}: ' if self.label else ''
        return f'{prefix}{self.start_time.strftime("%H:%M")} - {self.end_time.strftime("%H:%M")}'

    def clean(self) -> None:
        if self.end_time <= self.start_time:
            raise ValidationError({'end_time': 'End time must be after start time.'})


class Notification(models.Model):
    """In-app notification delivered to customers, staff, or admins."""

    class NotificationType(models.TextChoices):
        BOOKING = 'booking', 'Booking'
        STATUS = 'status', 'Status Update'
        CONTACT = 'contact', 'Contact Enquiry'
        SYSTEM = 'system', 'System'

    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='notifications',
    )
    title = models.CharField(max_length=150)
    message = models.TextField()
    notification_type = models.CharField(
        max_length=30,
        choices=NotificationType.choices,
        default=NotificationType.SYSTEM,
    )
    link_url = models.CharField(max_length=255, blank=True, default='')
    is_read = models.BooleanField(default=False, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['recipient', 'is_read', '-created_at']),
        ]

    def __str__(self) -> str:
        return f'{self.recipient.username}: {self.title}'
