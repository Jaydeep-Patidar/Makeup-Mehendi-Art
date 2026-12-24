import datetime
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from services.models import Service
from staff.models import StaffProfile
from .forms import BookingCreateForm
from .models import Booking
from .services import create_booking_atomic, get_available_slots


def booking_create_view(request):
    """Public/authenticated appointment booking page with live slot availability."""
    initial = {}
    service_param = request.GET.get('service')
    if service_param and service_param.isdigit():
        initial['service'] = int(service_param)
    if request.user.is_authenticated:
        initial['customer_name'] = request.user.get_full_name() or request.user.username
        initial['customer_email'] = request.user.email
        profile = getattr(request.user, 'customer_profile', None)
        if profile and profile.phone:
            initial['customer_phone'] = profile.phone

    if request.method == 'POST':
        form = BookingCreateForm(request.POST)
        if form.is_valid():
            cd = form.cleaned_data
            try:
                booking = create_booking_atomic(
                    service=cd['service'],
                    appointment_date=cd['appointment_date'],
                    start_time=cd['start_time'],
                    customer_name=cd['customer_name'],
                    customer_email=cd['customer_email'],
                    customer_phone=cd['customer_phone'],
                    customer_message=cd.get('customer_message', ''),
                    customer_user=request.user if request.user.is_authenticated else None,
                    assigned_staff=cd.get('assigned_staff'),
                )
            except ValidationError as exc:
                for err in exc.messages:
                    form.add_error(None, err)
            else:
                request.session['last_booking_ref'] = booking.booking_reference
                messages.success(
                    request,
                    f'Booking request submitted! Reference: {booking.booking_reference}',
                )
                return redirect('booking:confirmation', reference=booking.booking_reference)
    else:
        form = BookingCreateForm(initial=initial)

    return render(
        request,
        'bookings/create.html',
        {'form': form, 'today_iso': datetime.date.today().isoformat()},
    )


def booking_confirmation_view(request, reference):
    """Show booking confirmation only to the owner, session creator, staff, or admin."""
    booking = get_object_or_404(
        Booking.objects.select_related('service', 'assigned_staff'),
        booking_reference=reference,
    )
    session_match = request.session.get('last_booking_ref') == booking.booking_reference
    is_owner = request.user.is_authenticated and booking.customer_id == request.user.pk
    is_privileged = request.user.is_authenticated and (
        request.user.is_superuser
        or request.user.groups.filter(name__in=['Admin', 'Staff']).exists()
    )
    if not (session_match or is_owner or is_privileged):
        messages.error(request, 'Please sign in to view this booking confirmation.')
        return redirect('login')
    return render(request, 'bookings/confirmation.html', {'booking': booking})


def public_availability_api(request):
    """
    Public anonymized availability endpoint.
    NEVER exposes customer names, emails, phone numbers, or booking IDs.
    """
    service_id = request.GET.get('service')
    date_str = request.GET.get('date')
    staff_id = request.GET.get('staff')

    if not service_id or not date_str:
        return JsonResponse({'error': 'Both service and date parameters are required.'}, status=400)

    try:
        service = Service.objects.get(pk=int(service_id), is_active=True)
    except (ValueError, Service.DoesNotExist):
        return JsonResponse({'error': 'Selected service not found.'}, status=404)

    try:
        target_date = datetime.date.fromisoformat(date_str)
    except ValueError:
        return JsonResponse({'error': 'Invalid date format. Use YYYY-MM-DD.'}, status=400)

    staff = None
    if staff_id:
        try:
            staff = StaffProfile.objects.get(pk=int(staff_id), is_active=True)
        except (ValueError, StaffProfile.DoesNotExist):
            return JsonResponse({'error': 'Selected artist not found.'}, status=404)

    result = get_available_slots(service=service, target_date=target_date, staff=staff)
    return JsonResponse({
        'date': target_date.isoformat(),
        'service_duration_minutes': service.duration_minutes,
        'available': result['available'],
        'closed_reason': result['closed_reason'],
        'slots': result['slots'],
    })
