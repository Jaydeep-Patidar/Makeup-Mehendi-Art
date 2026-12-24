from django.db import models
from django.utils.text import slugify
from core.validators import validate_image_file


class Service(models.Model):
    """A beauty service offered by the studio."""

    class Category(models.TextChoices):
        MAKEUP = 'makeup', 'Makeup'
        MEHENDI = 'mehendi', 'Mehendi'
        BRIDAL = 'bridal', 'Bridal'
        PARTY = 'party', 'Party'
        GROOMING = 'grooming', 'Grooming'

    title = models.CharField(max_length=120)
    slug = models.SlugField(max_length=140, unique=True, blank=True)
    category = models.CharField(
        max_length=30,
        choices=Category.choices,
        default=Category.MAKEUP,
        db_index=True,
    )
    short_description = models.CharField(max_length=250, blank=True, default='')
    description = models.TextField()
    price = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    duration_minutes = models.PositiveIntegerField(
        default=60,
        help_text='Estimated service duration in minutes (used for booking slots).',
    )
    image = models.ImageField(
        upload_to='services/',
        validators=[validate_image_file],
    )
    is_featured = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True, db_index=True)
    display_order = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['display_order', 'title']

    def __str__(self) -> str:
        return self.title

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.title)[:120] or 'service'
            slug = base
            counter = 1
            while Service.objects.exclude(pk=self.pk).filter(slug=slug).exists():
                slug = f'{base}-{counter}'
                counter += 1
            self.slug = slug
        super().save(*args, **kwargs)


class ServiceImage(models.Model):
    """Additional gallery images for a service detail page."""

    service = models.ForeignKey(
        Service,
        on_delete=models.CASCADE,
        related_name='images',
    )
    image = models.ImageField(
        upload_to='services/gallery/',
        validators=[validate_image_file],
    )
    caption = models.CharField(max_length=150, blank=True, default='')
    display_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['display_order', 'id']

    def __str__(self) -> str:
        return f'{self.service.title} - Image {self.pk or "new"}'
