"""
Production settings for Makeup & Mehendi Art (Render + Neon Postgres + Cloudinary).
Requires SECRET_KEY, ALLOWED_HOSTS (or RENDER_EXTERNAL_HOSTNAME), and DATABASE_URL/DB_NAME.
"""

import os
from urllib.parse import urlparse
from django.core.exceptions import ImproperlyConfigured
from .base import *  # noqa: F401, F403
from .base import env_bool, env_list, parse_database_url

DEBUG = False

SECRET_KEY = os.environ.get('SECRET_KEY')
if not SECRET_KEY:
    raise ImproperlyConfigured('SECRET_KEY environment variable must be set in production.')

ALLOWED_HOSTS = env_list('ALLOWED_HOSTS')
RENDER_EXTERNAL_HOSTNAME = os.environ.get('RENDER_EXTERNAL_HOSTNAME', '').strip()
if RENDER_EXTERNAL_HOSTNAME and RENDER_EXTERNAL_HOSTNAME not in ALLOWED_HOSTS:
    ALLOWED_HOSTS.append(RENDER_EXTERNAL_HOSTNAME)

if not ALLOWED_HOSTS:
    raise ImproperlyConfigured('ALLOWED_HOSTS (or RENDER_EXTERNAL_HOSTNAME) must be set in production.')

CSRF_TRUSTED_ORIGINS = env_list('CSRF_TRUSTED_ORIGINS')
if RENDER_EXTERNAL_HOSTNAME:
    render_origin = f'https://{RENDER_EXTERNAL_HOSTNAME}'
    if render_origin not in CSRF_TRUSTED_ORIGINS:
        CSRF_TRUSTED_ORIGINS.append(render_origin)

# Database: Neon / PostgreSQL via DATABASE_URL (supports ?sslmode=require) or DB_* vars
DATABASE_URL = os.environ.get('DATABASE_URL', '')
if DATABASE_URL:
    DATABASES = {'default': parse_database_url(DATABASE_URL)}
elif os.environ.get('DB_NAME'):
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.postgresql',
            'NAME': os.environ['DB_NAME'],
            'USER': os.environ.get('DB_USER', ''),
            'PASSWORD': os.environ.get('DB_PASSWORD', ''),
            'HOST': os.environ.get('DB_HOST', 'localhost'),
            'PORT': os.environ.get('DB_PORT', '5432'),
            'CONN_MAX_AGE': int(os.environ.get('DB_CONN_MAX_AGE', '60')),
            'CONN_HEALTH_CHECKS': True,
        }
    }
else:
    raise ImproperlyConfigured('Set DATABASE_URL or DB_NAME for production PostgreSQL.')

# Storages: default filesystem + optional WhiteNoise (static) + optional Cloudinary (media)
STORAGES = {
    'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
    'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'},
}

# Static file serving with WhiteNoise when installed
try:
    import whitenoise  # noqa: F401
    MIDDLEWARE.insert(1, 'whitenoise.middleware.WhiteNoiseMiddleware')  # noqa: F405
    STORAGES['staticfiles'] = {
        'BACKEND': 'whitenoise.storage.CompressedStaticFilesStorage',
    }
except ImportError:
    pass

# Persistent media storage via Cloudinary when configured
_raw_cloud_url = os.environ.get('CLOUDINARY_URL', '').strip().strip('"').strip("'")
if _raw_cloud_url.startswith('CLOUDINARY_URL='):
    _raw_cloud_url = _raw_cloud_url.split('=', 1)[1].strip().strip('"').strip("'")
if _raw_cloud_url:
    # Ensure cloudinary SDK itself sees the cleaned URL when imported
    os.environ['CLOUDINARY_URL'] = _raw_cloud_url

CLOUDINARY_URL = _raw_cloud_url
CLOUDINARY_CLOUD_NAME = os.environ.get('CLOUDINARY_CLOUD_NAME', '').strip()
CLOUDINARY_API_KEY = os.environ.get('CLOUDINARY_API_KEY', '').strip()
CLOUDINARY_API_SECRET = os.environ.get('CLOUDINARY_API_SECRET', '').strip()

if CLOUDINARY_URL and not (CLOUDINARY_CLOUD_NAME and CLOUDINARY_API_KEY and CLOUDINARY_API_SECRET):
    _parsed_cloud = urlparse(CLOUDINARY_URL)
    if _parsed_cloud.scheme != 'cloudinary':
        raise ImproperlyConfigured(
            'CLOUDINARY_URL must start with "cloudinary://<API_KEY>:<API_SECRET>@<CLOUD_NAME>" '
            '(check Render → Environment → CLOUDINARY_URL for typos or extra text).'
        )
    CLOUDINARY_CLOUD_NAME = _parsed_cloud.hostname or ''
    CLOUDINARY_API_KEY = _parsed_cloud.username or ''
    CLOUDINARY_API_SECRET = _parsed_cloud.password or ''

MEDIA_STORAGE_ACTIVE = 'filesystem'
if CLOUDINARY_CLOUD_NAME and CLOUDINARY_API_KEY and CLOUDINARY_API_SECRET:
    import importlib.util
    if importlib.util.find_spec('cloudinary') and importlib.util.find_spec('cloudinary_storage'):
        INSTALLED_APPS = list(INSTALLED_APPS)  # noqa: F405
        if 'cloudinary_storage' not in INSTALLED_APPS:
            INSTALLED_APPS.insert(INSTALLED_APPS.index('django.contrib.staticfiles') + 1, 'cloudinary_storage')
        if 'cloudinary' not in INSTALLED_APPS:
            INSTALLED_APPS.insert(INSTALLED_APPS.index('cloudinary_storage') + 1, 'cloudinary')
        CLOUDINARY_STORAGE = {
            'CLOUD_NAME': CLOUDINARY_CLOUD_NAME,
            'API_KEY': CLOUDINARY_API_KEY,
            'API_SECRET': CLOUDINARY_API_SECRET,
            'SECURE': True,
        }
        STORAGES['default'] = {
            'BACKEND': 'cloudinary_storage.storage.MediaCloudinaryStorage',
        }
        MEDIA_STORAGE_ACTIVE = 'cloudinary'
    else:
        import logging
        logging.getLogger(__name__).warning(
            'Cloudinary credentials are set but cloudinary/django-cloudinary-storage is not installed; falling back to FileSystemStorage.'
        )
else:
    import logging
    logging.getLogger(__name__).warning(
        'Cloudinary credentials not configured; uploaded media will use ephemeral FileSystemStorage (404 when DEBUG=False).'
    )

# HTTPS & cookie security
SECURE_SSL_REDIRECT = env_bool('SECURE_SSL_REDIRECT', True)
SESSION_COOKIE_SECURE = env_bool('SESSION_COOKIE_SECURE', True)
CSRF_COOKIE_SECURE = env_bool('CSRF_COOKIE_SECURE', True)
SECURE_HSTS_SECONDS = int(os.environ.get('SECURE_HSTS_SECONDS', '31536000'))
SECURE_HSTS_INCLUDE_SUBDOMAINS = env_bool('SECURE_HSTS_INCLUDE_SUBDOMAINS', True)
SECURE_HSTS_PRELOAD = env_bool('SECURE_HSTS_PRELOAD', True)
SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')

# SMTP email in production (override to console backend if SMTP not yet configured)
EMAIL_BACKEND = os.environ.get(
    'EMAIL_BACKEND',
    'django.core.mail.backends.console.EmailBackend',
)
