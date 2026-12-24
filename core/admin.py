from django.contrib import admin
from .models import BusinessHoliday, BusinessHours, BusinessSettings, Notification, TimeSlot


@admin.register(BusinessSettings)
class BusinessSettingsAdmin(admin.ModelAdmin):
    list_display = ('business_name', 'phone', 'email', 'slot_interval_minutes', 'updated_at')


@admin.register(BusinessHours)
class BusinessHoursAdmin(admin.ModelAdmin):
    list_display = ('day_of_week', 'open_time', 'close_time', 'is_closed')
    list_editable = ('open_time', 'close_time', 'is_closed')


@admin.register(BusinessHoliday)
class BusinessHolidayAdmin(admin.ModelAdmin):
    list_display = ('date', 'reason', 'is_recurring_yearly')
    list_filter = ('is_recurring_yearly',)
    search_fields = ('reason',)


@admin.register(TimeSlot)
class TimeSlotAdmin(admin.ModelAdmin):
    list_display = ('label', 'start_time', 'end_time', 'is_active')
    list_editable = ('is_active',)


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ('title', 'recipient', 'notification_type', 'is_read', 'created_at')
    list_filter = ('notification_type', 'is_read')
    search_fields = ('title', 'recipient__username', 'recipient__email')
