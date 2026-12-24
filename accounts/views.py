"""Authentication views with secure POST-only logout, forms, and RBAC redirects."""

from django.contrib import messages
from django.contrib.auth import login, logout
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST
from bookings.services import claim_guest_bookings
from .forms import LoginForm, RegisterForm
from .permissions import redirect_for_role


def login_view(request):
    if request.user.is_authenticated:
        return redirect_for_role(request.user)

    next_url = request.GET.get('next') or request.POST.get('next') or ''
    if request.method == 'POST':
        form = LoginForm(request=request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            claimed = claim_guest_bookings(user)
            if claimed:
                messages.success(
                    request,
                    f'Welcome back, {user.first_name or user.username}! We linked {claimed} previous appointment(s) to your account.',
                )
            else:
                messages.success(request, f'Welcome back, {user.first_name or user.username}!')
            if next_url and url_has_allowed_host_and_scheme(
                url=next_url,
                allowed_hosts={request.get_host()},
                require_https=request.is_secure(),
            ):
                return redirect(next_url)
            return redirect_for_role(user)
    else:
        form = LoginForm(request=request)

    return render(
        request,
        'accounts/login.html',
        {'form': form, 'next': next_url},
    )


def register_view(request):
    if request.user.is_authenticated:
        return redirect_for_role(request.user)

    if request.method == 'POST':
        form = RegisterForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            claimed = claim_guest_bookings(user)
            if claimed:
                messages.success(
                    request,
                    f'Your account has been created and we linked {claimed} previous appointment(s) matching your email!',
                )
            else:
                messages.success(request, 'Your account has been created. Welcome!')
            return redirect('dashboard:customer_overview')
    else:
        form = RegisterForm()

    return render(request, 'accounts/register.html', {'form': form})


@require_POST
def logout_view(request):
    logout(request)
    messages.info(request, 'You have been signed out.')
    return redirect(reverse('home'))
