from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST
from accounts.permissions import is_admin_user, staff_required
from bookings.models import Booking
from bookings.services import STAFF_ALLOWED_TRANSITIONS, update_booking_status
from staff.models import StaffAvailability, StaffProfile
from .forms import StaffAvailabilityForm


def _get_staff_profile_or_403(user) -> StaffProfile | None:
    profile = getattr(user, 'staff_profile', None)
    if profile is None and not is_admin_user(user):
        raise PermissionDenied('No staff profile is linked to this account.')
    return profile


@staff_required
def staff_overview(request):
    staff_profile = _get_staff_profile_or_403(request.user)
    if staff_profile:
        qs = Booking.objects.filter(assigned_staff=staff_profile)
    else:
        qs = Booking.objects.all()
    today = timezone.localdate()
    upcoming = qs.filter(
        appointment_date__gte=today,
        status__in=Booking.ACTIVE_STATUSES,
    ).select_related('service').order_by('appointment_date', 'start_time')[:8]
    stats = {
        'today': qs.filter(appointment_date=today).count(),
        'pending': qs.filter(status=Booking.Status.PENDING).count(),
        'confirmed': qs.filter(status=Booking.Status.CONFIRMED).count(),
        'completed': qs.filter(status=Booking.Status.COMPLETED).count(),
    }
    return render(
        request,
        'dashboard/staff/overview.html',
        {'staff_profile': staff_profile, 'stats': stats, 'upcoming': upcoming},
    )


@staff_required
def staff_appointments(request):
    staff_profile = _get_staff_profile_or_403(request.user)
    qs = Booking.objects.select_related('service', 'assigned_staff')
    if staff_profile:
        qs = qs.filter(assigned_staff=staff_profile)
    elif not is_admin_user(request.user):
        raise PermissionDenied

    status_filter = request.GET.get('status', '').strip()
    if status_filter:
        qs = qs.filter(status=status_filter)
    page_obj = Paginator(qs.order_by('-appointment_date', '-start_time'), 12).get_page(request.GET.get('page'))
    return render(
        request,
        'dashboard/staff/appointments.html',
        {
            'page_obj': page_obj,
            'appointments': page_obj.object_list,
            'status_filter': status_filter,
            'status_choices': Booking.Status.choices,
            'query_string': f'status={status_filter}' if status_filter else '',
        },
    )


@staff_required
def staff_appointment_detail(request, pk):
    staff_profile = _get_staff_profile_or_403(request.user)
    booking = get_object_or_404(Booking.objects.select_related('service', 'assigned_staff'), pk=pk)
    if not is_admin_user(request.user):
        if not staff_profile or booking.assigned_staff_id != staff_profile.pk:
            raise PermissionDenied('You may only view appointments assigned to you.')

    allowed_next = sorted(STAFF_ALLOWED_TRANSITIONS.get(booking.status, set()))
    return render(
        request,
        'dashboard/staff/appointment_detail.html',
        {'booking': booking, 'allowed_next': allowed_next},
    )


@staff_required
@require_POST
def staff_appointment_status(request, pk):
    booking = get_object_or_404(Booking, pk=pk)
    new_status = request.POST.get('status', '').strip()
    note = request.POST.get('note', '').strip()
    try:
        update_booking_status(
            booking=booking,
            new_status=new_status,
            actor=request.user,
            is_admin=is_admin_user(request.user),
            note=note,
        )
        messages.success(request, f'Booking {booking.booking_reference} updated to {new_status}.')
    except ValidationError as exc:
        messages.error(request, ' '.join(exc.messages))
    return redirect('dashboard:staff_appointment_detail', pk=booking.pk)


@staff_required
def staff_schedule(request):
    staff_profile = _get_staff_profile_or_403(request.user)
    if not staff_profile:
        messages.info(request, 'Create or assign a staff profile to manage personal schedules.')
        return redirect('dashboard:admin_staff')

    if request.method == 'POST':
        action = request.POST.get('action', 'save')
        if action == 'delete':
            avail_id = request.POST.get('availability_id')
            StaffAvailability.objects.filter(pk=avail_id, staff=staff_profile).delete()
            messages.success(request, 'Schedule entry removed.')
            return redirect('dashboard:staff_schedule')

        day = request.POST.get('day_of_week')
        instance = StaffAvailability.objects.filter(staff=staff_profile, day_of_week=day).first() if day else None
        form = StaffAvailabilityForm(request.POST, instance=instance)
        if form.is_valid():
            avail = form.save(commit=False)
            avail.staff = staff_profile
            avail.save()
            messages.success(request, 'Schedule updated.')
            return redirect('dashboard:staff_schedule')
    else:
        form = StaffAvailabilityForm()

    availabilities = StaffAvailability.objects.filter(staff=staff_profile).order_by('day_of_week')
    return render(
        request,
        'dashboard/staff/schedule.html',
        {'staff_profile': staff_profile, 'availabilities': availabilities, 'form': form},
    )
