import csv
import datetime
from django.contrib import messages
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db.models import Count, Sum
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST
from accounts.permissions import admin_required
from bookings.models import Booking
from bookings.services import cancel_booking, update_booking_status
from contact.models import ContactSubmission
from core.models import BusinessHoliday, BusinessHours, BusinessSettings, TimeSlot
from portfolio.models import PortfolioItem
from services.models import Service
from staff.models import StaffProfile
from testimonials.models import Testimonial
from .forms import (
    AdminBookingUpdateForm,
    BusinessHolidayForm,
    BusinessHoursForm,
    BusinessSettingsForm,
    EnquiryUpdateForm,
    PortfolioItemForm,
    ServiceForm,
    ServiceImageForm,
    StaffCreateForm,
    StaffProfileForm,
    TestimonialForm,
    TimeSlotForm,
)


@admin_required
def admin_overview(request):
    today = timezone.localdate()
    bookings = Booking.objects.all()
    revenue = (
        bookings.filter(status__in=[Booking.Status.CONFIRMED, Booking.Status.COMPLETED])
        .aggregate(total=Sum('service__price'))['total']
        or 0
    )
    stats = {
        'total_bookings': bookings.count(),
        'pending': bookings.filter(status=Booking.Status.PENDING).count(),
        'confirmed': bookings.filter(status=Booking.Status.CONFIRMED).count(),
        'completed': bookings.filter(status=Booking.Status.COMPLETED).count(),
        'customers': User.objects.filter(is_superuser=False, is_staff=False, staff_profile__isnull=True).count(),
        'staff': StaffProfile.objects.filter(is_active=True).count(),
        'new_enquiries': ContactSubmission.objects.filter(status=ContactSubmission.Status.NEW).count(),
        'revenue': revenue,
    }
    recent_bookings = bookings.select_related('service', 'assigned_staff')[:8]
    today_bookings = bookings.filter(appointment_date=today).select_related('service', 'assigned_staff')
    return render(
        request,
        'dashboard/admin/overview.html',
        {'stats': stats, 'recent_bookings': recent_bookings, 'today_bookings': today_bookings},
    )


# --- Bookings & Calendar ---

@admin_required
def admin_bookings(request):
    status_filter = request.GET.get('status', '').strip()
    search = request.GET.get('q', '').strip()
    qs = Booking.objects.select_related('service', 'assigned_staff', 'customer')
    if status_filter:
        qs = qs.filter(status=status_filter)
    if search:
        qs = qs.filter(customer_name__icontains=search) | qs.filter(booking_reference__icontains=search) | qs.filter(customer_email__icontains=search)
    page_obj = Paginator(qs.order_by('-appointment_date', '-start_time'), 15).get_page(request.GET.get('page'))
    params = []
    if status_filter:
        params.append(f'status={status_filter}')
    if search:
        params.append(f'q={search}')
    return render(
        request,
        'dashboard/admin/bookings.html',
        {
            'page_obj': page_obj,
            'bookings': page_obj.object_list,
            'status_filter': status_filter,
            'search': search,
            'status_choices': Booking.Status.choices,
            'query_string': '&'.join(params),
        },
    )


@admin_required
def admin_booking_detail(request, pk):
    booking = get_object_or_404(Booking.objects.select_related('service', 'assigned_staff', 'customer'), pk=pk)
    old_status = booking.status
    if request.method == 'POST':
        action = request.POST.get('quick_action')
        if action in (Booking.Status.CONFIRMED, Booking.Status.REJECTED, Booking.Status.COMPLETED):
            try:
                update_booking_status(booking, action, request.user, is_admin=True)
                messages.success(request, f'Booking marked as {action}.')
            except ValidationError as exc:
                messages.error(request, ' '.join(exc.messages))
            return redirect('dashboard:admin_booking_detail', pk=booking.pk)
        if action == 'cancel':
            try:
                cancel_booking(booking, request.user, reason=request.POST.get('reason', ''), is_admin=True)
                messages.success(request, 'Booking cancelled.')
            except ValidationError as exc:
                messages.error(request, ' '.join(exc.messages))
            return redirect('dashboard:admin_booking_detail', pk=booking.pk)

        form = AdminBookingUpdateForm(request.POST, instance=booking)
        if form.is_valid():
            updated = form.save(commit=False)
            updated.end_time = updated.compute_end_time()
            try:
                updated.full_clean()
                updated.save()
                if old_status != updated.status:
                    update_booking_status(updated, updated.status, request.user, is_admin=True)
                messages.success(request, 'Booking updated successfully.')
                return redirect('dashboard:admin_booking_detail', pk=booking.pk)
            except ValidationError as exc:
                for msg in exc.messages:
                    form.add_error(None, msg)
    else:
        form = AdminBookingUpdateForm(instance=booking)

    return render(request, 'dashboard/admin/booking_detail.html', {'booking': booking, 'form': form})


