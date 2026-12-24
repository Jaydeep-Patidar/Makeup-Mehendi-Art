from django.contrib.auth.decorators import login_required
from django.urls import path
from accounts.permissions import redirect_for_role
from . import views_admin, views_customer, views_staff

app_name = 'dashboard'


@login_required
def dashboard_router(request):
    return redirect_for_role(request.user)


urlpatterns = [
    path('', dashboard_router, name='router'),

    # Customer
    path('customer/', views_customer.customer_overview, name='customer_overview'),
    path('customer/bookings/', views_customer.customer_bookings, name='customer_bookings'),
    path('customer/bookings/<int:pk>/', views_customer.customer_booking_detail, name='customer_booking_detail'),
    path('customer/bookings/<int:pk>/cancel/', views_customer.customer_booking_cancel, name='customer_booking_cancel'),
    path('customer/profile/', views_customer.customer_profile, name='customer_profile'),
    path('customer/notifications/', views_customer.customer_notifications, name='customer_notifications'),

    # Staff
    path('staff/', views_staff.staff_overview, name='staff_overview'),
    path('staff/appointments/', views_staff.staff_appointments, name='staff_appointments'),
    path('staff/appointments/<int:pk>/', views_staff.staff_appointment_detail, name='staff_appointment_detail'),
    path('staff/appointments/<int:pk>/status/', views_staff.staff_appointment_status, name='staff_appointment_status'),
    path('staff/schedule/', views_staff.staff_schedule, name='staff_schedule'),

    # Admin
    path('admin/', views_admin.admin_overview, name='admin_overview'),
    path('admin/bookings/', views_admin.admin_bookings, name='admin_bookings'),
    path('admin/bookings/<int:pk>/', views_admin.admin_booking_detail, name='admin_booking_detail'),
    path('admin/calendar/', views_admin.admin_calendar, name='admin_calendar'),
    path('admin/calendar/feed/', views_admin.admin_calendar_feed, name='admin_calendar_feed'),
    path('admin/customers/', views_admin.admin_customers, name='admin_customers'),
    path('admin/staff/', views_admin.admin_staff, name='admin_staff'),
    path('admin/staff/<int:pk>/edit/', views_admin.admin_staff_edit, name='admin_staff_edit'),
    path('admin/services/', views_admin.admin_services, name='admin_services'),
    path('admin/services/<int:pk>/edit/', views_admin.admin_service_edit, name='admin_service_edit'),
    path('admin/portfolio/', views_admin.admin_portfolio, name='admin_portfolio'),
    path('admin/portfolio/<int:pk>/edit/', views_admin.admin_portfolio_edit, name='admin_portfolio_edit'),
    path('admin/portfolio/<int:pk>/delete/', views_admin.admin_portfolio_delete, name='admin_portfolio_delete'),
    path('admin/testimonials/', views_admin.admin_testimonials, name='admin_testimonials'),
    path('admin/enquiries/', views_admin.admin_enquiries, name='admin_enquiries'),
    path('admin/settings/', views_admin.admin_settings, name='admin_settings'),
    path('admin/reports/', views_admin.admin_reports, name='admin_reports'),
]
