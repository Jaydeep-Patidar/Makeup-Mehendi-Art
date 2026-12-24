"""
Booking engine service layer.
All availability checks, concurrency locking, status transitions, and
notifications live here rather than inside view functions.
"""

import datetime
import logging
import threading
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import OperationalError, connection, transaction
from django.utils import timezone
from core.models import BusinessHoliday, BusinessHours, BusinessSettings, Notification, TimeSlot
from core.notifications import (
    create_notification,
    get_admin_notification_emails,
    notify_admins,
    send_safe_email,
)
from services.models import Service
from staff.models import StaffAvailability, StaffProfile
from .models import Booking

logger = logging.getLogger(__name__)

# In-process lock guarding SQLite concurrent threads (PostgreSQL uses row-level FOR UPDATE).
_BOOKING_LOCKS_GUARD = threading.Lock()
_BOOKING_LOCKS: dict[str, threading.Lock] = {}


def _get_booking_lock(key: str) -> threading.Lock:
    with _BOOKING_LOCKS_GUARD:
        lock = _BOOKING_LOCKS.get(key)
        if lock is None:
            lock = threading.Lock()
            _BOOKING_LOCKS[key] = lock
        return lock


def is_holiday(target_date: datetime.date) -> BusinessHoliday | None:
    """Return matching BusinessHoliday if the studio is closed on target_date."""
    exact = BusinessHoliday.objects.filter(date=target_date).first()
    if exact:
        return exact
    return BusinessHoliday.objects.filter(
        is_recurring_yearly=True,
        date__month=target_date.month,
        date__day=target_date.day,
    ).first()


def get_operating_window(target_date: datetime.date) -> tuple[datetime.time, datetime.time] | None:
    """Return (open_time, close_time) for target_date, or None if closed."""
    hours = BusinessHours.objects.filter(day_of_week=target_date.weekday()).first()
    if hours is None:
        # Sensible fallback only if admin has deleted all rows
        if target_date.weekday() == 6:
            return None
        return datetime.time(10, 0), datetime.time(19, 0)
    if hours.is_closed or not hours.open_time or not hours.close_time:
        return None
    return hours.open_time, hours.close_time


def _staff_window_for_date(staff: StaffProfile, target_date: datetime.date, studio_window):
    avail = StaffAvailability.objects.filter(staff=staff, day_of_week=target_date.weekday()).first()
    if avail is None:
        # If no custom schedule is defined for this staff member, follow studio hours.
        return studio_window
    if not avail.is_available:
        return None
    start = max(avail.start_time, studio_window[0])
    end = min(avail.end_time, studio_window[1])
    if end <= start:
        return None
    return (start, end)


def _has_overlap(
    target_date: datetime.date,
    start_time: datetime.time,
    end_time: datetime.time,
    staff: StaffProfile | None = None,
    exclude_booking_id: int | None = None,
) -> bool:
    qs = Booking.objects.filter(
        appointment_date=target_date,
        status__in=Booking.ACTIVE_STATUSES,
        start_time__lt=end_time,
        end_time__gt=start_time,
    )
    if staff is not None:
        qs = qs.filter(assigned_staff=staff)
    else:
        qs = qs.filter(assigned_staff__isnull=True)
    if exclude_booking_id:
        qs = qs.exclude(pk=exclude_booking_id)
    return qs.exists()


def _candidate_start_times(target_date: datetime.date, open_time: datetime.time, close_time: datetime.time, duration_minutes: int) -> list[datetime.time]:
    """Generate candidate start times from active TimeSlots or configured interval."""
    custom_slots = list(TimeSlot.objects.filter(is_active=True).order_by('start_time'))
    start_dt = datetime.datetime.combine(target_date, open_time)
    close_dt = datetime.datetime.combine(target_date, close_time)
    candidates: list[datetime.time] = []

    if custom_slots:
        for slot in custom_slots:
            cand_start = datetime.datetime.combine(target_date, slot.start_time)
            cand_end = cand_start + datetime.timedelta(minutes=duration_minutes)
            if cand_start >= start_dt and cand_end <= close_dt:
                candidates.append(slot.start_time)
        return candidates

    settings_obj = BusinessSettings.get_solo()
    step = max(15, settings_obj.slot_interval_minutes or 30)
    cursor = start_dt
    while cursor + datetime.timedelta(minutes=duration_minutes) <= close_dt:
        candidates.append(cursor.time())
        cursor += datetime.timedelta(minutes=step)
    return candidates


