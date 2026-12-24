import re
from django import forms
from django.contrib.auth.models import Group, User
from django.core.exceptions import ValidationError
from bookings.models import Booking
from contact.models import ContactSubmission
from core.models import BusinessHoliday, BusinessHours, BusinessSettings, TimeSlot
from customers.models import CustomerProfile
from portfolio.models import PortfolioItem
from services.models import Service, ServiceImage
from staff.models import StaffAvailability, StaffProfile
from testimonials.models import Testimonial


class _StyledModelForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            if not isinstance(field.widget, (forms.CheckboxInput, forms.HiddenInput)):
                existing = field.widget.attrs.get('class', '')
                field.widget.attrs['class'] = f'{existing} form-control'.strip()


class CustomerProfileForm(_StyledModelForm):
    first_name = forms.CharField(max_length=150, required=False, label='First Name')
    last_name = forms.CharField(max_length=150, required=False, label='Last Name')
    email = forms.EmailField(required=True, label='Email Address')

    class Meta:
        model = CustomerProfile
        fields = ['phone', 'address', 'preferred_contact', 'notes']
        widgets = {
            'address': forms.Textarea(attrs={'rows': 2}),
            'notes': forms.Textarea(attrs={'rows': 2}),
        }

    def __init__(self, *args, user=None, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)
        if user:
            self.fields['first_name'].initial = user.first_name
            self.fields['last_name'].initial = user.last_name
            self.fields['email'].initial = user.email
        for name in ('first_name', 'last_name', 'email'):
            self.fields[name].widget.attrs['class'] = 'form-control'

    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()
        if self.user and User.objects.exclude(pk=self.user.pk).filter(email__iexact=email).exists():
            raise ValidationError('This email address is already in use.')
        return email

    def save(self, commit=True):
        profile = super().save(commit=commit)
        if self.user and commit:
            self.user.first_name = self.cleaned_data.get('first_name', '').strip()
            self.user.last_name = self.cleaned_data.get('last_name', '').strip()
            self.user.email = self.cleaned_data['email']
            self.user.save(update_fields=['first_name', 'last_name', 'email'])
        return profile


class StaffAvailabilityForm(_StyledModelForm):
    class Meta:
        model = StaffAvailability
        fields = ['day_of_week', 'start_time', 'end_time', 'is_available']
        widgets = {
            'start_time': forms.TimeInput(attrs={'type': 'time'}),
            'end_time': forms.TimeInput(attrs={'type': 'time'}),
        }


class StaffProfileForm(_StyledModelForm):
    class Meta:
        model = StaffProfile
        fields = ['display_name', 'title', 'specialty', 'phone', 'bio', 'avatar', 'is_accepting_bookings', 'is_active']
        widgets = {'bio': forms.Textarea(attrs={'rows': 3})}


class StaffCreateForm(forms.Form):
    full_name = forms.CharField(max_length=100, widget=forms.TextInput(attrs={'class': 'form-control'}))
    email = forms.EmailField(widget=forms.EmailInput(attrs={'class': 'form-control'}))
    password = forms.CharField(
        min_length=8,
        widget=forms.PasswordInput(attrs={'class': 'form-control'}),
        help_text='Minimum 8 characters.',
    )
    title = forms.CharField(max_length=100, initial='Artist', widget=forms.TextInput(attrs={'class': 'form-control'}))
    specialty = forms.ChoiceField(choices=StaffProfile.Specialty.choices, widget=forms.Select(attrs={'class': 'form-control'}))
    phone = forms.CharField(max_length=20, required=False, widget=forms.TextInput(attrs={'class': 'form-control'}))
    bio = forms.CharField(required=False, widget=forms.Textarea(attrs={'class': 'form-control', 'rows': 2}))

    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()
        if User.objects.filter(email__iexact=email).exists() or User.objects.filter(username__iexact=email).exists():
            raise ValidationError('A user with this email already exists.')
        return email

    def save(self) -> StaffProfile:
        email = self.cleaned_data['email']
        full_name = self.cleaned_data['full_name'].strip()
        parts = full_name.split(' ', 1)
        user = User.objects.create_user(
            username=email,
            email=email,
            password=self.cleaned_data['password'],
            first_name=parts[0],
            last_name=parts[1] if len(parts) > 1 else '',
            is_staff=False,
        )
        staff_group, _ = Group.objects.get_or_create(name='Staff')
        user.groups.add(staff_group)
        return StaffProfile.objects.create(
            user=user,
            display_name=full_name,
            title=self.cleaned_data['title'],
            specialty=self.cleaned_data['specialty'],
            phone=self.cleaned_data.get('phone', ''),
            bio=self.cleaned_data.get('bio', ''),
        )


