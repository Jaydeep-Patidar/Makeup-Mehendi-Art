# Cleanup Report — Deleted & Untracked Files

**Branch:** `production-upgrade`  
**Backup Location:** `backups/MyDemo_pre_audit_2026-12-24/` & `backups/db_pre_audit_2026-12-24.sqlite3`

All deletions below were verified to have zero active references in the upgraded platform. No database records, users, or applied migrations (`home.0001`–`0004`) were deleted.

## 1. Broken Unapplied Migrations Removed
- `home/migrations/0005_booking_status_booking_user.py` through `0014_remove_booking_status_remove_booking_user.py` (10 files)
  - **Reason:** Never applied in `django_migrations`; contained invalid `default=django.utils.timezone.now` on a `ForeignKey` field and conflicting add/remove ping-pong operations.

## 2. Replaced / Monolithic Settings
- `MyDemo/settings.py`
  - **Reason:** Replaced by environment-based split settings package `MyDemo/settings/{base,dev,prod}.py` (removing hardcoded `SECRET_KEY` and Mailtrap SMTP credentials).

## 3. Duplicate Media File Removed
- `media/portfolio/bridal-makeup-aliganj-lucknow_ukeIAY8.jpg`
  - **Reason:** Unreferenced in database and byte-identical (SHA-256 `d5ab14f2085c`) to `media/portfolio/bridal-makeup-aliganj-lucknow.jpg`. All 34 remaining studio media files preserved.

## 4. Unused Legacy Static Assets Removed
- `public/static/services.js` — never loaded; only triggered `alert()`.
- `public/static/protfolio.js` — misspelled legacy portfolio script (renamed to `portfolio.js`, then superseded by `public/static/js/app.js`).
- `public/static/booking.css`, `contact.css`, `footer.css`, `home.css`, `login_register.css`, `navbar.css`, `navbar.js`, `portfolio.css`, `portfolio.js`, `services.css`, `style.css`
  - **Reason:** Unreferenced after redesign; replaced by `public/static/css/design-system.css` and `public/static/js/app.js`. (`public/static/video.mp4` preserved as hero fallback.)

## 5. Superseded Legacy Templates Removed
- `home/templates/` (`index.html`, `home.html`, `navbar.html`, `footer.html`, `services.html`, `portfolio.html`, `booking_page.html`, `booking_confirmation.html`, `contact.html`, `contact_success.html`)
- `accounts/templates/login_register.html`
  - **Reason:** Contained invalid nested HTML documents and broken links; replaced by reusable templates under `templates/`.

## 6. Untracked from Git Index (Kept Locally on Disk)
- `db.sqlite3` (tracked via `.gitignore` exclusion to prevent committing PII/data)
- 34 cached bytecode files (`**/__pycache__/*.pyc`)

## 7. Preserved Intentionally
- `home/models.py`, `home/apps.py`, `home/admin.py`, `home/migrations/0001`–`0004` — preserved so historical `django_migrations` and `bookings.0002_migrate_legacy_data` run cleanly on both existing and fresh databases.
- `backups/` outside `Demo/MyDemo/` — preserved as pre-upgrade rollback snapshot.
