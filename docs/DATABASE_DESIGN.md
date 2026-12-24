# Database Design — Makeup & Mehendi Art

**Engine:** SQLite (local development) / PostgreSQL (production)  
**User Model:** Built-in `django.contrib.auth.models.User` (preserved for migration safety)  
**Roles:** Django `auth.Group` — `Customer`, `Staff`, `Admin`

---

## 1. Entity Relationship Overview

```mermaid
erDiagram
    AUTH_USER ||--o| CUSTOMER_PROFILE : has
    AUTH_USER ||--o| STAFF_PROFILE : has
    AUTH_USER ||--o{ BOOKING : "books (customer)"
    AUTH_USER ||--o{ NOTIFICATION : receives

    STAFF_PROFILE ||--o{ BOOKING : "assigned to"
    STAFF_PROFILE ||--o{ STAFF_AVAILABILITY : defines

    SERVICE ||--o{ SERVICE_IMAGE : has
    SERVICE ||--o{ BOOKING : "booked for"

    BUSINESS_SETTINGS {
        int id PK
        string business_name
        string phone
        string email
        string whatsapp_number
        string instagram_url
        text address
        text google_maps_embed_url
        int slot_interval_minutes
        int min_cancel_hours
        int max_advance_days
    }

    BUSINESS_HOURS {
        int id PK
        int day_of_week UK
        time open_time
        time close_time
        bool is_closed
    }

    BUSINESS_HOLIDAY {
        int id PK
        date date UK
        string reason
        bool is_recurring_yearly
    }

    TIME_SLOT {
        int id PK
        time start_time
        time end_time
        string label
        bool is_active
    }

    PORTFOLIO_ITEM {
        int id PK
        string title
        text description
        string category
        string image
        bool is_featured
        int display_order
        datetime created_at
    }

    TESTIMONIAL {
        int id PK
        string client_name
        text content
        int rating
        string image
        bool is_approved
        bool is_featured
        datetime created_at
    }

    CONTACT_SUBMISSION {
        int id PK
        string name
        string email
        string phone
        string subject
        text message
        string status
        text admin_notes
        datetime submitted_at
    }
```

---

## 2. Detailed Model Specifications

### `customers.CustomerProfile`
| Field | Type | Constraints / Notes |
|---|---|---|
| `user` | `OneToOneField(User)` | `on_delete=CASCADE`, `related_name='customer_profile'` |
| `phone` | `CharField(20)` | blank allowed |
| `address` | `TextField` | blank allowed |
| `preferred_contact` | `CharField(20)` | choices: `email`, `phone`, `whatsapp` |
| `notes` | `TextField` | blank allowed (internal/customer preferences) |
| `created_at` / `updated_at` | `DateTimeField` | `auto_now_add` / `auto_now` |

### `staff.StaffProfile`
| Field | Type | Constraints / Notes |
|---|---|---|
| `user` | `OneToOneField(User)` | `on_delete=CASCADE`, `related_name='staff_profile'` |
| `display_name` | `CharField(100)` | Public-facing artist name |
| `title` | `CharField(100)` | e.g., Senior Bridal Artist, Mehendi Specialist |
| `specialty` | `CharField(50)` | choices: `makeup`, `mehendi`, `bridal`, `both` |
| `bio` | `TextField` | blank allowed |
| `phone` | `CharField(20)` | blank allowed (private to staff/admin) |
| `avatar` | `ImageField` | `upload_to='staff/'`, blank/null |
| `is_accepting_bookings` | `BooleanField` | default `True` |
| `is_active` | `BooleanField` | default `True` |
| `created_at` / `updated_at` | `DateTimeField` | `auto_now_add` / `auto_now` |

### `staff.StaffAvailability`
| Field | Type | Constraints / Notes |
|---|---|---|
| `staff` | `ForeignKey(StaffProfile)` | `on_delete=CASCADE`, `related_name='availabilities'` |
| `day_of_week` | `PositiveSmallIntegerField` | `0` (Monday) – `6` (Sunday) |
| `start_time` | `TimeField` | Working start |
| `end_time` | `TimeField` | Working end (validated `> start_time`) |
| `is_available` | `BooleanField` | default `True` |
| Constraint | `UniqueConstraint(fields=['staff', 'day_of_week'])` | One schedule entry per weekday |

