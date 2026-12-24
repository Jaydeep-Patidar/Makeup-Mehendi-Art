from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from core.validators import validate_image_file


class StaffProfile(models.Model):
    """Artist / staff member profile linked 1:1 to auth.User."""

    class Specialty(models.TextChoices):
        MAKEUP = 'makeup', 'Makeup'
        MEHENDI = 'mehendi', 'Mehendi'
        BRIDAL = 'bridal', 'Bridal Specialist'
        BOTH = 'both', 'Makeup & Mehendi'

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='staff_profile',
    )
    display_name = models.CharField(max_length=100)
    title = models.CharField(max_length=100, blank=True, default='Artist')
    specialty = models.CharField(
        max_length=50,
        choices=Specialty.choices,
        default=Specialty.BOTH,
    )
    bio = models.TextField(blank=True, default='')
    phone = models.CharField(max_length=20, blank=True, default='')
    avatar = models.ImageField(
        upload_to='staff/',
        blank=True,
        null=True,
        validators=[validate_image_file],
    )
    is_accepting_bookings = models.BooleanField(default=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Staff Profile'
        verbose_name_plural = 'Staff Profiles'
        ordering = ['display_name']

    def __str__(self) -> str:
        return f'{self.display_name} ({self.get_specialty_display()})'


class StaffAvailability(models.Model):
    """Weekly recurring schedule per staff member."""

    class DayOfWeek(models.IntegerChoices):
        MONDAY = 0, 'Monday'
        TUESDAY = 1, 'Tuesday'
        WEDNESDAY = 2, 'Wednesday'
        THURSDAY = 3, 'Thursday'
        FRIDAY = 4, 'Friday'
        SATURDAY = 5, 'Saturday'
        SUNDAY = 6, 'Sunday'

    staff = models.ForeignKey(
        StaffProfile,
        on_delete=models.CASCADE,
        related_name='availabilities',
    )
    day_of_week = models.PositiveSmallIntegerField(choices=DayOfWeek.choices)
    start_time = models.TimeField()
    end_time = models.TimeField()
    is_available = models.BooleanField(default=True)

    class Meta:
        verbose_name = 'Staff Availability'
        verbose_name_plural = 'Staff Availabilities'
        ordering = ['staff', 'day_of_week']
        constraints = [
            models.UniqueConstraint(
                fields=['staff', 'day_of_week'],
                name='unique_staff_day_availability',
            ),
        ]

    def __str__(self) -> str:
        status = f'{self.start_time:%H:%M}-{self.end_time:%H:%M}' if self.is_available else 'Unavailable'
        return f'{self.staff.display_name} - {self.get_day_of_week_display()} ({status})'

    def clean(self) -> None:
        if self.is_available and self.end_time <= self.start_time:
            raise ValidationError({'end_time': 'End time must be after start time.'})