@admin_required
def admin_calendar(request):
    return render(request, 'dashboard/admin/calendar.html')


@admin_required
def admin_calendar_feed(request):
    """Private admin-only calendar JSON feed (never accessible publicly)."""
    bookings = Booking.objects.select_related('service', 'assigned_staff').exclude(
        status__in=[Booking.Status.CANCELLED, Booking.Status.REJECTED]
    )
    events = [
        {
            'id': b.pk,
            'title': f'{b.booking_reference}: {b.service.title} — {b.customer_name}',
            'date': b.appointment_date.isoformat(),
            'start_time': b.start_time.strftime('%H:%M'),
            'end_time': b.end_time.strftime('%H:%M'),
            'staff': b.assigned_staff.display_name if b.assigned_staff else 'Unassigned',
            'status': b.status,
            'url': f'/dashboard/admin/bookings/{b.pk}/',
        }
        for b in bookings
    ]
    return JsonResponse({'events': events})


# --- Customers ---

@admin_required
def admin_customers(request):
    search = request.GET.get('q', '').strip()
    qs = User.objects.filter(
        is_superuser=False, is_staff=False, staff_profile__isnull=True
    ).annotate(booking_count=Count('bookings')).select_related('customer_profile').order_by('-date_joined')
    if search:
        qs = qs.filter(email__icontains=search) | qs.filter(first_name__icontains=search) | qs.filter(username__icontains=search)
    page_obj = Paginator(qs, 20).get_page(request.GET.get('page'))
    return render(
        request,
        'dashboard/admin/customers.html',
        {'page_obj': page_obj, 'customers': page_obj.object_list, 'search': search, 'query_string': f'q={search}' if search else ''},
    )


# --- Staff ---

@admin_required
def admin_staff(request):
    if request.method == 'POST':
        form = StaffCreateForm(request.POST)
        if form.is_valid():
            profile = form.save()
            messages.success(request, f'Staff member "{profile.display_name}" created.')
            return redirect('dashboard:admin_staff')
    else:
        form = StaffCreateForm()

    staff_list = StaffProfile.objects.select_related('user').annotate(assigned_count=Count('assigned_bookings'))
    return render(request, 'dashboard/admin/staff.html', {'staff_list': staff_list, 'form': form})


@admin_required
def admin_staff_edit(request, pk):
    profile = get_object_or_404(StaffProfile, pk=pk)
    if request.method == 'POST':
        form = StaffProfileForm(request.POST, request.FILES, instance=profile)
        if form.is_valid():
            form.save()
            messages.success(request, f'Updated {profile.display_name}.')
            return redirect('dashboard:admin_staff')
    else:
        form = StaffProfileForm(instance=profile)
    return render(request, 'dashboard/admin/staff_edit.html', {'profile': profile, 'form': form})


# --- Services ---

@admin_required
def admin_services(request):
    if request.method == 'POST':
        form = ServiceForm(request.POST, request.FILES)
        if form.is_valid():
            form.save()
            messages.success(request, 'Service created.')
            return redirect('dashboard:admin_services')
    else:
        form = ServiceForm()
    services = Service.objects.all()
    return render(request, 'dashboard/admin/services.html', {'services': services, 'form': form})