def get_available_slots(
    service: Service,
    target_date: datetime.date,
    staff: StaffProfile | None = None,
) -> dict:
    """
    Calculate real-time slot availability with zero customer PII.
    Returns dict with keys: available, closed_reason, slots (list of dicts).
    """
    today = timezone.localdate()
    now_time = timezone.localtime().time()
    settings_obj = BusinessSettings.get_solo()

    if target_date < today:
        return {'available': False, 'closed_reason': 'Cannot book appointments in the past.', 'slots': []}

    max_date = today + datetime.timedelta(days=settings_obj.max_advance_booking_days)
    if target_date > max_date:
        return {
            'available': False,
            'closed_reason': f'Appointments may only be booked up to {settings_obj.max_advance_booking_days} days in advance.',
            'slots': [],
        }

    holiday = is_holiday(target_date)
    if holiday:
        return {'available': False, 'closed_reason': f'Studio closed: {holiday.reason}.', 'slots': []}

    studio_window = get_operating_window(target_date)
    if studio_window is None:
        return {'available': False, 'closed_reason': 'The studio is closed on this day.', 'slots': []}

    duration = service.duration_minutes or settings_obj.default_service_duration_minutes or 60
    active_staff = (
        [staff]
        if staff is not None
        else list(StaffProfile.objects.filter(is_active=True, is_accepting_bookings=True))
    )

    if staff is not None and not staff.is_active:
        return {'available': False, 'closed_reason': 'Selected artist is currently unavailable.', 'slots': []}

    candidates = _candidate_start_times(target_date, studio_window[0], studio_window[1], duration)
    slots_output = []

    for start_t in candidates:
        end_dt = datetime.datetime.combine(target_date, start_t) + datetime.timedelta(minutes=duration)
        end_t = end_dt.time()
        is_past_today = target_date == today and start_t <= now_time

        slot_free = False
        if not is_past_today:
            if active_staff:
                for member in active_staff:
                    member_window = _staff_window_for_date(member, target_date, studio_window)
                    if member_window and start_t >= member_window[0] and end_t <= member_window[1]:
                        if not _has_overlap(target_date, start_t, end_t, staff=member):
                            slot_free = True
                            break
            else:
                # Single-studio fallback when no StaffProfile records exist yet
                slot_free = not _has_overlap(target_date, start_t, end_t, staff=None)

        slots_output.append({
            'start_time': start_t.strftime('%H:%M'),
            'end_time': end_t.strftime('%H:%M'),
            'label': f"{start_t.strftime('%I:%M %p').lstrip('0')} - {end_t.strftime('%I:%M %p').lstrip('0')}",
            'available': slot_free,
        })

    return {
        'available': any(s['available'] for s in slots_output),
        'closed_reason': '' if any(s['available'] for s in slots_output) else 'No available slots remain for this date.',
        'slots': slots_output,
    }


def _validate_booking_window(service: Service, target_date: datetime.date, start_time: datetime.time) -> datetime.time:
    today = timezone.localdate()
    now_time = timezone.localtime().time()
    settings_obj = BusinessSettings.get_solo()

    if target_date < today:
        raise ValidationError('Cannot book an appointment in the past.')

    max_date = today + datetime.timedelta(days=settings_obj.max_advance_booking_days)
    if target_date > max_date:
        raise ValidationError(
            f'Appointments may only be booked up to {settings_obj.max_advance_booking_days} days in advance.'
        )

    if target_date == today and start_time <= now_time:
        raise ValidationError('Please select a future time slot.')

    holiday = is_holiday(target_date)
    if holiday:
        raise ValidationError(f'Studio is closed on {target_date} ({holiday.reason}).')

    studio_window = get_operating_window(target_date)
    if studio_window is None:
        raise ValidationError('The studio is closed on the selected day.')

    duration = service.duration_minutes or settings_obj.default_service_duration_minutes or 60
    end_dt = datetime.datetime.combine(target_date, start_time) + datetime.timedelta(minutes=duration)
    if end_dt.date() > target_date:
        raise ValidationError('Selected slot extends past studio closing time.')
    end_time = end_dt.time()

    if start_time < studio_window[0] or end_time > studio_window[1]:
        raise ValidationError(
            f'Appointment must fall within studio hours ({studio_window[0]:%H:%M} - {studio_window[1]:%H:%M}).'
        )
    return end_time


