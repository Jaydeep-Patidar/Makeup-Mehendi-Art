"""XML Sitemap definitions for SEO."""

from django.contrib.sitemaps import Sitemap
from django.urls import reverse
from services.models import Service


class StaticViewSitemap(Sitemap):
    priority = 0.8
    changefreq = 'weekly'

    def items(self):
        return ['home', 'about', 'services:list', 'portfolio:list', 'booking:create', 'contact:contact', 'privacy_policy', 'terms']

    def location(self, item):
        return reverse(item)


class ServiceSitemap(Sitemap):
    priority = 0.7
    changefreq = 'weekly'

    def items(self):
        return Service.objects.filter(is_active=True)

    def location(self, obj):
        return reverse('services:detail', kwargs={'slug': obj.slug})

    def lastmod(self, obj):
        return obj.updated_at