@admin_required
def admin_service_edit(request, pk):
    service = get_object_or_404(Service, pk=pk)
    img_form = ServiceImageForm()
    if request.method == 'POST':
        if request.POST.get('action') == 'add_image':
            img_form = ServiceImageForm(request.POST, request.FILES)
            if img_form.is_valid():
                img = img_form.save(commit=False)
                img.service = service
                img.save()
                messages.success(request, 'Gallery image added.')
                return redirect('dashboard:admin_service_edit', pk=service.pk)
        elif request.POST.get('action') == 'delete_image':
            service.images.filter(pk=request.POST.get('image_id')).delete()
            messages.success(request, 'Gallery image removed.')
            return redirect('dashboard:admin_service_edit', pk=service.pk)
        else:
            form = ServiceForm(request.POST, request.FILES, instance=service)
            if form.is_valid():
                form.save()
                messages.success(request, 'Service updated.')
                return redirect('dashboard:admin_services')
    else:
        form = ServiceForm(instance=service)
    return render(
        request,
        'dashboard/admin/service_edit.html',
        {'service': service, 'form': form, 'img_form': img_form},
    )


# --- Portfolio ---

@admin_required
def admin_portfolio(request):
    if request.method == 'POST':
        form = PortfolioItemForm(request.POST, request.FILES)
        if form.is_valid():
            form.save()
            messages.success(request, 'Portfolio item added.')
            return redirect('dashboard:admin_portfolio')
    else:
        form = PortfolioItemForm()
    items = PortfolioItem.objects.all()
    page_obj = Paginator(items, 12).get_page(request.GET.get('page'))
    return render(
        request,
        'dashboard/admin/portfolio.html',
        {'page_obj': page_obj, 'items': page_obj.object_list, 'form': form},
    )


@admin_required
@require_POST
def admin_portfolio_delete(request, pk):
    item = get_object_or_404(PortfolioItem, pk=pk)
    item.delete()
    messages.success(request, 'Portfolio item deleted.')
    return redirect('dashboard:admin_portfolio')


@admin_required
def admin_portfolio_edit(request, pk):
    item = get_object_or_404(PortfolioItem, pk=pk)
    if request.method == 'POST':
        form = PortfolioItemForm(request.POST, request.FILES, instance=item)
        if form.is_valid():
            form.save()
            messages.success(request, 'Portfolio item updated.')
            return redirect('dashboard:admin_portfolio')
    else:
        form = PortfolioItemForm(instance=item)
    return render(request, 'dashboard/admin/portfolio_edit.html', {'item': item, 'form': form})


# --- Testimonials ---

@admin_required
def admin_testimonials(request):
    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'toggle_approve':
            t = get_object_or_404(Testimonial, pk=request.POST.get('testimonial_id'))
            t.is_approved = not t.is_approved
            t.save(update_fields=['is_approved'])
            messages.success(request, 'Testimonial visibility updated.')
            return redirect('dashboard:admin_testimonials')
        if action == 'delete':
            get_object_or_404(Testimonial, pk=request.POST.get('testimonial_id')).delete()
            messages.success(request, 'Testimonial deleted.')
            return redirect('dashboard:admin_testimonials')
        form = TestimonialForm(request.POST, request.FILES)
        if form.is_valid():
            form.save()
            messages.success(request, 'Testimonial added.')
            return redirect('dashboard:admin_testimonials')
    else:
        form = TestimonialForm()
    testimonials = Testimonial.objects.all()
    return render(request, 'dashboard/admin/testimonials.html', {'testimonials': testimonials, 'form': form})


# --- Contact Enquiries ---

@admin_required
def admin_enquiries(request):
    if request.method == 'POST':
        enquiry = get_object_or_404(ContactSubmission, pk=request.POST.get('enquiry_id'))
        form = EnquiryUpdateForm(request.POST, instance=enquiry)
        if form.is_valid():
            form.save()
            messages.success(request, f'Enquiry from {enquiry.name} updated.')
        return redirect('dashboard:admin_enquiries')

    status_filter = request.GET.get('status', '').strip()
    qs = ContactSubmission.objects.all()
    if status_filter:
        qs = qs.filter(status=status_filter)
    page_obj = Paginator(qs, 15).get_page(request.GET.get('page'))
    return render(
        request,
        'dashboard/admin/enquiries.html',
        {
            'page_obj': page_obj,
            'enquiries': page_obj.object_list,
            'status_filter': status_filter,
            'status_choices': ContactSubmission.Status.choices,
            'query_string': f'status={status_filter}' if status_filter else '',
        },
    )