def _choose_available_staff(
    target_date: datetime.date,
    start_time: datetime.time,
    end_time: datetime.time,
    studio_window,
    requested_staff: StaffProfile | None = None,
    lock_rows: bool = False,
) -> StaffProfile | None:
    if requested_staff is not None:
        qs = StaffProfile.objects.filter(pk=requested_staff.pk, is_active=True, is_accepting_bookings=True)
        if lock_rows and connection.features.has_select_for_update:
            qs = qs.select_for_update()
        staff = qs.first()
        if staff is None:
            raise ValidationError('The selected artist is not available for bookings.')
        window = _staff_window_for_date(staff, target_date, studio_window)
        if not window or start_time < window[0] or end_time > window[1]:
            raise ValidationError(f'{staff.display_name} is not scheduled during this time slot.')
        if _has_overlap(target_date, start_time, end_time, staff=staff):
            raise ValidationError(
                'The selected time slot is no longer available for this artist. Please choose another time.'
            )
        return staff

    # Auto-assign first available artist
    staff_qs = StaffProfile.objects.filter(is_active=True, is_accepting_bookings=True).order_by('id')
    if lock_rows and connection.features.has_select_for_update:
        staff_qs = staff_qs.select_for_update()
    staff_list = list(staff_qs)
    if not staff_list:
        # Single-studio fallback with no staff records
        if _has_overlap(target_date, start_time, end_time, staff=None):
            raise ValidationError('This time slot is already booked. Please choose another time.')
        return None

    for member in staff_list:
        window = _staff_window_for_date(member, target_date, studio_window)
        if window and start_time >= window[0] and end_time <= window[1]:
            if not _has_overlap(target_date, start_time, end_time, staff=member):
                return member

    raise ValidationError('No artists are available for the selected time slot. Please choose another time.')


def create_booking_atomic(
    *,
    service: Service,
    appointment_date: datetime.date,
    start_time: datetime.time,
    customer_name: str,
    customer_email: str,
    customer_phone: str,
    customer_message: str = '',
    customer_user=None,
    assigned_staff: StaffProfile | None = None,
    status: str = Booking.Status.PENDING,
    send_notifications: bool = True,
) -> Booking:
    """
    Create a booking safely preventing overlapping/double bookings under concurrency.
    Uses SELECT ... FOR UPDATE on PostgreSQL and per-date threading lock on SQLite.
    """
    end_time = _validate_booking_window(service, appointment_date, start_time)
    studio_window = get_operating_window(appointment_date)

    lock_key = f'{appointment_date.isoformat()}:{assigned_staff.pk if assigned_staff else "any"}'
    is_sqlite = connection.vendor == 'sqlite'
    lock = _get_booking_lock(lock_key)

    with lock:
        try:
            with transaction.atomic():
                chosen_staff = _choose_available_staff(
                    target_date=appointment_date,
                    start_time=start_time,
                    end_time=end_time,
                    studio_window=studio_window,
                    requested_staff=assigned_staff,
                    lock_rows=not is_sqlite,
                )
                booking = Booking(
                    customer=customer_user,
                    service=service,
                    assigned_staff=chosen_staff,
                    customer_name=customer_name.strip(),
                    customer_email=customer_email.strip().lower(),
                    customer_phone=customer_phone.strip(),
                    appointment_date=appointment_date,
                    start_time=start_time,
                    end_time=end_time,
                    status=status,
                    customer_message=customer_message.strip(),
                )
                booking.full_clean()
                booking.save()
        except OperationalError as exc:
            logger.warning('Database lock contention while creating booking: %s', exc)
            raise ValidationError('This slot is being booked by another client right now. Please try again.') from exc

    if send_notifications:
        _dispatch_new_booking_notifications(booking)
    return booking


