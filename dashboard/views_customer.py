from django.contrib import messages
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST
from accounts.permissions import customer_required
from bookings.forms import BookingCancelForm
from bookings.models import Booking
from bookings.services import can_cancel_booking, cancel_booking
from core.models import Notification
from customers.models import CustomerProfile
from .forms import CustomerProfileForm


@customer_required
def customer_overview(request):
    bookings_qs = Booking.objects.filter(customer=request.user).select_related('service', 'assigned_staff')
    upcoming = bookings_qs.filter(status__in=Booking.ACTIVE_STATUSES).order_by('appointment_date', 'start_time')[:5]
    recent_notifications = Notification.objects.filter(recipient=request.user)[:5]
    stats = {
        'total': bookings_qs.count(),
        'pending': bookings_qs.filter(status=Booking.Status.PENDING).count(),
        'confirmed': bookings_qs.filter(status=Booking.Status.CONFIRMED).count(),
        'completed': bookings_qs.filter(status=Booking.Status.COMPLETED).count(),
    }
    return render(
        request,
        'dashboard/customer/overview.html',
        {
            'stats': stats,
            'upcoming_bookings': upcoming,
            'recent_notifications': recent_notifications,
        },
    )


@customer_required
def customer_bookings(request):
    status_filter = request.GET.get('status', '').strip()
    qs = Booking.objects.filter(customer=request.user).select_related('service', 'assigned_staff')
    if status_filter:
        qs = qs.filter(status=status_filter)
    page_obj = Paginator(qs, 10).get_page(request.GET.get('page'))
    return render(
        request,
        'dashboard/customer/bookings.html',
        {
            'page_obj': page_obj,
            'bookings': page_obj.object_list,
            'status_filter': status_filter,
            'status_choices': Booking.Status.choices,
            'query_string': f'status={status_filter}' if status_filter else '',
        },
    )


@customer_required
def customer_booking_detail(request, pk):
    booking = get_object_or_404(
        Booking.objects.select_related('service', 'assigned_staff'),
        pk=pk,
        customer=request.user,
    )
    allowed, cancel_reason_hint = can_cancel_booking(booking, request.user)
    cancel_form = BookingCancelForm()
    return render(
        request,
        'dashboard/customer/booking_detail.html',
        {
            'booking': booking,
            'can_cancel': allowed,
            'cancel_hint': cancel_reason_hint,
            'cancel_form': cancel_form,
        },
    )


@customer_required
@require_POST
def customer_booking_cancel(request, pk):
    booking = get_object_or_404(Booking, pk=pk, customer=request.user)
    form = BookingCancelForm(request.POST)
    reason = form.cleaned_data.get('reason', '') if form.is_valid() else ''
    try:
        cancel_booking(booking, request.user, reason=reason, is_admin=False)
        messages.success(request, f'Booking {booking.booking_reference} has been cancelled.')
    except ValidationError as exc:
        messages.error(request, ' '.join(exc.messages))
    return redirect('dashboard:customer_booking_detail', pk=booking.pk)


@customer_required
def customer_profile(request):
    profile, _ = CustomerProfile.objects.get_or_create(user=request.user)
    if request.method == 'POST':
        form = CustomerProfileForm(request.POST, instance=profile, user=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, 'Your profile has been updated.')
            return redirect('dashboard:customer_profile')
    else:
        form = CustomerProfileForm(instance=profile, user=request.user)
    return render(request, 'dashboard/customer/profile.html', {'form': form})


@customer_required
def customer_notifications(request):
    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'mark_all':
            Notification.objects.filter(recipient=request.user, is_read=False).update(is_read=True)
            messages.success(request, 'All notifications marked as read.')
        elif action == 'mark_one':
            nid = request.POST.get('notification_id')
            Notification.objects.filter(pk=nid, recipient=request.user).update(is_read=True)
        return redirect('dashboard:customer_notifications')

    notifications = Notification.objects.filter(recipient=request.user)
    page_obj = Paginator(notifications, 15).get_page(request.GET.get('page'))
    return render(
        request,
        'dashboard/customer/notifications.html',
        {'page_obj': page_obj, 'notifications': page_obj.object_list},
    )
