"""Authentication and profile forms using Django's built-in validation."""

from django import forms
from django.contrib.auth import authenticate
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import Group, User
from django.core.exceptions import ValidationError
from django.db.models import Q
from customers.models import CustomerProfile


class RegisterForm(UserCreationForm):
    """Customer registration form storing email cleanly and enforcing password validators."""

    full_name = forms.CharField(
        max_length=120,
        required=True,
        label='Full Name',
        widget=forms.TextInput(attrs={'placeholder': 'Your full name', 'autocomplete': 'name'}),
    )
    email = forms.EmailField(
        required=True,
        label='Email Address',
        widget=forms.EmailInput(attrs={'placeholder': 'you@example.com', 'autocomplete': 'email'}),
    )
    phone = forms.CharField(
        max_length=20,
        required=False,
        label='Phone Number (Optional)',
        widget=forms.TextInput(attrs={'placeholder': '+91 98XXXXXXXX', 'autocomplete': 'tel'}),
    )

    class Meta:
        model = User
        fields = ('full_name', 'email', 'phone', 'password1', 'password2')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['password1'].widget.attrs.update(
            {'placeholder': 'Create a strong password', 'autocomplete': 'new-password'}
        )
        self.fields['password2'].widget.attrs.update(
            {'placeholder': 'Confirm your password', 'autocomplete': 'new-password'}
        )
        for field in self.fields.values():
            existing = field.widget.attrs.get('class', '')
            field.widget.attrs['class'] = f'{existing} form-control'.strip()

    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()
        if User.objects.filter(Q(email__iexact=email) | Q(username__iexact=email)).exists():
            raise ValidationError('An account with this email address already exists.')
        return email

    def save(self, commit=True):
        user = super().save(commit=False)
        email = self.cleaned_data['email']
        full_name = self.cleaned_data['full_name'].strip()
        parts = full_name.split(' ', 1)
        user.username = email
        user.email = email
        user.first_name = parts[0]
        user.last_name = parts[1] if len(parts) > 1 else ''
        user.is_staff = False
        user.is_superuser = False
        if commit:
            user.save()
            customer_group, _ = Group.objects.get_or_create(name='Customer')
            user.groups.add(customer_group)
            CustomerProfile.objects.get_or_create(
                user=user,
                defaults={'phone': self.cleaned_data.get('phone', '').strip()},
            )
        return user


class LoginForm(forms.Form):
    """Login form supporting both email and legacy username login."""

    identifier = forms.CharField(
        max_length=150,
        required=True,
        label='Email or Username',
        widget=forms.TextInput(
            attrs={'class': 'form-control', 'placeholder': 'Enter your email or username', 'autocomplete': 'username'}
        ),
    )
    password = forms.CharField(
        required=True,
        label='Password',
        widget=forms.PasswordInput(
            attrs={'class': 'form-control', 'placeholder': 'Enter your password', 'autocomplete': 'current-password'}
        ),
    )

    def __init__(self, request=None, *args, **kwargs):
        self.request = request
        self.user_cache = None
        super().__init__(*args, **kwargs)

    def clean(self):
        cleaned = super().clean()
        identifier = (cleaned.get('identifier') or '').strip()
        password = cleaned.get('password') or ''
        if not identifier or not password:
            return cleaned

        # Try direct username match first, then check ALL case-insensitive email/username matches
        # (handles legacy/superuser accounts that may share the same email address).
        user = authenticate(self.request, username=identifier, password=password)
        if user is None:
            candidates = User.objects.filter(
                Q(email__iexact=identifier) | Q(username__iexact=identifier)
            ).order_by('-is_superuser', '-id')
            for candidate in candidates:
                matched = authenticate(self.request, username=candidate.username, password=password)
                if matched is not None:
                    user = matched
                    break

        if user is None:
            raise ValidationError('Invalid email/username or password.')
        if not user.is_active:
            raise ValidationError('This account is inactive. Please contact the studio.')

        self.user_cache = user
        return cleaned

    def get_user(self):
        return self.user_cache
