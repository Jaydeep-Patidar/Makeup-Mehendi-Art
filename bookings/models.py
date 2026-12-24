import datetime
import secrets
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from services.models import Service
from staff.models import StaffProfile


def generate_booking_reference(appointment_date: datetime.date | None = None) -> str:
    """Generate a unique human-readable booking reference like MMA-20261224-A3F9."""
    date_part = (appointment_date or datetime.date.today()).strftime('%Y%m%d')
    token = secrets.token_hex(2).upper()
    return f'MMA-{date_part}-{token}'


class Booking(models.Model):
    """Appointment booking with overlap prevention, staff assignment, and lifecycle status."""

    class Status(models.TextChoices):
        PENDING = 'Pending', 'Pending'
        CONFIRMED = 'Confirmed', 'Confirmed'
        COMPLETED = 'Completed', 'Completed'
        CANCELLED = 'Cancelled', 'Cancelled'
        REJECTED = 'Rejected', 'Rejected'

    ACTIVE_STATUSES = (Status.PENDING, Status.CONFIRMED)

    booking_reference = models.CharField(max_length=24, unique=True, editable=False, db_index=True)
    customer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='bookings',
    )
    service = models.ForeignKey(
        Service,
        on_delete=models.PROTECT,
        related_name='bookings',
    )
    assigned_staff = models.ForeignKey(
        StaffProfile,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='assigned_bookings',
    )
    customer_name = models.CharField(max_length=100)
    customer_email = models.EmailField()
    customer_phone = models.CharField(max_length=20)
    appointment_date = models.DateField(db_index=True)
    start_time = models.TimeField()
    end_time = models.TimeField()
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True,
    )
    customer_message = models.TextField(blank=True, default='')
    internal_notes = models.TextField(blank=True, default='')
    cancellation_reason = models.TextField(blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-appointment_date', '-start_time', '-created_at']
        indexes = [
            models.Index(fields=['appointment_date', 'status']),
            models.Index(fields=['assigned_staff', 'appointment_date', 'start_time', 'end_time']),
            models.Index(fields=['customer', '-created_at']),
        ]
        permissions = [
            ('manage_all_bookings', 'Can manage all bookings'),
            ('update_assigned_booking_status', 'Can update status of assigned bookings'),
        ]

    def __str__(self) -> str:
        return f'{self.booking_reference} - {self.service.title} ({self.appointment_date} {self.start_time:%H:%M})'

    def compute_end_time(self) -> datetime.time:
        duration = self.service.duration_minutes if self.service_id else 60
        start_dt = datetime.datetime.combine(self.appointment_date, self.start_time)
        end_dt = start_dt + datetime.timedelta(minutes=duration)
        # Cap at 23:59:59 if a late slot would wrap past midnight
        if end_dt.date() > self.appointment_date:
            return datetime.time(23, 59, 59)
        return end_dt.time()

    def clean(self) -> None:
        if self.start_time and self.appointment_date and self.service_id and not self.end_time:
            self.end_time = self.compute_end_time()

        if self.start_time and self.end_time and self.end_time <= self.start_time:
            raise ValidationError({'end_time': 'End time must be after start time.'})

        # Prevent overlapping active bookings for the same staff member
        if (
            self.assigned_staff_id
            and self.appointment_date
            and self.start_time
            and self.end_time
            and self.status in self.ACTIVE_STATUSES
        ):
            conflict_qs = Booking.objects.filter(
                assigned_staff_id=self.assigned_staff_id,
                appointment_date=self.appointment_date,
                status__in=self.ACTIVE_STATUSES,
                start_time__lt=self.end_time,
                end_time__gt=self.start_time,
            )
            if self.pk:
                conflict_qs = conflict_qs.exclude(pk=self.pk)
            if conflict_qs.exists():
                raise ValidationError(
                    'The selected staff member already has an overlapping appointment at this time.'
                )

    def save(self, *args, **kwargs):
        if not self.booking_reference:
            ref = generate_booking_reference(self.appointment_date)
            while Booking.objects.filter(booking_reference=ref).exists():
                ref = generate_booking_reference(self.appointment_date)
            self.booking_reference = ref
        if self.start_time and self.appointment_date and self.service_id and not self.end_time:
            self.end_time = self.compute_end_time()
        super().save(*args, **kwargs)