### `services.Service` (Migrated from `home.Service`)
| Field | Type | Constraints / Notes |
|---|---|---|
| `title` | `CharField(120)` | Required |
| `slug` | `SlugField(140)` | Unique, auto-generated |
| `category` | `CharField(30)` | choices: `makeup`, `mehendi`, `bridal`, `party`, `grooming` |
| `short_description` | `CharField(250)` | Card summary |
| `description` | `TextField` | Full description (migrated from `home.Service.description`) |
| `price` | `DecimalField(10, 2)` | Nullable for existing migrated rows until admin sets prices |
| `duration_minutes` | `PositiveIntegerField` | default `60` (used to compute `Booking.end_time`) |
| `image` | `ImageField` | `upload_to='services/'` (preserves existing paths) |
| `is_featured` | `BooleanField` | default `False` |
| `is_active` | `BooleanField` | default `True` |
| `display_order` | `PositiveIntegerField` | default `0` |
| `created_at` / `updated_at` | `DateTimeField` | `auto_now_add` / `auto_now` |

### `services.ServiceImage`
| Field | Type | Constraints / Notes |
|---|---|---|
| `service` | `ForeignKey(Service)` | `on_delete=CASCADE`, `related_name='images'` |
| `image` | `ImageField` | `upload_to='services/gallery/'` |
| `caption` | `CharField(150)` | blank allowed |
| `display_order` | `PositiveIntegerField` | default `0` |

### `portfolio.PortfolioItem` (Consolidates `home.PortfolioItem` + `home.Portfolio`)
| Field | Type | Constraints / Notes |
|---|---|---|
| `title` | `CharField(120)` | Required |
| `description` | `TextField` | blank allowed |
| `category` | `CharField(30)` | choices: `makeup`, `mehendi`, `bridal`, `party` |
| `image` | `ImageField` | `upload_to='portfolio/'` (preserves existing paths) |
| `is_featured` | `BooleanField` | default `False` (migrated `home.Portfolio` rows set `True`) |
| `display_order` | `PositiveIntegerField` | default `0` |
| `created_at` | `DateTimeField` | `auto_now_add` (preserves existing timestamps where present) |

### `testimonials.Testimonial` (Migrated from `home.Testimonial`)
| Field | Type | Constraints / Notes |
|---|---|---|
| `client_name` | `CharField(100)` | Required |
| `content` | `TextField` | Required |
| `rating` | `PositiveSmallIntegerField` | default `5`, validators `1..5` |
| `service_label` | `CharField(100)` | blank allowed (e.g., Bridal Makeup) |
| `image` | `ImageField` | `upload_to='testimonials/'`, blank/null |
| `is_approved` | `BooleanField` | default `True` for existing rows, `False` for public submissions |
| `is_featured` | `BooleanField` | default `False` |
| `created_at` | `DateTimeField` | Preserves existing timestamp |

### `bookings.Booking` (Migrated from `home.Booking`)
| Field | Type | Constraints / Notes |
|---|---|---|
| `booking_reference` | `CharField(24)` | Unique, indexed (`MMA-YYYYMMDD-XXXX`) |
| `customer` | `ForeignKey(User)` | `on_delete=SET_NULL`, nullable (for legacy rows or admin-created walk-ins) |
| `service` | `ForeignKey(Service)` | `on_delete=PROTECT` (never lose booking history if service changes) |
| `assigned_staff` | `ForeignKey(StaffProfile)` | `on_delete=SET_NULL`, nullable |
| `customer_name` | `CharField(100)` | Preserved from legacy `name` |
| `customer_email` | `EmailField` | Preserved from legacy `email` |
| `customer_phone` | `CharField(20)` | Preserved from legacy `phone` |
| `appointment_date` | `DateField` | Indexed |
| `start_time` | `TimeField` | Required |
| `end_time` | `TimeField` | Auto-calculated from `start_time + service.duration_minutes` |
| `status` | `CharField(20)` | Choices: `Pending`, `Confirmed`, `Completed`, `Cancelled`, `Rejected`; indexed; default `Pending` |
| `customer_message` | `TextField` | blank allowed |
| `internal_notes` | `TextField` | blank allowed (staff/admin only) |
| `cancellation_reason` | `TextField` | blank allowed |
| `created_at` / `updated_at` | `DateTimeField` | `auto_now_add` / `auto_now` |

**Indexes & Constraints:**
- Index on `(appointment_date, status)`
- Index on `(assigned_staff, appointment_date, start_time, end_time)`
- Index on `(customer, created_at)`
- Overlap validation in `Booking.clean()` and inside `transaction.atomic()` in `bookings/services.py`:
  - Active blocking statuses: `Pending`, `Confirmed`
  - Overlap condition: `existing.start_time < new_end_time AND existing.end_time > new_start_time`
  - For PostgreSQL concurrency safety: `select_for_update()` on the `StaffProfile` row before checking overlap and inserting; fallback serialized transaction on SQLite.

