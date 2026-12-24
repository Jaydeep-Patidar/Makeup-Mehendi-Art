from django.contrib import admin
from .models import PortfolioItem


@admin.register(PortfolioItem)
class PortfolioItemAdmin(admin.ModelAdmin):
    list_display = ('title', 'category', 'is_featured', 'display_order', 'created_at')
    list_filter = ('category', 'is_featured')
    search_fields = ('title', 'description')
    list_editable = ('category', 'is_featured', 'display_order')
