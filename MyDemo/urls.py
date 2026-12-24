"""Root URL configuration for Makeup & Mehendi Art."""

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.contrib.sitemaps.views import sitemap
from django.urls import include, path
from core import views as core_views
from core.sitemaps import ServiceSitemap, StaticViewSitemap

sitemaps = {
    'static': StaticViewSitemap,
    'services': ServiceSitemap,
}

handler403 = 'core.views.custom_403'
handler404 = 'core.views.custom_404'
handler500 = 'core.views.custom_500'

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', core_views.home_view, name='home'),
    path('home/', core_views.home_view, name='home_alias'),
    path('about/', core_views.about_view, name='about'),
    path('privacy-policy/', core_views.privacy_policy_view, name='privacy_policy'),
    path('terms/', core_views.terms_view, name='terms'),
    path('robots.txt', core_views.robots_txt, name='robots_txt'),
    path('sitemap.xml', sitemap, {'sitemaps': sitemaps}, name='django.contrib.sitemaps.views.sitemap'),
    path('health/', core_views.health_check, name='health_check'),

    # Modular apps
    path('accounts/', include('accounts.accounts_url')),
    path('services/', include('services.urls')),
    path('portfolio/', include('portfolio.urls')),
    path('booking/', include('bookings.urls')),
    path('contact/', include('contact.urls')),
    path('dashboard/', include('dashboard.urls')),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