class ServiceForm(_StyledModelForm):
    class Meta:
        model = Service
        fields = [
            'title', 'category', 'short_description', 'description',
            'price', 'duration_minutes', 'image', 'is_featured', 'is_active', 'display_order',
        ]
        widgets = {'description': forms.Textarea(attrs={'rows': 4})}


class ServiceImageForm(_StyledModelForm):
    class Meta:
        model = ServiceImage
        fields = ['image', 'caption', 'display_order']


class PortfolioItemForm(_StyledModelForm):
    class Meta:
        model = PortfolioItem
        fields = ['title', 'category', 'description', 'image', 'is_featured', 'display_order']
        widgets = {'description': forms.Textarea(attrs={'rows': 3})}


class TestimonialForm(_StyledModelForm):
    class Meta:
        model = Testimonial
        fields = ['client_name', 'service_label', 'rating', 'content', 'image', 'is_approved', 'is_featured']
        widgets = {'content': forms.Textarea(attrs={'rows': 3})}


class AdminBookingUpdateForm(_StyledModelForm):
    class Meta:
        model = Booking
        fields = ['assigned_staff', 'status', 'appointment_date', 'start_time', 'internal_notes']
        widgets = {
            'appointment_date': forms.DateInput(attrs={'type': 'date'}),
            'start_time': forms.TimeInput(attrs={'type': 'time'}),
            'internal_notes': forms.Textarea(attrs={'rows': 3}),
        }


class EnquiryUpdateForm(_StyledModelForm):
    class Meta:
        model = ContactSubmission
        fields = ['status', 'admin_notes']
        widgets = {'admin_notes': forms.Textarea(attrs={'rows': 2})}


class BusinessSettingsForm(_StyledModelForm):
    # Accept raw URL or pasted <iframe> snippet so clean_google_maps_embed_url can extract src
    google_maps_embed_url = forms.CharField(
        required=False,
        max_length=1200,
        label='Google Maps Embed URL',
        help_text='From Google Maps → Share → Embed a map (copy the src URL or the full iframe code). Leave blank to auto-embed your Address.',
        widget=forms.TextInput(attrs={'placeholder': 'https://www.google.com/maps/embed?pb=...'}),
    )

    class Meta:
        model = BusinessSettings
        fields = [
            'business_name', 'tagline', 'email', 'phone', 'whatsapp_number',
            'instagram_url', 'address', 'google_maps_embed_url', 'google_maps_link',
            'slot_interval_minutes', 'default_service_duration_minutes',
            'min_cancellation_hours', 'max_advance_booking_days',
        ]
        widgets = {'address': forms.Textarea(attrs={'rows': 2})}

    def clean_google_maps_embed_url(self):
        raw = (self.cleaned_data.get('google_maps_embed_url') or '').strip()
        if not raw:
            return ''
        # If admin pasted the full <iframe ... src="..."> HTML, extract src cleanly
        if '<iframe' in raw.lower():
            match = re.search(r'src=["\']([^"\']+)["\']', raw, re.IGNORECASE)
            if not match:
                raise ValidationError('Could not find a src="..." URL inside the pasted iframe code.')
            raw = match.group(1).strip()
        if 'maps.app.goo.gl' in raw or 'goo.gl/maps' in raw:
            raise ValidationError(
                'Short share links (maps.app.goo.gl) cannot be embedded in an iframe. '
                'Put that link in "Google Maps link" instead, and either use Google Maps → Share → Embed a map '
                'or leave this field blank to auto-map your studio address.'
            )
        if not (raw.startswith('https://') and ('google.com/maps/embed' in raw or 'output=embed' in raw)):
            raise ValidationError(
                'Please enter a valid Google Maps embed URL starting with https://www.google.com/maps/embed? '
                '(or leave blank to auto-embed your address).'
            )
        return raw


class BusinessHoursForm(_StyledModelForm):
    class Meta:
        model = BusinessHours
        fields = ['day_of_week', 'open_time', 'close_time', 'is_closed']
        widgets = {
            'open_time': forms.TimeInput(attrs={'type': 'time'}),
            'close_time': forms.TimeInput(attrs={'type': 'time'}),
        }


class BusinessHolidayForm(_StyledModelForm):
    class Meta:
        model = BusinessHoliday
        fields = ['date', 'reason', 'is_recurring_yearly']
        widgets = {'date': forms.DateInput(attrs={'type': 'date'})}


class TimeSlotForm(_StyledModelForm):
    class Meta:
        model = TimeSlot
        fields = ['label', 'start_time', 'end_time', 'is_active']
        widgets = {
            'start_time': forms.TimeInput(attrs={'type': 'time'}),
            'end_time': forms.TimeInput(attrs={'type': 'time'}),
        }
