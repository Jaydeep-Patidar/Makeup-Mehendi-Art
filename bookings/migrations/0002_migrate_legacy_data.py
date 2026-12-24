"""Data migration: safely copy legacy `home` records and normalize user emails."""

import datetime
import secrets
from django.db import migrations
from django.utils.text import slugify


def _gen_ref(appt_date, existing_refs):
    date_part = (appt_date or datetime.date.today()).strftime('%Y%m%d')
    while True:
        ref = f'MMA-{date_part}-{secrets.token_hex(2).upper()}'
        if ref not in existing_refs:
            existing_refs.add(ref)
            return ref


def _infer_service_category(title: str) -> str:
    lower = title.lower()
    if 'mehendi' in lower or 'mehndi' in lower:
        return 'mehendi'
    if 'bridal' in lower:
        return 'bridal'
    if 'groom' in lower:
        return 'grooming'
    if 'party' in lower:
        return 'party'
    return 'makeup'


def _infer_portfolio_category(description: str) -> str:
    lower = (description or '').lower()
    if 'mehndi' in lower or 'mehendi' in lower:
        return 'mehendi'
    if 'bridal' in lower:
        return 'bridal'
    if 'party' in lower:
        return 'party'
    return 'makeup'


def migrate_legacy_forward(apps, schema_editor):
    User = apps.get_model('auth', 'User')
    CustomerProfile = apps.get_model('customers', 'CustomerProfile')
    Service = apps.get_model('services', 'Service')
    PortfolioItem = apps.get_model('portfolio', 'PortfolioItem')
    Testimonial = apps.get_model('testimonials', 'Testimonial')
    Booking = apps.get_model('bookings', 'Booking')
    ContactSubmission = apps.get_model('contact', 'ContactSubmission')
    BusinessSettings = apps.get_model('core', 'BusinessSettings')
    BusinessHours = apps.get_model('core', 'BusinessHours')

    # Legacy models from `home`
    LegacyService = apps.get_model('home', 'Service')
    LegacyPortfolio = apps.get_model('home', 'Portfolio')
    LegacyPortfolioItem = apps.get_model('home', 'PortfolioItem')
    LegacyTestimonial = apps.get_model('home', 'Testimonial')
    LegacyBooking = apps.get_model('home', 'Booking')
    LegacyContact = apps.get_model('home', 'ContactSubmission')

    # 1. Backfill missing email when legacy registration placed email in username
    user_by_email = {}
    for user in User.objects.all():
        if not user.email and '@' in user.username:
            user.email = user.username.strip().lower()
            user.save(update_fields=['email'])
        if user.email:
            user_by_email[user.email.strip().lower()] = user
        if not user.is_superuser and not user.is_staff:
            CustomerProfile.objects.get_or_create(user=user)

    # 2. Migrate Services (preserving id mapping)
    service_map = {}
    existing_slugs = set(Service.objects.values_list('slug', flat=True))
    for ls in LegacyService.objects.all().order_by('id'):
        svc = Service.objects.filter(title=ls.title, image=ls.image.name if ls.image else '').first()
        if not svc:
            base = slugify(ls.title)[:120] or 'service'
            slug = base
            counter = 1
            while slug in existing_slugs:
                slug = f'{base}-{counter}'
                counter += 1
            existing_slugs.add(slug)
            short_desc = (ls.description or '').splitlines()[0][:240]
            svc = Service.objects.create(
                title=ls.title,
                slug=slug,
                category=_infer_service_category(ls.title),
                short_description=short_desc,
                description=ls.description or '',
                duration_minutes=60,
                image=ls.image.name if ls.image else '',
                is_featured=True,
                is_active=True,
                display_order=ls.id,
            )
        service_map[ls.id] = svc

    # 3. Migrate PortfolioItem (24 legacy rows, keeping existing categories as-is)
    for lp in LegacyPortfolioItem.objects.all().order_by('id'):
        img_name = lp.image.name if lp.image else ''
        if not PortfolioItem.objects.filter(title=lp.title, image=img_name).exists():
            PortfolioItem.objects.create(
                title=lp.title,
                description=lp.description or '',
                category=lp.category,
                image=img_name,
                is_featured=False,
                display_order=lp.id + 10,
            )

    # 4. Migrate legacy Portfolio (3 featured rows) into PortfolioItem
    for idx, lp in enumerate(LegacyPortfolio.objects.all().order_by('id'), start=1):
        img_name = lp.image.name if lp.image else ''
        if not PortfolioItem.objects.filter(title=lp.title, image=img_name).exists():
            item = PortfolioItem.objects.create(
                title=lp.title,
                description=lp.description or '',
                category=_infer_portfolio_category(lp.description),
                image=img_name,
                is_featured=True,
                display_order=idx,
            )
            if lp.created_at:
                PortfolioItem.objects.filter(pk=item.pk).update(created_at=lp.created_at)

    # 5. Migrate Testimonials
    for lt in LegacyTestimonial.objects.all().order_by('id'):
        if not Testimonial.objects.filter(client_name=lt.client_name, content=lt.content).exists():
            t = Testimonial.objects.create(
                client_name=lt.client_name,
                content=lt.content,
                rating=5,
                image=lt.image.name if lt.image else None,
                is_approved=True,
                is_featured=True,
            )
            if lt.created_at:
                Testimonial.objects.filter(pk=t.pk).update(created_at=lt.created_at)

    # 6. Migrate Bookings (preserve all 7 records; past bookings -> Completed)
    today = datetime.date.today()
    existing_refs = set(Booking.objects.values_list('booking_reference', flat=True))
    for lb in LegacyBooking.objects.all().order_by('id'):
        svc = service_map.get(lb.service_id)
        if not svc:
            continue
        already = Booking.objects.filter(
            customer_name=lb.name,
            customer_email=lb.email,
            appointment_date=lb.date,
            start_time=lb.time,
            service=svc,
        ).exists()
        # Note: intentionally preserve legacy rows 1:1 even if two legacy rows overlap
        if already and LegacyBooking.objects.filter(
            name=lb.name, email=lb.email, date=lb.date, time=lb.time, service_id=lb.service_id
        ).count() == Booking.objects.filter(
            customer_name=lb.name, customer_email=lb.email, appointment_date=lb.date, start_time=lb.time, service=svc
        ).count():
            continue
        start_dt = datetime.datetime.combine(lb.date, lb.time)
        end_dt = start_dt + datetime.timedelta(minutes=svc.duration_minutes or 60)
        end_time = datetime.time(23, 59, 59) if end_dt.date() > lb.date else end_dt.time()
        status = 'Completed' if lb.date < today else 'Pending'
        matched_user = user_by_email.get((lb.email or '').strip().lower())
        Booking.objects.create(
            booking_reference=_gen_ref(lb.date, existing_refs),
            customer=matched_user,
            service=svc,
            customer_name=lb.name,
            customer_email=lb.email,
            customer_phone=lb.phone,
            appointment_date=lb.date,
            start_time=lb.time,
            end_time=end_time,
            status=status,
            internal_notes='Migrated from legacy booking record.',
        )

    # 7. Migrate ContactSubmissions
    for lc in LegacyContact.objects.all().order_by('id'):
        if not ContactSubmission.objects.filter(
            name=lc.name, email=lc.email, message=lc.message, submitted_at=lc.submitted_at
        ).exists():
            cs = ContactSubmission.objects.create(
                name=lc.name,
                email=lc.email,
                message=lc.message,
                status='New',
            )
            if lc.submitted_at:
                ContactSubmission.objects.filter(pk=cs.pk).update(submitted_at=lc.submitted_at)

    # 8. Ensure BusinessSettings singleton and default BusinessHours exist
    if not BusinessSettings.objects.exists():
        BusinessSettings.objects.create(
            business_name='Makeup & Mehendi Art',
            tagline='Transforming Moments, Creating Memories.',
            email='jaydeeppatidarj@gmail.com',
            phone='+91 9589368479',
            address='859, Sector B, Sector D, Scheme 71, Ranjeet Hanuman, Indore, 452009',
            slot_interval_minutes=30,
            default_service_duration_minutes=60,
            min_cancellation_hours=24,
            max_advance_booking_days=90,
        )

    for day in range(7):
        if not BusinessHours.objects.filter(day_of_week=day).exists():
            BusinessHours.objects.create(
                day_of_week=day,
                open_time=None if day == 6 else datetime.time(10, 0),
                close_time=None if day == 6 else datetime.time(19, 0),
                is_closed=(day == 6),
            )


def noop_reverse(apps, schema_editor):
    # Legacy tables remain intact so reversing this migration is non-destructive.
    pass


class Migration(migrations.Migration):

    dependencies = [
        ('bookings', '0001_initial'),
        ('home', '0004_contactsubmission'),
        ('core', '0001_initial'),
        ('customers', '0001_initial'),
        ('staff', '0001_initial'),
        ('services', '0001_initial'),
        ('portfolio', '0001_initial'),
        ('testimonials', '0001_initial'),
        ('contact', '0001_initial'),
    ]

    operations = [
        migrations.RunPython(migrate_legacy_forward, noop_reverse),
    ]
