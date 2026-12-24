"""
Base Django settings for Makeup & Mehendi Art.
Environment-specific overrides live in dev.py and prod.py.
"""

import os
from pathlib import Path
from urllib.parse import parse_qs, urlparse

# Build paths inside the project: BASE_DIR = Demo/MyDemo/
BASE_DIR = Path(__file__).resolve().parent.parent.parent


def _load_dotenv(env_path: Path) -> None:
    """Minimal .env loader (no external dependency required)."""
    if not env_path.is_file():
        return
    for raw_line in env_path.read_text(encoding='utf-8').splitlines():
        line = raw_line.strip()
        if not line or line.startswith('#') or '=' not in line:
            continue
        key, value = line.split('=', 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        os.environ.setdefault(key, value)


_load_dotenv(BASE_DIR / '.env')


def env_bool(key: str, default: bool = False) -> bool:
    val = os.environ.get(key)
    if val is None:
        return default
    return val.strip().lower() in ('1', 'true', 'yes', 'on')


def env_list(key: str, default: str = '') -> list[str]:
    raw = os.environ.get(key, default)
    return [item.strip() for item in raw.split(',') if item.strip()]


def parse_database_url(url: str) -> dict:
    parsed = urlparse(url)
    scheme = parsed.scheme.lower()
    if scheme in ('postgres', 'postgresql'):
        query = parse_qs(parsed.query)
        options = {}
        if 'sslmode' in query:
            options['sslmode'] = query['sslmode'][0]
        if 'channel_binding' in query:
            options['channel_binding'] = query['channel_binding'][0]
        cfg = {
            'ENGINE': 'django.db.backends.postgresql',
            'NAME': parsed.path.lstrip('/'),
            'USER': parsed.username or '',
            'PASSWORD': parsed.password or '',
            'HOST': parsed.hostname or 'localhost',
            'PORT': str(parsed.port or 5432),
            'CONN_MAX_AGE': int(os.environ.get('DB_CONN_MAX_AGE', '60')),
            'CONN_HEALTH_CHECKS': True,
        }
        if options:
            cfg['OPTIONS'] = options
        return cfg
    if scheme == 'sqlite':
        path = parsed.path.lstrip('/') if parsed.path else str(BASE_DIR / 'db.sqlite3')
        return {
            'ENGINE': 'django.db.backends.sqlite3',
            'NAME': path,
        }
    raise ValueError(f'Unsupported DATABASE_URL scheme: {scheme}')


# Application definition
INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'django.contrib.sitemaps',
    # Modular domain apps
    'core.apps.CoreConfig',
    'accounts.apps.AccountsConfig',
    'customers.apps.CustomersConfig',
    'staff.apps.StaffConfig',
    'services.apps.ServicesConfig',
    'portfolio.apps.PortfolioConfig',
    'testimonials.apps.TestimonialsConfig',
    'bookings.apps.BookingsConfig',
    'contact.apps.ContactConfig',
    'dashboard.apps.DashboardConfig',
    # Legacy app kept temporarily for zero-data-loss transition & migration history
    'home.apps.HomeConfig',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'MyDemo.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'core.context_processors.site_context',
            ],
        },
    },
]

WSGI_APPLICATION = 'MyDemo.wsgi.application'
ASGI_APPLICATION = 'MyDemo.asgi.application'

# Password validation
AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

# Internationalization
LANGUAGE_CODE = 'en-us'
TIME_ZONE = os.environ.get('TIME_ZONE', 'Asia/Kolkata')
USE_I18N = True
USE_TZ = True

# Static & Media files
STATIC_URL = '/static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'
STATICFILES_DIRS = [
    BASE_DIR / 'public' / 'static',
]

MEDIA_URL = '/media/'
MEDIA_ROOT = BASE_DIR / 'media'

# File upload limits (5 MB max per image upload by default)
DATA_UPLOAD_MAX_MEMORY_SIZE = 10 * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 5 * 1024 * 1024
MAX_UPLOAD_IMAGE_SIZE_MB = int(os.environ.get('MAX_UPLOAD_IMAGE_SIZE_MB', '5'))
ALLOWED_IMAGE_EXTENSIONS = ('.jpg', '.jpeg', '.png', '.webp')

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# Authentication redirects
LOGIN_URL = 'login'
LOGIN_REDIRECT_URL = 'dashboard:router'
LOGOUT_REDIRECT_URL = 'home'

# Email defaults (overridden by environment variables)
EMAIL_BACKEND = os.environ.get('EMAIL_BACKEND', 'django.core.mail.backends.console.EmailBackend')
EMAIL_HOST = os.environ.get('EMAIL_HOST', '')
EMAIL_PORT = int(os.environ.get('EMAIL_PORT', '587'))
EMAIL_USE_TLS = env_bool('EMAIL_USE_TLS', True)
EMAIL_USE_SSL = env_bool('EMAIL_USE_SSL', False)
EMAIL_HOST_USER = os.environ.get('EMAIL_HOST_USER', '')
EMAIL_HOST_PASSWORD = os.environ.get('EMAIL_HOST_PASSWORD', '')
EMAIL_TIMEOUT = int(os.environ.get('EMAIL_TIMEOUT', '10'))
DEFAULT_FROM_EMAIL = os.environ.get('DEFAULT_FROM_EMAIL', 'no-reply@example.com')
ADMIN_EMAIL = os.environ.get('ADMIN_EMAIL', '')

# Security defaults
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = 'Lax'
CSRF_COOKIE_SAMESITE = 'Lax'
X_FRAME_OPTIONS = 'DENY'
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = 'same-origin'

# Optional business configuration defaults (env-backed; BusinessSettings DB takes precedence)
BUSINESS_DEFAULTS = {
    'business_name': os.environ.get('BUSINESS_NAME', 'Makeup & Mehendi Art'),
    'phone': os.environ.get('BUSINESS_PHONE', ''),
    'email': os.environ.get('BUSINESS_EMAIL', ''),
    'whatsapp_number': os.environ.get('BUSINESS_WHATSAPP', ''),
    'instagram_url': os.environ.get('BUSINESS_INSTAGRAM_URL', ''),
    'address': os.environ.get('BUSINESS_ADDRESS', ''),
    'google_maps_embed_url': os.environ.get('BUSINESS_MAPS_EMBED_URL', ''),
    'google_maps_link': os.environ.get('BUSINESS_MAPS_LINK', ''),
}

# Logging
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'standard': {
            'format': '[{asctime}] {levelname} {name}: {message}',
            'style': '{',
        },
    },
    'handlers': {
        'console': {
            'class': 'logging.StreamHandler',
            'formatter': 'standard',
        },
    },
    'root': {
        'handlers': ['console'],
        'level': os.environ.get('DJANGO_LOG_LEVEL', 'INFO'),
    },
}
