from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from core.validators import validate_image_file


class Testimonial(models.Model):
    """Verified client review displayed on public pages."""

    client_name = models.CharField(max_length=100)
    content = models.TextField()
    rating = models.PositiveSmallIntegerField(
        default=5,
        validators=[MinValueValidator(1), MaxValueValidator(5)],
    )
    service_label = models.CharField(max_length=100, blank=True, default='')
    image = models.ImageField(
        upload_to='testimonials/',
        blank=True,
        null=True,
        validators=[validate_image_file],
    )
    is_approved = models.BooleanField(default=True, db_index=True)
    is_featured = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-is_featured', '-created_at']

    def __str__(self) -> str:
        return f'{self.client_name} ({self.rating}/5)'
