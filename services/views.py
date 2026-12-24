from django.shortcuts import get_object_or_404, render
from .models import Service


def service_list(request):
    category = request.GET.get('category', '').strip()
    qs = Service.objects.filter(is_active=True).prefetch_related('images')
    if category:
        qs = qs.filter(category=category)
    return render(
        request,
        'services/list.html',
        {
            'services': qs,
            'categories': Service.Category.choices,
            'active_category': category,
        },
    )


def service_detail(request, slug):
    service = get_object_or_404(
        Service.objects.prefetch_related('images'),
        slug=slug,
        is_active=True,
    )
    related = Service.objects.filter(is_active=True, category=service.category).exclude(pk=service.pk)[:3]
    return render(
        request,
        'services/detail.html',
        {'service': service, 'related_services': related},
    )
