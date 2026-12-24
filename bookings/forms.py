import datetime
from django import forms
from services.models import Service
from staff.models import StaffProfile
from .models import Booking


class BookingCreateForm(forms.Form):
    service = forms.ModelChoiceField(
        queryset=Service.objects.filter(is_active=True),
        empty_label='Select a service',
        widget=forms.Select(attrs={'class': 'form-control', 'id': 'id_service'}),
    )
    assigned_staff = forms.ModelChoiceField(
        queryset=StaffProfile.objects.filter(is_active=True, is_accepting_bookings=True),
        required=False,
        empty_label='Any available artist',
        label='Preferred Artist (Optional)',
        widget=forms.Select(attrs={'class': 'form-control', 'id': 'id_assigned_staff'}),
    )
    appointment_date = forms.DateField(
        label='Preferred Date',
        widget=forms.DateInput(attrs={'type': 'date', 'class': 'form-control', 'id': 'id_appointment_date'}),
    )
    start_time = forms.TimeField(
        label='Preferred Time Slot',
        input_formats=['%H:%M', '%H:%M:%S'],
        widget=forms.TimeInput(attrs={'type': 'time', 'class': 'form-control', 'id': 'id_start_time'}),
    )
    customer_name = forms.CharField(
        max_length=100,
        label='Your Name',
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Full name'}),
    )
    customer_email = forms.EmailField(
        label='Email Address',
        widget=forms.EmailInput(attrs={'class': 'form-control', 'placeholder': 'you@example.com'}),
    )
    customer_phone = forms.CharField(
        max_length=20,
        label='Phone Number',
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': '+91 98XXXXXXXX'}),
    )
    customer_message = forms.CharField(
        required=False,
        label='Notes / Event Details (Optional)',
        widget=forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'Share event timing, skin preferences, or bridal details.'}),
    )
    website = forms.CharField(required=False, widget=forms.HiddenInput())

    def clean_appointment_date(self):
        d = self.cleaned_data['appointment_date']
        if d < datetime.date.today():
            raise forms.ValidationError('Please select today or a future date.')
        return d

    def clean_website(self):
        if self.cleaned_data.get('website'):
            raise forms.ValidationError('Spam detected.')
        return ''


class BookingCancelForm(forms.Form):
    reason = forms.CharField(
        required=False,
        max_length=500,
        label='Cancellation Reason (Optional)',
        widget=forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'Optional reason for cancelling'}),
    )
