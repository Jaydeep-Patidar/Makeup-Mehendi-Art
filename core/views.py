"""Core public pages, SEO endpoints, health check, and custom error handlers."""

from django.db import connection
from django.http import HttpResponse, JsonResponse
from django.shortcuts import render
from portfolio.models import PortfolioItem
from services.models import Service
from staff.models import StaffProfile
from testimonials.models import Testimonial


def home_view(request):
    """Public luxury homepage."""
    services = Service.objects.filter(is_active=True).order_by('-is_featured', 'display_order')[:3]
    portfolio_items = PortfolioItem.objects.all().order_by('-is_featured', 'display_order', '-created_at')[:6]
    testimonials = Testimonial.objects.filter(is_approved=True).order_by('-is_featured', '-created_at')[:3]
    return render(
        request,
        'core/home.html',
        {
            'services': services,
            'portfolio_items': portfolio_items,
            'testimonials': testimonials,
        },
    )


def about_view(request):
    """Public studio story and artists page."""
    artists = StaffProfile.objects.filter(is_active=True).select_related('user')
    testimonials = Testimonial.objects.filter(is_approved=True)[:3]
    return render(
        request,
        'core/about.html',
        {'artists': artists, 'testimonials': testimonials},
    )


def privacy_policy_view(request):
    return render(request, 'core/privacy_policy.html')


def terms_view(request):
    return render(request, 'core/terms.html')


def robots_txt(request):
    sitemap_url = request.build_absolute_uri('/sitemap.xml')
    lines = [
        'User-agent: *',
        'Allow: /',
        'Disallow: /admin/',
        'Disallow: /dashboard/',
        'Disallow: /accounts/',
        f'Sitemap: {sitemap_url}',
    ]
    return HttpResponse('\n'.join(lines), content_type='text/plain')


def health_check(request):
    """Lightweight production health check verifying DB connectivity and active media storage."""
    from django.conf import settings as dj_settings
    backend = dj_settings.STORAGES.get('default', {}).get('BACKEND', '')
    media_storage = 'cloudinary' if 'cloudinary' in backend.lower() else 'filesystem'
    try:
        with connection.cursor() as cursor:
            cursor.execute('SELECT 1')
            cursor.fetchone()
        return JsonResponse({
            'status': 'ok',
            'database': 'connected',
            'media_storage': media_storage,
        })
    except Exception:
        return JsonResponse({
            'status': 'error',
            'database': 'unreachable',
            'media_storage': media_storage,
        }, status=503)


def custom_403(request, exception=None):
    return render(request, 'errors/403.html', status=403)


def custom_404(request, exception=None):
    return render(request, 'errors/404.html', status=404)


def custom_500(request):
    return render(request, 'errors/500.html', status=500)
