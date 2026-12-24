from django.contrib import admin
from .models import StaffAvailability, StaffProfile


class StaffAvailabilityInline(admin.TabularInline):
    model = StaffAvailability
    extra = 0


@admin.register(StaffProfile)
class StaffProfileAdmin(admin.ModelAdmin):
    list_display = ('display_name', 'title', 'specialty', 'is_accepting_bookings', 'is_active')
    list_filter = ('specialty', 'is_accepting_bookings', 'is_active')
    search_fields = ('display_name', 'user__username', 'user__email')
    inlines = [StaffAvailabilityInline]


@admin.register(StaffAvailability)
class StaffAvailabilityAdmin(admin.ModelAdmin):
    list_display = ('staff', 'day_of_week', 'start_time', 'end_time', 'is_available')
    list_filter = ('day_of_week', 'is_available', 'staff')
