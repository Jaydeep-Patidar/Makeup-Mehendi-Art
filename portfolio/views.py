from django.core.paginator import Paginator
from django.shortcuts import render
from .models import PortfolioItem


def portfolio_list(request):
    category = request.GET.get('category', '').strip()
    qs = PortfolioItem.objects.all()
    if category and category in dict(PortfolioItem.Category.choices):
        qs = qs.filter(category=category)

    paginator = Paginator(qs, 12)
    page_obj = paginator.get_page(request.GET.get('page'))
    query_string = f'category={category}' if category else ''

    return render(
        request,
        'portfolio/list.html',
        {
            'page_obj': page_obj,
            'portfolio_items': page_obj.object_list,
            'categories': PortfolioItem.Category.choices,
            'active_category': category,
            'query_string': query_string,
        },
    )
