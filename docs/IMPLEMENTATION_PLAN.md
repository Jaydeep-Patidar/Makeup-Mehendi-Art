# Implementation Plan — Makeup & Mehendi Art Production Platform

**Branch:** `production-upgrade` (never modify `main` directly)  
**Architecture:** Modular Django Monolith (Django 5.2, built-in `auth.User` + Groups/Permissions, server-rendered HTML/CSS/JS, PostgreSQL in production, SQLite for local development)

---

## Stage-by-Stage Roadmap

### Stage 1: Audit & Backup ✅ (Current Stage — Awaiting Approval)
- Inspect entire repository, all Python/HTML/CSS/JS files, all migrations, SQLite DB (read-only), media cross-reference, and Git status.
- Create filesystem backup (`backups/MyDemo_pre_audit_2026-12-24/`) and SQLite backup (`backups/db_pre_audit_2026-12-24.sqlite3`).
- Create `production-upgrade` branch leaving `main` untouched.
- Produce `docs/PROJECT_AUDIT.md`, `docs/IMPLEMENTATION_PLAN.md`, `docs/DATABASE_DESIGN.md`.
- **Gate:** User reviews audit findings and approves proposed destructive/cleanup actions.

### Stage 2: Architecture & Database Planning
- Refactor `MyDemo/settings.py` into environment-based split settings:
  - `MyDemo/settings/base.py`
  - `MyDemo/settings/dev.py`
  - `MyDemo/settings/prod.py`
  - Add `.env.example` and `.gitignore` (stop tracking `*.pyc` and `db.sqlite3`).
- Create modular Django apps:
  - `core` (business settings, hours, holidays, time slots, notifications, SEO, sitemap, robots.txt, health check, error pages, shared template tags/context processors)
  - `accounts` (auth, registration, login, POST-only logout, password reset, role helpers, Group/Permission seeding command)
  - `services` (`Service`, `ServiceImage`)
  - `portfolio` (`PortfolioItem`, gallery filtering, pagination)
  - `testimonials` (`Testimonial`)
  - `customers` (`CustomerProfile`)
  - `staff` (`StaffProfile`, availability/schedule)
  - `bookings` (`Booking`, booking engine, locking/concurrency, reference generator)
  - `contact` (`ContactSubmission`)
  - `dashboard` (customer, staff, and admin portals + reports)
- **Migration Strategy (Zero Data Loss):**
  - Keep existing `home` app migrations `0001`–`0004` intact so existing `django_migrations` history stays valid.
  - Remove unapplied broken `home/migrations/0005`–`0014` (pending user approval).
  - Add new app models cleanly, run data migration scripts to copy:
    - `home.Service` (4 rows) -> `services.Service`
    - `home.PortfolioItem` (24 rows) + `home.Portfolio` (3 rows) -> `portfolio.PortfolioItem`
    - `home.Testimonial` (2 rows) -> `testimonials.Testimonial`
    - `home.Booking` (7 rows) -> `bookings.Booking` (assigned `booking_reference`, default `end_time`, `status='Completed'` or `'Pending'` per approval, linked to matching `User` by email if found)
    - `home.ContactSubmission` (8 rows) -> `contact.ContactSubmission`
    - Existing `auth_user` (5 rows) -> backfill `email` from `username` where `username` contains `@` and `email` is blank (in data migration), assign Django Groups (`Customer` / `Admin`), create `CustomerProfile` / `StaffProfile` rows.
  - Keep `home` legacy tables until verification passes, then drop only after explicit confirmation (or keep thin URL redirects if needed).
- Create management command `seed_roles` (idempotent) to initialize `Customer`, `Staff`, and `Admin` Django Groups and model/custom permissions.

### Stage 3: Role-Based Authentication & Permissions
- Keep built-in `django.contrib.auth.models.User`.
- Implement clean `RegisterForm`, `LoginForm`, `ProfileForm` using Django password validators and proper `email` storage (case-insensitive email lookup so existing users logging in by email or username continue to work).
- Enforce POST-only logout with CSRF token.
- Implement permission mixins & decorators (`customers`, `staff`, `admin`) backed by Django Groups & Permissions (never frontend-only checks).
- Display Django messages (`success`, `error`, `warning`, `info`) via reusable toast/alert partial.
- Role-aware post-login redirect:
  - Admin/superuser -> `/dashboard/admin/`
  - Staff -> `/dashboard/staff/`
  - Customer -> `/dashboard/customer/`
- Write automated auth & RBAC tests.

### Stage 4: Public Website UI Redesign
- Build luxury bridal beauty studio design system (`base.html`, `partials/navbar.html`, `partials/footer.html`, `partials/messages.html`, `static/css/design-system.css`):
  - Palette: Ivory (`#FAF7F2`), Cream (`#F3ECE1`), Blush Pink (`#EED8D4`), Rose Gold (`#B76E79`), Deep Brown (`#3B2621`).
  - Typography: Elegant serif display font (`Cormorant Garamond` / `Playfair Display` with safe fallbacks) + clean sans body (`Inter` / `DM Sans` with safe fallbacks).
  - Mobile-first responsive CSS, subtle transitions, accessible labels/focus/contrast.
- Redesign **public (login-free)** pages:
  - Homepage (hero, story preview, featured services, curated portfolio, testimonials, WhatsApp/booking CTA)
  - About
  - Services (list + detail view with images, pricing, duration, Book CTA)
  - Portfolio (category filters, lightbox modal, lazy loading, pagination)
  - Contact (validated form, configurable business details, Google Maps embed, WhatsApp link, Instagram link)
  - Login & Registration (clean, accessible, inline errors)
  - Privacy Policy & Terms and Conditions
