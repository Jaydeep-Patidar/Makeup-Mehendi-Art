# Deployment Guide — Makeup & Mehendi Art

> **Do not deploy without explicit business approval and rotated production credentials.**

## 1. Prerequisites
- Python 3.12+ (tested on Python 3.13.2)
- PostgreSQL 14+ (recommended for production concurrency with row-level `SELECT ... FOR UPDATE`)
- Persistent volume or S3-compatible object storage for `MEDIA_ROOT` (`/media/`)
- HTTPS termination via reverse proxy (Nginx, Caddy, Render, Railway, etc.)

## 2. Environment Variables
Copy `.env.example` to `.env` (never commit `.env`) and configure:

| Variable | Required | Purpose |
|---|---|---|
| `DJANGO_SETTINGS_MODULE` | Yes | Set to `MyDemo.settings.prod` |
| `SECRET_KEY` | Yes | Strong random 50+ char key |
| `ALLOWED_HOSTS` | Yes | Comma-separated hostnames (e.g., `yourdomain.com,www.yourdomain.com`) |
| `CSRF_TRUSTED_ORIGINS` | Yes | HTTPS origins (e.g., `https://yourdomain.com`) |
| `DATABASE_URL` | Yes | `postgresql://user:pass@host:5432/dbname` (or `DB_NAME`/`DB_USER`/`DB_PASSWORD`/`DB_HOST`/`DB_PORT`) |
| `EMAIL_BACKEND` | Yes | `django.core.mail.backends.smtp.EmailBackend` |
| `EMAIL_HOST` / `EMAIL_PORT` / `EMAIL_HOST_USER` / `EMAIL_HOST_PASSWORD` | Yes | SMTP provider credentials |
| `DEFAULT_FROM_EMAIL` / `ADMIN_EMAIL` | Yes | Verified sender and studio alert email |
| `TIME_ZONE` | Optional | Default `Asia/Kolkata` |
| `SECURE_SSL_REDIRECT` | Optional | Default `True` |

Generate a secure `SECRET_KEY`:
```bash
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

## 3. Install & Prepare
```bash
pip install -r requirements.txt
export DJANGO_SETTINGS_MODULE=MyDemo.settings.prod
python manage.py check --deploy
python manage.py migrate --noinput
python manage.py seed_roles
python manage.py collectstatic --noinput
```

## 4. Run With Gunicorn
```bash
gunicorn MyDemo.wsgi:application --config gunicorn.conf.py
```

## 5. Health Check
Configure your load balancer / uptime monitor to poll:
- `GET /health/` -> returns HTTP `200` `{"status": "ok", "database": "connected"}` (or HTTP `503` if DB is unreachable).

## 6. Persistent Media Storage
Uploaded images live under `MEDIA_ROOT` (`media/`). Mount a persistent disk at `media/` or configure `django-storages` with S3/R2 in `MyDemo/settings/prod.py`. Serve `/media/` securely with `X-Content-Type-Options: nosniff`.

## 7. Database Backups & Restore
**PostgreSQL daily backup:**
```bash
pg_dump "$DATABASE_URL" -Fc -f backup_$(date +%Y%m%d).dump
```
**Restore:**
```bash
pg_restore --clean --if-exists -d "$DATABASE_URL" backup_YYYYMMDD.dump
```
**Media backup:**
```bash
tar -czf media_backup_$(date +%Y%m%d).tar.gz media/
```

## 8. Post-Deploy Verification Checklist
1. Visit `/`, `/about/`, `/services/`, `/portfolio/`, `/booking/`, `/contact/` (no login required).
2. Verify HTTPS redirect, HSTS header, and secure cookie flags.
3. Verify `/health/` returns `200`.
4. Confirm `/booking/availability/` contains no PII.
5. Verify Customer, Staff, and Admin dashboards enforce RBAC.
6. Test email delivery for a booking request and contact enquiry.
7. Update Business Settings (phone, WhatsApp number, Instagram URL, Google Maps link) from `/dashboard/admin/settings/`.