### `core.BusinessHours`
| Field | Type | Constraints / Notes |
|---|---|---|
| `day_of_week` | `PositiveSmallIntegerField` | Unique (`0`=Mon .. `6`=Sun) |
| `open_time` | `TimeField` | nullable when closed |
| `close_time` | `TimeField` | nullable when closed |
| `is_closed` | `BooleanField` | default `False` |

### `core.BusinessHoliday`
| Field | Type | Constraints / Notes |
|---|---|---|
| `date` | `DateField` | Unique |
| `reason` | `CharField(150)` | Required |
| `is_recurring_yearly` | `BooleanField` | default `False` |

### `core.TimeSlot`
| Field | Type | Constraints / Notes |
|---|---|---|
| `start_time` | `TimeField` | Required |
| `end_time` | `TimeField` | Required |
| `label` | `CharField(60)` | e.g., Morning Slot |
| `is_active` | `BooleanField` | default `True` |

### `contact.ContactSubmission` (Migrated from `home.ContactSubmission`)
| Field | Type | Constraints / Notes |
|---|---|---|
| `name` | `CharField(100)` | Required |
| `email` | `EmailField` | Required |
| `phone` | `CharField(20)` | blank allowed |
| `subject` | `CharField(150)` | blank allowed |
| `message` | `TextField` | Required |
| `status` | `CharField(20)` | choices: `New`, `In Progress`, `Resolved`, `Archived` |
| `admin_notes` | `TextField` | blank allowed |
| `submitted_at` | `DateTimeField` | Preserved timestamp |
| `updated_at` | `DateTimeField` | `auto_now` |

### `core.Notification`
| Field | Type | Constraints / Notes |
|---|---|---|
| `recipient` | `ForeignKey(User)` | `on_delete=CASCADE`, `related_name='notifications'` |
| `title` | `CharField(150)` | Required |
| `message` | `TextField` | Required |
| `notification_type` | `CharField(30)` | choices: `booking`, `status`, `contact`, `system` |
| `link_url` | `CharField(255)` | blank allowed |
| `is_read` | `BooleanField` | default `False`, indexed |
| `created_at` | `DateTimeField` | `auto_now_add`, indexed |

### `core.BusinessSettings` (Singleton)
| Field | Type | Constraints / Notes |
|---|---|---|
| `business_name` | `CharField(120)` | default `'Makeup & Mehendi Art'` |
| `tagline` | `CharField(200)` | blank allowed |
| `email` | `EmailField` | blank allowed (configurable, no invented defaults) |
| `phone` | `CharField(30)` | blank allowed |
| `whatsapp_number` | `CharField(20)` | digits with country code, blank allowed |
| `instagram_url` | `URLField` | blank allowed |
| `address` | `TextField` | blank allowed |
| `google_maps_embed_url` | `URLField` | blank allowed |
| `google_maps_link` | `URLField` | blank allowed |
| `slot_interval_minutes` | `PositiveIntegerField` | default `30` |
| `default_service_duration_minutes` | `PositiveIntegerField` | default `60` |
| `min_cancellation_hours` | `PositiveIntegerField` | default `24` |
| `max_advance_booking_days` | `PositiveIntegerField` | default `90` |
| `updated_at` | `DateTimeField` | `auto_now` |

---

## 3. Existing Data Migration Mapping

| Legacy Table (Rows) | Target Table | Preservation Rules |
|---|---|---|
| `home_service` (4) | `services_service` | Preserve `title`, `description`, `image`; default `duration_minutes=60`, `price=None`, `category` inferred only where obvious |
| `home_portfolioitem` (24) | `portfolio_portfolioitem` | Preserve `title`, `description`, `category`, `image` **as-is** |
| `home_portfolio` (3) | `portfolio_portfolioitem` | Preserve `title`, `description`, `image`, `created_at`; set `is_featured=True` |
| `home_testimonial` (2) | `testimonials_testimonial` | Preserve `client_name`, `content`, `image`, `created_at`; set `is_approved=True`, `is_featured=True` |
| `home_booking` (7) | `bookings_booking` | Preserve `name`/`email`/`phone`/`date`/`time`/`service`; generate unique `booking_reference`; compute `end_time`; link `customer` by email match if found; mark duplicates safely without deletion |
| `home_contactsubmission` (8) | `contact_contactsubmission` | Preserve `name`, `email`, `message`, `submitted_at` |
| `auth_user` (5) | `auth_user` (unchanged table) | Keep all 5 users & password hashes intact; backfill `email` where `username` contains `@` and `email` is blank |