- Remove invalid nested HTML, broken links, unused JS, and mobile overflow issues.
- Add SEO titles/meta descriptions, Open Graph tags, XML sitemap, `robots.txt`, and custom `403`/`404`/`500` error pages.

### Stage 5: Booking Engine & Business Functionality
- Build service-layer booking engine (`bookings/services.py`):
  - Real availability calculation from `BusinessHours`, `BusinessHoliday`, `StaffProfile` schedules, `Service.duration_minutes`, configurable slot interval (`TimeSlot` / `BusinessSettings`), and active `Booking` rows (`Pending`, `Confirmed`).
  - Past-date & closed-day & holiday rejection.
  - Overlap prevention inside `transaction.atomic()`:
    - On PostgreSQL: `SELECT ... FOR UPDATE` on the assigned `StaffProfile` row (+ exclusion/check logic).
    - On SQLite: serialized atomic transaction with `select_for_update()` fallback and strict overlap check before insert, returning clean validation error on conflict.
  - Unique booking reference (`MMA-YYYYMMDD-XXXX`).
  - Automatic `end_time = start_time + service.duration_minutes`.
  - Configurable cancellation window/rules.
  - Public availability API returning **only** slot times/availability booleans — **zero** customer PII (no names, emails, phones).
- Business integrations (all driven by `BusinessSettings` / env vars, no invented credentials):
  - Email notifications (`core/notifications.py`): customer confirmation, admin notification, status change updates, contact enquiry alerts — wrapped in safe `try/except` with logging so SMTP failure never breaks booking/contact flow.
  - In-app `Notification` records created in DB regardless of email result.
  - WhatsApp enquiry link (`wa.me/<configured_number>`), Instagram link, Google Maps embed.

### Stage 6: Customer, Staff & Admin Dashboards
- **Customer Dashboard (`/dashboard/customer/`):**
  - Overview, My Bookings (filterable, paginated), Booking Details, Cancel eligible booking, Profile management, Notifications (mark read).
- **Staff Dashboard (`/dashboard/staff/`):**
  - Overview, Assigned Appointments, Appointment Details (necessary customer contact info only), Update permitted statuses (`Confirmed`, `Completed`), Manage personal schedule/availability.
  - Strict backend enforcement: cannot view unassigned bookings, other staff, business reports, or admin settings.
- **Admin Dashboard (`/dashboard/admin/`):**
  - Business Overview (KPI cards: bookings by status, revenue estimate from service prices, upcoming appointments, unread enquiries)
  - Booking Management (approve/confirm, reject, assign staff, cancel, complete)
  - Interactive Calendar (private admin/staff feed vs anonymized public availability)
  - Customer Management
  - Staff Management
  - Service & `ServiceImage` Management
  - Portfolio Management
  - Testimonial Management
  - Contact Enquiries Management (read/respond status)
  - Business Hours, Holidays & Settings Management
  - Reports (CSV export, date-range booking & service breakdown)
- Zero fake links, zero dead buttons.

### Stage 7: Security, Testing & Optimization
- Security hardening audit: CSRF, XSS escaping, secure cookies, HSTS/SSL redirect in prod, secure image upload validation (extension, Pillow verification, size limit), rate/spam guards (honeypot on contact/booking), no hardcoded secrets, safe error messages.
- Query optimization (`select_related`, `prefetch_related`, indexes, pagination).
- Image lazy loading & explicit dimensions.
- Comprehensive automated test suite covering all 15 required test areas:
  1. Authentication (register, login, logout POST-only, password validation, legacy email-in-username login)
  2. Customer permissions
  3. Staff permissions
  4. Admin permissions
  5. Service management
  6. Portfolio & filtering/pagination
  7. Booking creation
  8. Booking availability calculation (hours, holidays, duration, past dates)
  9. Overlapping booking rejection
  10. Concurrent booking protection (threaded test)
  11. Booking cancellation rules
  12. Contact submission validation
  13. Email failure graceful handling
  14. Unauthorized access (403/redirect enforcement)
  15. Data privacy (no PII in public API / calendar endpoint)
- Run verification suite:
  - `python manage.py check`
  - `python manage.py makemigrations --check --dry-run`
  - `python manage.py migrate`
  - `python manage.py test`
  - `python manage.py collectstatic --noinput`
- Browser-based functional and responsive testing (desktop + mobile viewports).

### Stage 8: Deployment Preparation
- Production configuration: PostgreSQL (`psycopg`), Gunicorn, WhiteNoise static files, persistent media storage guidance, `.env.example`.
- Deployment artifacts: `Procfile` / `gunicorn.conf.py`, optional `Dockerfile`, `docs/DEPLOYMENT.md`, backup/restore scripts, `/health/` endpoint.
- Final `README.md` update and comprehensive implementation report (changed files, deleted files, migrations, test results, security improvements, limitations).
- Do NOT deploy without explicit user approval.

---

## Key Architectural Decisions & Assumptions
1. **Keep built-in `auth.User`:** Preserves existing 5 users and Django migration graph cleanly.
2. **Preserve `home` migrations `0001`–`0004`:** Avoids resetting `django_migrations` or recreating `db.sqlite3`.
3. **No mandatory payment gateway:** Booking confirmation works without online payments; `Service.price` is informational/reporting unless requested later.
4. **No invented business details:** Existing Indore address/phone/email from templates are seeded into `BusinessSettings` only as editable defaults or left configurable via env/admin — pending user confirmation.