# --- Business Settings, Hours, Holidays, Slots ---

@admin_required
def admin_settings(request):
    settings_obj = BusinessSettings.get_solo()
    settings_form = BusinessSettingsForm(instance=settings_obj)
    hours_form = BusinessHoursForm()
    holiday_form = BusinessHolidayForm()
    slot_form = TimeSlotForm()

    if request.method == 'POST':
        section = request.POST.get('section')
        if section == 'settings':
            settings_form = BusinessSettingsForm(request.POST, instance=settings_obj)
            if settings_form.is_valid():
                settings_form.save()
                messages.success(request, 'Business settings saved.')
                return redirect('dashboard:admin_settings')
        elif section == 'hours':
            day = request.POST.get('day_of_week')
            existing = BusinessHours.objects.filter(day_of_week=day).first() if day is not None else None
            hours_form = BusinessHoursForm(request.POST, instance=existing)
            if hours_form.is_valid():
                hours_form.save()
                messages.success(request, 'Business hours updated.')
                return redirect('dashboard:admin_settings')
        elif section == 'holiday_add':
            holiday_form = BusinessHolidayForm(request.POST)
            if holiday_form.is_valid():
                holiday_form.save()
                messages.success(request, 'Holiday added.')
                return redirect('dashboard:admin_settings')
        elif section == 'holiday_delete':
            BusinessHoliday.objects.filter(pk=request.POST.get('holiday_id')).delete()
            messages.success(request, 'Holiday removed.')
            return redirect('dashboard:admin_settings')
        elif section == 'slot_add':
            slot_form = TimeSlotForm(request.POST)
            if slot_form.is_valid():
                slot_form.save()
                messages.success(request, 'Time slot added.')
                return redirect('dashboard:admin_settings')
        elif section == 'slot_delete':
            TimeSlot.objects.filter(pk=request.POST.get('slot_id')).delete()
            messages.success(request, 'Time slot removed.')
            return redirect('dashboard:admin_settings')

    return render(
        request,
        'dashboard/admin/settings.html',
        {
            'settings_form': settings_form,
            'hours_form': hours_form,
            'holiday_form': holiday_form,
            'slot_form': slot_form,
            'hours_list': BusinessHours.objects.all(),
            'holidays': BusinessHoliday.objects.all(),
            'slots': TimeSlot.objects.all(),
        },
    )


# --- Reports ---

@admin_required
def admin_reports(request):
    start_str = request.GET.get('start', '')
    end_str = request.GET.get('end', '')
    qs = Booking.objects.select_related('service', 'assigned_staff')
    try:
        if start_str:
            qs = qs.filter(appointment_date__gte=datetime.date.fromisoformat(start_str))
        if end_str:
            qs = qs.filter(appointment_date__lte=datetime.date.fromisoformat(end_str))
    except ValueError:
        messages.warning(request, 'Invalid date filter ignored.')

    if request.GET.get('export') == 'csv':
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="bookings_report.csv"'
        writer = csv.writer(response)
        writer.writerow(['Reference', 'Date', 'Start', 'End', 'Service', 'Artist', 'Customer', 'Email', 'Phone', 'Status', 'Price'])
        for b in qs:
            writer.writerow([
                b.booking_reference, b.appointment_date, b.start_time, b.end_time,
                b.service.title, b.assigned_staff.display_name if b.assigned_staff else '',
                b.customer_name, b.customer_email, b.customer_phone, b.status,
                b.service.price or '',
            ])
        return response

    by_status = list(qs.values('status').annotate(count=Count('id')).order_by('status'))
    by_service = list(
        qs.values('service__title')
        .annotate(count=Count('id'), revenue=Sum('service__price'))
        .order_by('-count')
    )
    total_revenue = (
        qs.filter(status__in=[Booking.Status.CONFIRMED, Booking.Status.COMPLETED])
        .aggregate(total=Sum('service__price'))['total']
        or 0
    )
    return render(
        request,
        'dashboard/admin/reports.html',
        {
            'total_count': qs.count(),
            'total_revenue': total_revenue,
            'by_status': by_status,
            'by_service': by_service,
            'start': start_str,
            'end': end_str,
        },
    )