def _dispatch_new_booking_notifications(booking: Booking) -> None:
    business = BusinessSettings.get_solo()
    artist_line = f'Artist: {booking.assigned_staff.display_name}\n' if booking.assigned_staff else ''

    # Customer confirmation email (graceful failure)
    send_safe_email(
        subject=f'Booking Request Received ({booking.booking_reference}) — {business.business_name}',
        body=(
            f'Dear {booking.customer_name},\n\n'
            f'Thank you for requesting an appointment with {business.business_name}.\n'
            f'Reference: {booking.booking_reference}\n'
            f'Service: {booking.service.title}\n'
            f'{artist_line}'
            f'Date: {booking.appointment_date}\n'
            f'Time: {booking.start_time:%H:%M} - {booking.end_time:%H:%M}\n'
            f'Status: {booking.status}\n\n'
            'We will notify you as soon as your appointment is confirmed.\n'
        ),
        recipient_list=[booking.customer_email],
    )

    # Admin email alert
    send_safe_email(
        subject=f'New Booking: {booking.booking_reference} ({booking.service.title})',
        body=(
            f'New booking received:\n\n'
            f'Reference: {booking.booking_reference}\n'
            f'Client: {booking.customer_name} ({booking.customer_email}, {booking.customer_phone})\n'
            f'Service: {booking.service.title}\n'
            f'{artist_line}'
            f'Date: {booking.appointment_date}\n'
            f'Time: {booking.start_time:%H:%M} - {booking.end_time:%H:%M}\n'
            f'Message: {booking.customer_message or "None"}\n'
        ),
        recipient_list=get_admin_notification_emails(),
    )

    # In-app notifications
    if booking.customer:
        create_notification(
            recipient=booking.customer,
            title=f'Booking Request {booking.booking_reference}',
            message=f'{booking.service.title} on {booking.appointment_date} at {booking.start_time:%H:%M} is {booking.status}.',
            notification_type=Notification.NotificationType.BOOKING,
            link_url=f'/dashboard/customer/bookings/{booking.pk}/',
        )
    if booking.assigned_staff:
        create_notification(
            recipient=booking.assigned_staff.user,
            title=f'New Assigned Appointment ({booking.booking_reference})',
            message=f'{booking.service.title} on {booking.appointment_date} at {booking.start_time:%H:%M}.',
            notification_type=Notification.NotificationType.BOOKING,
            link_url=f'/dashboard/staff/appointments/{booking.pk}/',
        )
    notify_admins(
        title=f'New Booking {booking.booking_reference}',
        message=f'{booking.customer_name} booked {booking.service.title} on {booking.appointment_date}.',
        notification_type=Notification.NotificationType.BOOKING,
        link_url='/dashboard/admin/bookings/',
    )


def claim_guest_bookings(user) -> int:
    """
    Link unauthenticated guest bookings matching user.email to this account.
    Only touches rows where customer is NULL so existing owners are never overwritten.
    Note: In high-security production deployments, enable email verification before
    auto-claiming guest bookings.
    """
    if not user or not user.is_authenticated:
        return 0
    email = (user.email or '').strip()
    if not email and '@' in (user.username or ''):
        email = user.username.strip()
    if not email:
        return 0
    return Booking.objects.filter(
        customer__isnull=True,
        customer_email__iexact=email,
    ).update(customer=user)


def can_cancel_booking(booking: Booking, actor, is_admin: bool = False) -> tuple[bool, str]:
    """Check whether actor is allowed to cancel booking under studio rules."""
    if booking.status not in Booking.ACTIVE_STATUSES:
        return False, f'Bookings with status "{booking.status}" cannot be cancelled.'
    if is_admin:
        return True, ''
    if booking.customer_id != getattr(actor, 'pk', None):
        return False, 'You may only cancel your own appointments.'

    settings_obj = BusinessSettings.get_solo()
    appt_dt = timezone.make_aware(
        datetime.datetime.combine(booking.appointment_date, booking.start_time),
        timezone.get_current_timezone(),
    )
    hours_left = (appt_dt - timezone.now()).total_seconds() / 3600
    if hours_left < settings_obj.min_cancellation_hours:
        return False, (
            f'Online cancellation requires at least {settings_obj.min_cancellation_hours} hours notice. '
            'Please contact the studio directly.'
        )
    return True, ''


