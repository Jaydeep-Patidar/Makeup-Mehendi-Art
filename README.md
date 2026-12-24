# Makeup & Mehendi Art — Production-Grade Django Platform

A modular Django 5.2 business platform for a luxury bridal Makeup & Mehendi studio, engineered with role-based access control, concurrency-safe appointment booking, live slot availability, business dashboards, and production security defaults.

## Key Capabilities

- **Public Studio Website (login-free):** Luxury bridal design (Ivory, Cream, Blush Pink, Rose Gold, Deep Brown) covering Homepage, About, Services (list + detail), Portfolio (filters, lightbox, pagination), Booking, Contact, Privacy Policy, and Terms.
- **Role-Based Access Control (Django Groups & Permissions):**
  - **Customer:** Register, login, book appointments, view personal history, cancel eligible bookings, manage profile & notifications.
  - **Staff / Artist:** View assigned appointments only, update permitted booking statuses (`Pending -> Confirmed -> Completed`), manage personal weekly schedule.
  - **Admin / Owner:** Full business overview, booking approval/rejection/assignment, private calendar, customer & staff management, services/portfolio/testimonial CRUD, contact enquiries, business hours/holidays/settings, and CSV reports.
- **Booking Engine (`bookings/services.py`):**
  - Real-time availability computed from `BusinessHours`, `BusinessHoliday` (exact & recurring yearly), `StaffAvailability`, `Service.duration_minutes`, configurable `TimeSlot` / interval, and existing active bookings.
  - Past-date, closed-day, holiday, and max-advance rejection.
  - Overlap prevention & concurrent booking protection (`SELECT ... FOR UPDATE` on PostgreSQL; atomic serialized locking on SQLite).
  - Public availability API (`/booking/availability/`) returns **only** anonymized slot availability — zero customer PII.
- **Safe Business Integrations:** Graceful email failure handling (`send_safe_email`), in-app notifications, configurable WhatsApp enquiry link, Instagram profile, and Google Maps embed.
- **SEO & Performance:** Meta/Open Graph tags, XML sitemap (`/sitemap.xml`), `robots.txt`, pagination, lazy-loaded images, `select_related`/`prefetch_related`, custom `403`/`404`/`500` pages, and `/health/` check.

## Architecture

```
Demo/MyDemo/
├── MyDemo/
│   ├── settings/ (base.py, dev.py, prod.py)
│   ├── urls.py, wsgi.py, asgi.py
├── accounts/      # Auth, RBAC permissions/mixins, seed_roles command
├── core/          # BusinessSettings, Hours, Holidays, TimeSlot, Notification, SEO, health
├── customers/     # CustomerProfile
├── staff/         # StaffProfile, StaffAvailability
├── services/      # Service, ServiceImage
├── portfolio/     # PortfolioItem (consolidated gallery)
├── testimonials/  # Testimonial
├── bookings/      # Booking, concurrency-safe booking engine, availability API
├── contact/       # ContactSubmission + honeypot spam protection
├── dashboard/     # Customer, Staff, and Admin portals + CSV reports
├── templates/     # Reusable base layout, partials, errors, public & dashboard pages
├── public/static/ # Design system CSS & JS
├── tests/         # Automated test suite (16 tests)
└── docs/          # Audit, plan, database design, deployment guide
```

## Local Development Setup

```bash
cd Demo/MyDemo
# Activate virtualenv (e.g., ..\env\Scripts\activate on Windows)
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_roles
python manage.py runserver
```

Default dev settings use `MyDemo.settings.dev` (SQLite + console email backend). Copy `.env.example` to `.env` for custom SMTP or database settings.

## Running Checks & Tests

```bash
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py migrate
python manage.py test tests
python manage.py collectstatic --noinput
```

## Documentation

- [docs/PROJECT_AUDIT.md](docs/PROJECT_AUDIT.md)
- [docs/IMPLEMENTATION_PLAN.md](docs/IMPLEMENTATION_PLAN.md)
- [docs/DATABASE_DESIGN.md](docs/DATABASE_DESIGN.md)
- [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md)
