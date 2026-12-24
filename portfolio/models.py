from django.db import models
from core.validators import validate_image_file


class PortfolioItem(models.Model):
    """Curated portfolio item consolidating legacy Portfolio and PortfolioItem."""

    class Category(models.TextChoices):
        MAKEUP = 'makeup', 'Makeup'
        MEHENDI = 'mehendi', 'Mehendi'
        BRIDAL = 'bridal', 'Bridal'
        PARTY = 'party', 'Party'

    title = models.CharField(max_length=120)
    description = models.TextField(blank=True, default='')
    category = models.CharField(
        max_length=30,
        choices=Category.choices,
        default=Category.MAKEUP,
        db_index=True,
    )
    image = models.ImageField(
        upload_to='portfolio/',
        validators=[validate_image_file],
    )
    is_featured = models.BooleanField(default=False, db_index=True)
    display_order = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['display_order', '-created_at', 'id']

    def __str__(self) -> str:
        return f'{self.title} ({self.get_category_display()})'
