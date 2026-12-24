from django.contrib import admin
from .models import Booking


@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin):
    list_display = (
        'booking_reference',
        'customer_name',
        'service',
        'assigned_staff',
        'appointment_date',
        'start_time',
        'end_time',
        'status',
    )
    list_filter = ('status', 'service', 'assigned_staff', 'appointment_date')
    search_fields = ('booking_reference', 'customer_name', 'customer_email', 'customer_phone')
    readonly_fields = ('booking_reference', 'created_at', 'updated_at')
    date_hierarchy = 'appointment_date'
