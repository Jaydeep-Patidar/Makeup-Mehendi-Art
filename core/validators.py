"""Reusable validators for secure file uploads and phone/data hygiene."""

import os
from django.conf import settings
from django.core.exceptions import ValidationError
from PIL import Image


def validate_image_file(file_obj) -> None:
    """Validate uploaded image extension, size, and actual image integrity."""
    if not file_obj:
        return

    ext = os.path.splitext(file_obj.name)[1].lower()
    allowed_exts = getattr(settings, 'ALLOWED_IMAGE_EXTENSIONS', ('.jpg', '.jpeg', '.png', '.webp'))
    if ext not in allowed_exts:
        raise ValidationError(
            f'Unsupported file type "{ext}". Allowed types: {", ".join(allowed_exts)}.'
        )

    max_mb = getattr(settings, 'MAX_UPLOAD_IMAGE_SIZE_MB', 5)
    if file_obj.size and file_obj.size > max_mb * 1024 * 1024:
        raise ValidationError(f'Image file size must not exceed {max_mb} MB.')

    # Only inspect newly uploaded files (skip already-saved FieldFiles during unrelated saves)
    if hasattr(file_obj, 'file') and getattr(file_obj, '_committed', True) is False:
        try:
            pos = file_obj.tell()
        except Exception:
            pos = 0
        try:
            img = Image.open(file_obj)
            img.verify()
        except Exception as exc:
            raise ValidationError('Uploaded file is not a valid image.') from exc
        finally:
            try:
                file_obj.seek(pos)
            except Exception:
                pass