def cancel_booking(booking: Booking, actor, reason: str = '', is_admin: bool = False) -> Booking:
    allowed, msg = can_cancel_booking(booking, actor, is_admin=is_admin)
    if not allowed:
        raise ValidationError(msg)

    booking.status = Booking.Status.CANCELLED
    booking.cancellation_reason = reason.strip()
    booking.save(update_fields=['status', 'cancellation_reason', 'updated_at'])

    send_safe_email(
        subject=f'Booking Cancelled ({booking.booking_reference})',
        body=(
            f'Dear {booking.customer_name},\n\n'
            f'Your appointment {booking.booking_reference} for {booking.service.title} '
            f'on {booking.appointment_date} at {booking.start_time:%H:%M} has been cancelled.\n'
            + (f'Reason: {booking.cancellation_reason}\n' if booking.cancellation_reason else '')
        ),
        recipient_list=[booking.customer_email],
    )
    notify_admins(
        title=f'Booking Cancelled ({booking.booking_reference})',
        message=f'{booking.customer_name} cancelled {booking.service.title} on {booking.appointment_date}.',
        notification_type=Notification.NotificationType.STATUS,
        link_url='/dashboard/admin/bookings/',
    )
    if booking.assigned_staff:
        create_notification(
            recipient=booking.assigned_staff.user,
            title=f'Appointment Cancelled ({booking.booking_reference})',
            message=f'{booking.service.title} on {booking.appointment_date} at {booking.start_time:%H:%M} was cancelled.',
            notification_type=Notification.NotificationType.STATUS,
            link_url=f'/dashboard/staff/appointments/{booking.pk}/',
        )
    return booking


STAFF_ALLOWED_TRANSITIONS = {
    Booking.Status.PENDING: {Booking.Status.CONFIRMED},
    Booking.Status.CONFIRMED: {Booking.Status.COMPLETED},
}


def update_booking_status(booking: Booking, new_status: str, actor, is_admin: bool = False, note: str = '') -> Booking:
    """Update booking status enforcing role permissions and valid transitions."""
    valid_statuses = {choice[0] for choice in Booking.Status.choices}
    if new_status not in valid_statuses:
        raise ValidationError(f'Invalid status "{new_status}".')

    if not is_admin:
        staff_profile = getattr(actor, 'staff_profile', None)
        if not staff_profile or booking.assigned_staff_id != staff_profile.pk:
            raise PermissionDenied('You can only update appointments assigned to you.')
        allowed = STAFF_ALLOWED_TRANSITIONS.get(booking.status, set())
        if new_status not in allowed:
            raise ValidationError(f'Staff cannot transition booking from {booking.status} to {new_status}.')

    old_status = booking.status
    booking.status = new_status
    if note:
        prefix = f'[{timezone.localdate()}] '
        booking.internal_notes = f'{booking.internal_notes}\n{prefix}{note}'.strip()
    booking.save(update_fields=['status', 'internal_notes', 'updated_at'])

    if old_status != new_status:
        send_safe_email(
            subject=f'Booking Update: {booking.booking_reference} is now {new_status}',
            body=(
                f'Dear {booking.customer_name},\n\n'
                f'Your appointment {booking.booking_reference} ({booking.service.title}) '
                f'on {booking.appointment_date} at {booking.start_time:%H:%M} '
                f'has been updated to: {new_status}.\n'
            ),
            recipient_list=[booking.customer_email],
        )
        if booking.customer:
            create_notification(
                recipient=booking.customer,
                title=f'Booking {booking.booking_reference} — {new_status}',
                message=f'Your {booking.service.title} appointment on {booking.appointment_date} is now {new_status}.',
                notification_type=Notification.NotificationType.STATUS,
                link_url=f'/dashboard/customer/bookings/{booking.pk}/',
            )
    return booking
