# Project Audit — Makeup & Mehendi Art

**Audit Date:** 2026-12-24  
**Repository Root:** `Demo/MyDemo/` (`https://github.com/Jaydeep-Patidar/Makeup-Mehendi-Art.git`)  
**Workspace Root:** `e:\Zindgi\ProjectOne\`  
**Active Branch at Audit:** `main` (`e7ae005`) -> Branched safely to `production-upgrade` (no changes to `main`)  
**Backups Created:**
- Full filesystem copy: `backups/MyDemo_pre_audit_2026-12-24/` (excludes `__pycache__`)
- Consistent SQLite snapshot: `backups/db_pre_audit_2026-12-24.sqlite3`

> **Strict Audit Notice:** No source files were deleted and no database rows or migrations were modified during Stage 1.

---

## 1. Repository Layout & Environment

| Item | Details |
|---|---|
| Django Project Root | `Demo/MyDemo/` (`manage.py`, `MyDemo/`, `home/`, `accounts/`, `media/`, `public/static/`, `db.sqlite3`) |
| Virtual Environment | `Demo/env/` — Python 3.13.2, Django 5.2, Pillow 11.2.1, asgiref 3.8.1, sqlparse 0.5.3, tzdata 2025.2 |
| System Python | Python 3.13.2, Django 4.2.7 (version mismatch if `Demo/env` is not activated) |
| `Demo/MyDemo/requirements.txt` | Untracked file pinning `Django==5.2`, `pillow==11.2.1` (README claims Django 5.1.3) |
| `Demo/requirements.txt.txt` | Empty (0-byte) stray file outside the Git repository |
| Workspace Root Clutter | Loose images, `bg video.mp4` (9 MB), `fullcalendar-6.1.15.zip`, and two extracted FullCalendar gist folders/zips — all outside `Demo/MyDemo/` |
| `.gitignore` | **Missing** — `__pycache__/*.pyc` and `db.sqlite3` are tracked directly in Git |

### Git Status (Before Branching)
- **Branch:** `main` at `e7ae005` (`Merge branch 'main' of https://github.com/Jaydeep-Patidar/Makeup-Mehendi-Art`)
- **Remote:** `origin` -> `https://github.com/Jaydeep-Patidar/Makeup-Mehendi-Art.git`
- **Modified (uncommitted):**
  - `MyDemo/settings.py` (contains hardcoded Mailtrap credentials)
  - `db.sqlite3` (newer data than HEAD: 5 users, 7 bookings, 8 contact submissions)
  - `home/templates/booking_confirmation.html` (added `Go Back` link)
  - `MyDemo/__pycache__/settings.cpython-312.pyc`
- **Untracked:**
  - `README.md`
  - `requirements.txt`
  - All `*.cpython-313.pyc` files across `MyDemo/`, `accounts/`, `home/`

---

## 2. Existing Features Inventory

| Feature | Implementation | Status |
|---|---|---|
| Landing Splash Page | `/` -> `home.views.home_demo` -> `index.html` (full-screen video hero) | Works (typo `plays-inline`, `<title>Document</title>`, 8.3 MB video, relative link `href="home"`) |
| Homepage | `/home/` -> `home.views.home_view` -> `home.html` (top 3 services, 6 `Portfolio` items, 3 testimonials) | **Broken UX:** gated behind `@login_required` |
| Services Page | `/services/` -> `home.views.service_list` -> `services.html` | **Broken UX:** gated behind `@login_required`; no pricing/duration/book CTA |
| Portfolio Page | `/portfolio/` -> `home.views.portfolio` -> `portfolio.html` (JS category filter) | **Broken UX:** gated behind `@login_required`; uses separate `PortfolioItem` model |
| Booking Form | `/booking/` -> `home.views.booking_page` -> `BookingForm` | **Broken / Unsafe:** gated behind `@login_required`, no overlap/past-date validation, no staff/slot/status/user link, unguarded SMTP crash |
| Calendar Data API | `/booking/data/` -> `home.views.booking_data` | **Privacy Leak:** exposes `f"{service.title} - {booking.name}"` to any authenticated user; no UI renders it |
| Contact Form | `/contact/` -> `home.views.contact_view` | **Broken / Unsafe:** gated behind `@login_required`, raw `request.POST.get()`, unguarded `send_mail()` with invalid `from_email` |
| Auth (Login/Register/Logout) | `/accounts/login/`, `/accounts/register/`, `/accounts/logout/` | **Incomplete / Insecure:** bypasses forms & password validators, GET logout, messages never displayed, stores email in `username` leaving `email` empty |
| Django Admin | `/admin/` with `Service`, `Portfolio`, `PortfolioItem`, `Testimonial`, `Booking`, `ContactSubmission` | Basic registration only; no roles/groups, no booking workflow |

---

## 3. Critical Bugs, Broken Functionality & Security Issues

### A. Critical Security Findings
1. **Hardcoded Credentials (Uncommitted in `MyDemo/settings.py`):**
   - `EMAIL_HOST_USER = '<redacted Mailtrap username>'`
   - `EMAIL_HOST_PASSWORD = '<redacted Mailtrap password>'`
   - Must be moved to environment variables and rotated immediately.
2. **Hardcoded `SECRET_KEY` & Insecure Defaults:**
   - `django-insecure-...` committed in `MyDemo/settings.py`.
   - `DEBUG = True`, `ALLOWED_HOSTS = []`.
   - No HTTPS/HSTS/secure cookie settings (`SESSION_COOKIE_SECURE`, `CSRF_COOKIE_SECURE`, etc.).
3. **Private Customer Data Exposure:**
   - `/booking/data/` returns customer names alongside services to **any** authenticated user.
4. **No Role-Based Access Control:**
   - Zero `auth_group` records; no Customer, Staff, or Admin separation; no custom dashboards.
5. **Authentication Flaws (`accounts/views.py`):**
   - Uses raw `request.POST['...']` (crashes with `MultiValueDictKeyError` on missing fields).
   - Bypasses `AUTH_PASSWORD_VALIDATORS` entirely during registration.
   - `logout_view` accepts HTTP `GET` (CSRF logout vulnerability).
   - Stores email in `User.username` and leaves `User.email` blank (`''`).
6. **File Upload Validation:**
   - No extension/MIME/size validation on uploaded images.
7. **Database & Git Hygiene:**
   - `db.sqlite3` (containing personal emails and phone numbers) is tracked in Git.

### B. Broken Migrations (Critical Data/Schema Finding)
`python manage.py showmigrations` reveals **10 unapplied, conflicting migrations**:
- Applied: `home.0001` through `home.0004`
- **Unapplied & Broken:** `home.0005` through `home.0014`
  - `0005`, `0008`, `0011`, `0013` repeatedly attempt to add `Booking.user` (`ForeignKey` to `User`) with `default=django.utils.timezone.now` (`preserve_default=False`), which is an invalid default for a ForeignKey integer column and will crash when applied.
  - `0006`, `0007`, `0009`, `0010`, `0012`, `0014` repeatedly add/remove `status` and `user`.
  - None of `0005`–`0014` match the current `home/models.py` (which has neither `status` nor `user`).
- **Safe Resolution Required:** See `docs/IMPLEMENTATION_PLAN.md` and Approval Items below.

### C. Broken Email & Booking Logic
- `home/views.py` `booking_page`: `send_mail()` is not wrapped in error handling — any SMTP failure crashes the response with HTTP 500 **after** saving the booking.
- `MyDemo/settings.py`: `ADMIN_EMAIL = 'jaydeeppatidarj@mail.com'` (typo: `@mail.com` instead of `@gmail.com` or env var).
- `home/views.py` `contact_view`: uses `from_email=settings.EMAIL_HOST_USER` (a Mailtrap hex username, not an email address) and `recipient_list=[settings.EMAIL_HOST_USER]`.
- Real double-booking already exists in `db.sqlite3`: bookings `#13` and `#14` (`sonika patidar jay`, `2025-02-03 13:36:59`, service `8`) are exact duplicates; `#12` is on the same date/time/service.
- No past-date validation, no service duration, no end time, no staff assignment, no booking status, no booking reference, no transaction/locking.

### D. HTML / CSS / JS / Template Bugs
- **Invalid Nested HTML:** `navbar.html` and `footer.html` each declare `<!DOCTYPE html><html><head><body>...` and are `{% include %}`d inside full HTML documents.
- **Broken Footer Link:** `href="gmailto:jaydeeppatidarj@gmail.com"` (should be `mailto:`) and displayed text `jaydeeppatidarj.com`.
- **Silent Auth Feedback:** `messages.error()` / `messages.success()` are never rendered in any template.
- **Missing Viewport / Layout Chrome:** `booking_page.html` and `booking_confirmation.html` lack `<meta name="viewport">`; `booking_confirmation.html` and `contact_success.html` omit navbar & footer.
- **Duplicate/Invalid CSS:**
  - `navbar.css`: duplicate `.navbar` block, invalid `margin-right: left;`.
  - `booking.css`: invalid `margin: 0 ,auto;`.
  - `home.css`: `.hero { padding: 180px 150px; }` overflows on mobile.
  - `index.html`: `plays-inline` (should be `playsinline`), relative `href="home"`, `<title>Document</title>`.
- **Misspelled / Fragile JS:**
  - `public/static/protfolio.js` (typo, should be `portfolio.js`).
  - `public/static/navbar.js`: no null checks on DOM queries.
- **Duplicated Settings Code:** `MyDemo/settings.py` lines 135–138 re-import `os`/`Path` and redefine `BASE_DIR`, plus lines 120–133 and 164–173 are commented-out blocks.
- **Test Coverage:** `home/tests.py` and `accounts/tests.py` are empty stubs (0 tests).

### E. Django Checks Baseline
- `Demo/env/Scripts/python.exe Demo/MyDemo/manage.py check`: `0 issues (0 silenced)`
- `makemigrations --check --dry-run`: `No changes detected` (against current `home/models.py`, though `0005`–`0014` remain unapplied)

---

## 4. Unused Files, Dead Code & Duplicate Inventory

### Unused / Dead Code
| File / Region | Issue | Proposed Action |
|---|---|---|
| `accounts/forms.py` | `RegisterForm` and `LoginForm` are defined but never imported or used | Replace with clean RBAC-aware forms in Stage 3 |
| `accounts/views.py` lines 47–101 | Commented-out alternate views | Remove during Stage 3 rewrite |
| `home/templates/home.html` lines 15–23 | Commented-out placeholder divs | Remove during Stage 4 redesign |
| `public/static/services.js` | Never referenced by any template; only calls `alert()` | Delete after approval |
| `MyDemo/settings.py` lines 120–133, 164–173 | Commented-out static/email blocks + duplicate imports | Clean up in Stage 7 / Stage 2 |
| `home/migrations/0005`–`0014` | Unapplied, broken, ping-pong add/remove migrations | See Approval Table below |
| `home/models.py` `Portfolio` vs `PortfolioItem` | Duplicate portfolio concept (3 rows in `Portfolio`, 24 rows in `PortfolioItem`) | Consolidate via data migration (preserve all 27 rows/images) |

### Duplicate / Orphaned Media Files (1.88 MB total, 35 files on disk)
- **Referenced in DB:** 33 files — **0 missing on disk**
- **Orphaned on disk (not referenced by any DB row):**
  - `media/portfolio/2235d35fe1852a9e716d667df6af8082.jpg` (212,090 bytes)
  - `media/portfolio/bridal-makeup-aliganj-lucknow_ukeIAY8.jpg` (133,593 bytes — exact SHA-256 duplicate of `bridal-makeup-aliganj-lucknow.jpg`)
- **Byte-identical duplicates (SHA-256):**
  - `portfolio/bridal-makeup-aliganj-lucknow.jpg` == `portfolio/bridal-makeup-aliganj-lucknow_ukeIAY8.jpg` (`d5ab14f2085c`)
  - `portfolio/download_7.jpeg` == `testimonials/download_7.jpeg` (`e2617c21ffdb`, both referenced)
  - `portfolio/images_12.jpeg` == `testimonials/images_12.jpeg` (`1ee67da4ea90`, both referenced)
  - `portfolio/_makeup_and_mehadi_portfolio_2.jpg` == `portfolio/_makeup_and_mehadi_portfolio_2_FTko1ND.jpg` (`ff49b9f3d290`, both referenced)

### Stray Files Outside Git Repo (`e:\Zindgi\ProjectOne\`)
- `Demo/requirements.txt.txt` (0 bytes)
- `fullcalendar-6.1.15.zip`, `3f22d12e2f...` (+ zip), `945cb49482...` (+ zip)
- Loose downloaded images and `bg video.mp4` (9 MB) — kept untouched unless user approves cleanup

---

## 5. Existing Database Contents Summary (Read-Only Snapshot)

| Table | Row Count | Notes |
|---|---|---|
| `auth_user` | 5 | 3 superusers (`jay`, `jaydeep`, `govind`); 2 customers (`rishitapatidar@gmail.com`, `jaydeeppatidarjp@gmail.com` — blank `email` column, email in `username`) |
| `auth_group` | 0 | No groups configured |
| `home_service` | 4 | IDs 6–9 (`Personal Makeup`, `Professional Makeup`, `Specialized Makeup`, `Grooming`) — no price/duration columns |
| `home_portfolio` | 3 | IDs 4–6 (`Bridal Elegance`, `Festive Glam`, `Party Perfection`) |
| `home_portfolioitem` | 24 | IDs 1–24 (`mehendi`: 8, `makeup`: 6, `bridal`: 5, `party`: 5). **Note:** items #2, #4, #5, #6 are titled as makeup/party/bridal looks but tagged `mehendi`. |
| `home_testimonial` | 2 | IDs 4–5 (`Aadhya`, `Aadhvita`) |
| `home_booking` | 7 | IDs 10–16 (all past dates relative to 2026-12-24; **#12–14 overlap** on `2025-02-03 13:36:59`, service 8) |
| `home_contactsubmission` | 8 | IDs 1–8 |
| `django_migrations` | 22 | `home` applied through `0004_contactsubmission` only |

---

## 6. Proposed Destructive / Cleanup Actions Requiring Approval

Before Stage 2/3 proceeds, please approve or reject each item:

1. **Unapplied Broken Migrations (`home/migrations/0005`–`0014`):**
   - Since none of `0005`–`0014` are applied in `django_migrations`, remove those 10 broken files and replace with clean, forward-only migrations starting from `0005`.
   - *Risk:* None to existing DB (never applied). Backed up in `backups/`.
2. **Rename `public/static/protfolio.js` -> `portfolio.js` (or replace in redesigned static tree):**
   - Update template references accordingly.
3. **Remove `public/static/services.js`:**
   - Unused anywhere; only triggers browser `alert()`.
4. **Delete orphaned duplicate media file `media/portfolio/bridal-makeup-aliganj-lucknow_ukeIAY8.jpg`:**
   - Unreferenced in DB and byte-identical to `bridal-makeup-aliganj-lucknow.jpg`. (Keep `2235d35fe1852a9e716d667df6af8082.jpg` or confirm removal.)
5. **Untrack `__pycache__/*.pyc` and `db.sqlite3` from Git index** (`git rm --cached`) and add a proper `.gitignore`:
   - Keeps local files intact on disk while stopping future secret/DB/bytecode leaks.
6. **Hardcoded Mailtrap credentials in `MyDemo/settings.py`:**
   - Move to `.env` / environment variables; user should rotate Mailtrap credentials.
7. **Consolidate `home.Portfolio` (3 rows) into `portfolio.PortfolioItem` (24 rows -> 27 rows):**
   - Preserve all rows and images via data migration, then deprecate the duplicate `home.Portfolio` table (or retain temporarily as read-only archive until verified).
8. **Stray workspace files outside `Demo/MyDemo/`** (`Demo/requirements.txt.txt`, FullCalendar zips, loose images, `bg video.mp4`):
   - Leave untouched by default unless you want them archived or deleted.
9. **Note on existing `home_portfolioitem` categories (#2, #4, #5, #6) & existing duplicate bookings (#12–#14):**
   - Will be preserved untouched during migration unless you explicitly request recategorization or cleanup.
