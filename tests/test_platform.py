"""
Comprehensive automated tests for Makeup & Mehendi Art platform.
Covers authentication, RBAC, services, portfolio, booking engine,
concurrency safety, cancellation, contact, email failures, and privacy.
"""

import datetime
import io
import shutil
import smtplib
import tempfile
import threading
from unittest.mock import patch
from django.contrib.auth.models import Group, User
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.db import close_old_connections
from django.test import TestCase, TransactionTestCase, override_settings
from django.urls import reverse
from PIL import Image
from bookings.models import Booking
from bookings.services import cancel_booking, create_booking_atomic, get_available_slots, update_booking_status
from contact.models import ContactSubmission
from core.models import BusinessHoliday, BusinessHours, BusinessSettings, Notification
from portfolio.models import PortfolioItem
from services.models import Service
from staff.models import StaffProfile


def _make_test_image(name='test.png', color=(212, 156, 164)):
    buf = io.BytesIO()
    img = Image.new('RGB', (100, 100), color=color)
    img.save(buf, format='PNG')
    buf.seek(0)
    return SimpleUploadedFile(name, buf.read(), content_type='image/png')


def _next_weekday(weekday=0, min_days_ahead=3):
    """Return a future date matching weekday (0=Mon .. 6=Sun)."""
    d = datetime.date.today() + datetime.timedelta(days=min_days_ahead)
    while d.weekday() != weekday:
        d += datetime.timedelta(days=1)
    return d


class BasePlatformSetupMixin:
    _temp_media = None

    @classmethod
    def setUpClass(cls):
        cls._temp_media = tempfile.mkdtemp(prefix='mma_test_media_')
        cls._media_override = override_settings(MEDIA_ROOT=cls._temp_media)
        cls._media_override.enable()
        super().setUpClass()

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        cls._media_override.disable()
        if cls._temp_media:
            shutil.rmtree(cls._temp_media, ignore_errors=True)

    def setUp(self):
        super().setUp()
        call_command('seed_roles', stdout=io.StringIO())
        self.settings_obj = BusinessSettings.get_solo()
        self.settings_obj.min_cancellation_hours = 24
        self.settings_obj.slot_interval_minutes = 60
        self.settings_obj.save()

        # Ensure Mon-Sat open 10:00-18:00, Sun closed
        for day in range(7):
            BusinessHours.objects.update_or_create(
                day_of_week=day,
                defaults={
                    'open_time': None if day == 6 else datetime.time(10, 0),
                    'close_time': None if day == 6 else datetime.time(18, 0),
                    'is_closed': (day == 6),
                },
            )

        self.admin_user = User.objects.create_superuser('admin_test', 'admin@test.local', 'StrongPass#123')
        self.customer_user = User.objects.create_user(
            'cust@test.local', 'cust@test.local', 'StrongPass#123', first_name='Asha'
        )
        self.customer_user.groups.add(Group.objects.get(name='Customer'))
        self.other_customer = User.objects.create_user(
            'other@test.local', 'other@test.local', 'StrongPass#123', first_name='Meera'
        )
        self.other_customer.groups.add(Group.objects.get(name='Customer'))

        self.staff_user = User.objects.create_user(
            'artist@test.local', 'artist@test.local', 'StrongPass#123', first_name='Priya'
        )
        self.staff_user.groups.add(Group.objects.get(name='Staff'))
        self.staff_profile = StaffProfile.objects.create(
            user=self.staff_user, display_name='Priya Artist', specialty='bridal'
        )

        self.other_staff_user = User.objects.create_user(
            'artist2@test.local', 'artist2@test.local', 'StrongPass#123', first_name='Neha'
        )
        self.other_staff_user.groups.add(Group.objects.get(name='Staff'))
        self.other_staff_profile = StaffProfile.objects.create(
            user=self.other_staff_user, display_name='Neha Artist', specialty='mehendi'
        )

        self.service = Service.objects.create(
            title='Bridal Makeup Signature',
            category='bridal',
            description='Complete bridal makeup package.',
            price=15000,
            duration_minutes=60,
            image=_make_test_image('svc.png'),
            is_featured=True,
            is_active=True,
        )
        self.portfolio_item = PortfolioItem.objects.create(
            title='Royal Bridal Look',
            category='bridal',
            description='Traditional bridal transformation',
            image=_make_test_image('port.png'),
            is_featured=True,
        )
        self.future_monday = _next_weekday(0, min_days_ahead=4)
        self.future_sunday = _next_weekday(6, min_days_ahead=4)


class PublicAndAuthTests(BasePlatformSetupMixin, TestCase):
    def test_public_pages_accessible_without_login(self):
        for name in ('home', 'about', 'services:list', 'portfolio:list', 'booking:create', 'contact:contact', 'privacy_policy', 'terms', 'robots_txt', 'health_check'):
            res = self.client.get(reverse(name))
            self.assertEqual(res.status_code, 200, f'Expected 200 for {name}')
        res_detail = self.client.get(reverse('services:detail', kwargs={'slug': self.service.slug}))
        self.assertEqual(res_detail.status_code, 200)

    def test_registration_enforces_password_validation_and_assigns_customer_role(self):
        bad = self.client.post(reverse('register'), {
            'full_name': 'Weak User',
            'email': 'weak@test.local',
            'phone': '9999999999',
            'password1': '1234',
            'password2': '1234',
        })
        self.assertEqual(bad.status_code, 200)
        self.assertFalse(User.objects.filter(email='weak@test.local').exists())

        good = self.client.post(reverse('register'), {
            'full_name': 'New Bride',
            'email': 'bride@test.local',
            'phone': '9876543210',
            'password1': 'LuxuryBridal#2026',
            'password2': 'LuxuryBridal#2026',
        })
        self.assertRedirects(good, reverse('dashboard:customer_overview'))
        user = User.objects.get(email='bride@test.local')
        self.assertTrue(user.groups.filter(name='Customer').exists())

    def test_login_by_email_and_post_only_logout(self):
        res = self.client.post(reverse('login'), {
            'identifier': 'cust@test.local',
            'password': 'StrongPass#123',
        })
        self.assertRedirects(res, reverse('dashboard:customer_overview'))

        # GET logout must be rejected (405 Method Not Allowed)
        get_logout = self.client.get(reverse('logout'))
        self.assertEqual(get_logout.status_code, 405)

        post_logout = self.client.post(reverse('logout'))
        self.assertRedirects(post_logout, reverse('home'))

    def test_legacy_email_in_username_login(self):
        legacy = User.objects.create_user('legacy@test.local', '', 'LegacyPass#2026')
        res = self.client.post(reverse('login'), {
            'identifier': 'LEGACY@test.local',
            'password': 'LegacyPass#2026',
        })
        self.assertRedirects(res, reverse('dashboard:customer_overview'))
        self.assertEqual(int(self.client.session['_auth_user_id']), legacy.pk)

    def test_duplicate_email_login_matches_correct_account(self):
        User.objects.create_user('first_dup', 'shared@test.local', 'FirstPass#123')
        second = User.objects.create_superuser('second_dup', 'shared@test.local', 'SecondPass#456')
        res = self.client.post(reverse('login'), {
            'identifier': 'shared@test.local',
            'password': 'SecondPass#456',
        })
        self.assertRedirects(res, reverse('dashboard:admin_overview'))
        self.assertEqual(int(self.client.session['_auth_user_id']), second.pk)


class RBACAndPrivacyTests(BasePlatformSetupMixin, TestCase):
    def test_anonymous_redirected_from_dashboards(self):
        for name in ('dashboard:customer_overview', 'dashboard:staff_overview', 'dashboard:admin_overview', 'dashboard:admin_calendar_feed'):
            res = self.client.get(reverse(name))
            self.assertEqual(res.status_code, 302)

    def test_customer_cannot_access_staff_or_admin_or_other_customer_booking(self):
        other_booking = create_booking_atomic(
            service=self.service,
            appointment_date=self.future_monday,
            start_time=datetime.time(10, 0),
            customer_name='Meera Secret',
            customer_email='secret@test.local',
            customer_phone='9000011111',
            customer_user=self.other_customer,
            assigned_staff=self.staff_profile,
            send_notifications=False,
        )
        self.client.force_login(self.customer_user)
        self.assertEqual(self.client.get(reverse('dashboard:staff_overview')).status_code, 403)
        self.assertEqual(self.client.get(reverse('dashboard:admin_overview')).status_code, 403)
        self.assertEqual(self.client.get(reverse('dashboard:admin_calendar_feed')).status_code, 403)
        self.assertEqual(self.client.get(reverse('dashboard:admin_reports')).status_code, 403)
        self.assertEqual(
            self.client.get(reverse('dashboard:customer_booking_detail', kwargs={'pk': other_booking.pk})).status_code,
            404,
        )

    def test_staff_can_manage_only_assigned_appointments_and_not_admin(self):
        assigned = create_booking_atomic(
            service=self.service,
            appointment_date=self.future_monday,
            start_time=datetime.time(10, 0),
            customer_name='Client A',
            customer_email='a@test.local',
            customer_phone='9000000001',
            assigned_staff=self.staff_profile,
            send_notifications=False,
        )
        unassigned = create_booking_atomic(
            service=self.service,
            appointment_date=self.future_monday,
            start_time=datetime.time(10, 0),
            customer_name='Client B',
            customer_email='b@test.local',
            customer_phone='9000000002',
            assigned_staff=self.other_staff_profile,
            send_notifications=False,
        )
        self.client.force_login(self.staff_user)
        self.assertEqual(
            self.client.get(reverse('dashboard:staff_appointment_detail', kwargs={'pk': assigned.pk})).status_code,
            200,
        )
        self.assertEqual(
            self.client.get(reverse('dashboard:staff_appointment_detail', kwargs={'pk': unassigned.pk})).status_code,
            403,
        )
        self.assertEqual(self.client.get(reverse('dashboard:admin_overview')).status_code, 403)

        # Permitted transition Pending -> Confirmed -> Completed
        self.client.post(
            reverse('dashboard:staff_appointment_status', kwargs={'pk': assigned.pk}),
            {'status': 'Confirmed'},
        )
        assigned.refresh_from_db()
        self.assertEqual(assigned.status, 'Confirmed')

        # Disallowed transition for staff: Confirmed -> Rejected
        with self.assertRaises(ValidationError):
            update_booking_status(assigned, 'Rejected', self.staff_user, is_admin=False)

    def test_admin_can_access_all_management_views_and_csv_export(self):
        self.client.force_login(self.admin_user)
        for name in (
            'dashboard:admin_overview',
            'dashboard:admin_bookings',
            'dashboard:admin_calendar',
            'dashboard:admin_calendar_feed',
            'dashboard:admin_customers',
            'dashboard:admin_staff',
            'dashboard:admin_services',
            'dashboard:admin_portfolio',
            'dashboard:admin_testimonials',
            'dashboard:admin_enquiries',
            'dashboard:admin_settings',
            'dashboard:admin_reports',
        ):
            res = self.client.get(reverse(name))
            self.assertEqual(res.status_code, 200, f'Admin expected 200 for {name}')

        csv_res = self.client.get(reverse('dashboard:admin_reports') + '?export=csv')
        self.assertEqual(csv_res.status_code, 200)
        self.assertIn('text/csv', csv_res['Content-Type'])

    def test_public_availability_api_never_exposes_pii(self):
        create_booking_atomic(
            service=self.service,
            appointment_date=self.future_monday,
            start_time=datetime.time(11, 0),
            customer_name='TopSecretBride',
            customer_email='hidden@secret.example',
            customer_phone='9876500000',
            assigned_staff=self.staff_profile,
            send_notifications=False,
        )
        for endpoint in ('booking:availability', 'booking:data_compat'):
            res = self.client.get(
                reverse(endpoint),
                {'service': self.service.pk, 'date': self.future_monday.isoformat(), 'staff': self.staff_profile.pk},
            )
            self.assertEqual(res.status_code, 200)
            body = res.content.decode('utf-8')
            self.assertNotIn('TopSecretBride', body)
            self.assertNotIn('hidden@secret.example', body)
            self.assertNotIn('9876500000', body)
            slot_11 = [s for s in res.json()['slots'] if s['start_time'] == '11:00'][0]
            self.assertFalse(slot_11['available'])


class BookingEngineTests(BasePlatformSetupMixin, TestCase):
    def test_past_date_closed_day_and_holiday_rejected(self):
        yesterday = datetime.date.today() - datetime.timedelta(days=1)
        with self.assertRaises(ValidationError):
            create_booking_atomic(
                service=self.service,
                appointment_date=yesterday,
                start_time=datetime.time(11, 0),
                customer_name='Test', customer_email='t@test.local', customer_phone='9999999999',
                send_notifications=False,
            )

        with self.assertRaises(ValidationError):
            create_booking_atomic(
                service=self.service,
                appointment_date=self.future_sunday,
                start_time=datetime.time(11, 0),
                customer_name='Test', customer_email='t@test.local', customer_phone='9999999999',
                send_notifications=False,
            )

        BusinessHoliday.objects.create(date=self.future_monday, reason='Festival Closure')
        with self.assertRaises(ValidationError):
            create_booking_atomic(
                service=self.service,
                appointment_date=self.future_monday,
                start_time=datetime.time(11, 0),
                customer_name='Test', customer_email='t@test.local', customer_phone='9999999999',
                send_notifications=False,
            )
        avail = get_available_slots(self.service, self.future_monday)
        self.assertFalse(avail['available'])

    def test_overlapping_booking_rejected_for_same_staff(self):
        create_booking_atomic(
            service=self.service,
            appointment_date=self.future_monday,
            start_time=datetime.time(12, 0),
            customer_name='First', customer_email='first@test.local', customer_phone='9000000001',
            assigned_staff=self.staff_profile,
            send_notifications=False,
        )
        # Exact same slot
        with self.assertRaises(ValidationError):
            create_booking_atomic(
                service=self.service,
                appointment_date=self.future_monday,
                start_time=datetime.time(12, 0),
                customer_name='Second', customer_email='second@test.local', customer_phone='9000000002',
                assigned_staff=self.staff_profile,
                send_notifications=False,
            )
        # Partial overlap (12:30-13:30 overlaps 12:00-13:00)
        with self.assertRaises(ValidationError):
            create_booking_atomic(
                service=self.service,
                appointment_date=self.future_monday,
                start_time=datetime.time(12, 30),
                customer_name='Third', customer_email='third@test.local', customer_phone='9000000003',
                assigned_staff=self.staff_profile,
                send_notifications=False,
            )
        # Adjacent slot 13:00-14:00 succeeds
        adjacent = create_booking_atomic(
            service=self.service,
            appointment_date=self.future_monday,
            start_time=datetime.time(13, 0),
            customer_name='Fourth', customer_email='fourth@test.local', customer_phone='9000000004',
            assigned_staff=self.staff_profile,
            send_notifications=False,
        )
        self.assertEqual(adjacent.end_time, datetime.time(14, 0))

    def test_guest_booking_auto_linked_on_register_and_login_without_stealing(self):
        # 1. Guest books, then registers with same email (different casing)
        guest_booking = create_booking_atomic(
            service=self.service,
            appointment_date=self.future_monday,
            start_time=datetime.time(10, 0),
            customer_name='Guest Bride',
            customer_email='GuestBride@Test.Local',
            customer_phone='9000000011',
            assigned_staff=self.staff_profile,
            customer_user=None,
            send_notifications=False,
        )
        self.assertIsNone(guest_booking.customer)
        reg = self.client.post(reverse('register'), {
            'full_name': 'Guest Bride',
            'email': 'guestbride@test.local',
            'phone': '9000000011',
            'password1': 'LuxuryBridal#2026',
            'password2': 'LuxuryBridal#2026',
        })
        self.assertRedirects(reg, reverse('dashboard:customer_overview'))
        guest_booking.refresh_from_db()
        new_user = User.objects.get(email='guestbride@test.local')
        self.assertEqual(guest_booking.customer, new_user)
        dash = self.client.get(reverse('dashboard:customer_bookings'))
        self.assertContains(dash, guest_booking.booking_reference)
        self.client.post(reverse('logout'))

        # 2. Guest books using an existing customer's email -> linked on login
        existing_guest = create_booking_atomic(
            service=self.service,
            appointment_date=self.future_monday,
            start_time=datetime.time(11, 0),
            customer_name='Asha',
            customer_email='CUST@test.local',
            customer_phone='9000000012',
            assigned_staff=self.staff_profile,
            customer_user=None,
            send_notifications=False,
        )
        # 3. Booking already owned by other_customer with same email MUST NOT be stolen
        owned_other = create_booking_atomic(
            service=self.service,
            appointment_date=self.future_monday,
            start_time=datetime.time(12, 0),
            customer_name='Meera Owned',
            customer_email='cust@test.local',
            customer_phone='9000000013',
            assigned_staff=self.staff_profile,
            customer_user=self.other_customer,
            send_notifications=False,
        )
        self.client.post(reverse('login'), {
            'identifier': 'cust@test.local',
            'password': 'StrongPass#123',
        })
        existing_guest.refresh_from_db()
        owned_other.refresh_from_db()
        self.assertEqual(existing_guest.customer, self.customer_user)
        self.assertEqual(owned_other.customer, self.other_customer)

    def test_booking_cancellation_and_notifications(self):
        b = create_booking_atomic(
            service=self.service,
            appointment_date=self.future_monday,
            start_time=datetime.time(14, 0),
            customer_name='Asha',
            customer_email='cust@test.local',
            customer_phone='9000000001',
            customer_user=self.customer_user,
            assigned_staff=self.staff_profile,
            send_notifications=True,
        )
        self.assertTrue(Notification.objects.filter(recipient=self.customer_user).exists())
        cancel_booking(b, self.customer_user, reason='Schedule changed')
        b.refresh_from_db()
        self.assertEqual(b.status, 'Cancelled')

        # Cannot cancel twice
        with self.assertRaises(ValidationError):
            cancel_booking(b, self.customer_user)

    @patch('core.notifications.send_mail', side_effect=smtplib.SMTPException('SMTP down'))
    def test_email_failure_does_not_crash_booking_or_contact(self, mock_send):
        b = create_booking_atomic(
            service=self.service,
            appointment_date=self.future_monday,
            start_time=datetime.time(15, 0),
            customer_name='Resilient Client',
            customer_email='resilient@test.local',
            customer_phone='9123456789',
            assigned_staff=self.staff_profile,
            send_notifications=True,
        )
        self.assertTrue(Booking.objects.filter(pk=b.pk).exists())

        res = self.client.post(reverse('contact:contact'), {
            'name': 'Enquiry Client',
            'email': 'enq@test.local',
            'phone': '9123456789',
            'subject': 'Bridal Inquiry',
            'message': 'Looking for November bridal availability.',
        })
        self.assertEqual(res.status_code, 200)
        self.assertTrue(ContactSubmission.objects.filter(email='enq@test.local').exists())

    def test_contact_honeypot_blocks_spam(self):
        res = self.client.post(reverse('contact:contact'), {
            'name': 'Bot',
            'email': 'bot@spam.example',
            'message': 'Buy now',
            'website': 'http://spam.example',
        })
        self.assertEqual(res.status_code, 200)
        self.assertFalse(ContactSubmission.objects.filter(email='bot@spam.example').exists())

    def test_service_and_portfolio_admin_crud(self):
        self.client.force_login(self.admin_user)
        res = self.client.post(reverse('dashboard:admin_services'), {
            'title': 'HD Reception Glam',
            'category': 'makeup',
            'short_description': 'Reception glam look',
            'description': 'Full reception glam makeup.',
            'price': '8000.00',
            'duration_minutes': '90',
            'image': _make_test_image('rec.png'),
            'is_featured': 'on',
            'is_active': 'on',
            'display_order': '1',
        })
        self.assertRedirects(res, reverse('dashboard:admin_services'))
        self.assertTrue(Service.objects.filter(title='HD Reception Glam').exists())

        res_p = self.client.post(reverse('dashboard:admin_portfolio'), {
            'title': 'Bridal Henna Classic',
            'category': 'mehendi',
            'description': 'Full arm bridal mehendi.',
            'image': _make_test_image('henna.png'),
            'is_featured': 'on',
            'display_order': '1',
        })
        self.assertRedirects(res_p, reverse('dashboard:admin_portfolio'))
        self.assertTrue(PortfolioItem.objects.filter(title='Bridal Henna Classic').exists())

    def test_google_maps_embed_validation_and_fallback(self):
        from dashboard.forms import BusinessSettingsForm

        # Short share link rejected in embed field
        bad_form = BusinessSettingsForm(
            data={
                'business_name': 'Test Studio',
                'google_maps_embed_url': 'https://maps.app.goo.gl/oYfEEa4j2jM2N2Uf9',
                'slot_interval_minutes': 30,
                'default_service_duration_minutes': 60,
                'min_cancellation_hours': 24,
                'max_advance_booking_days': 90,
            },
            instance=self.settings_obj,
        )
        self.assertFalse(bad_form.is_valid())
        self.assertIn('google_maps_embed_url', bad_form.errors)

        # Full pasted long (>600 char) <iframe> snippet extracts src URL and saves cleanly
        long_pb = '!1m18' + ('a' * 600)
        iframe_form = BusinessSettingsForm(
            data={
                'business_name': 'Test Studio',
                'google_maps_embed_url': f'<iframe src="https://www.google.com/maps/embed?pb={long_pb}" width="600" height="450" style="border:0;" allowfullscreen="" loading="lazy"></iframe>',
                'slot_interval_minutes': 30,
                'default_service_duration_minutes': 60,
                'min_cancellation_hours': 24,
                'max_advance_booking_days': 90,
            },
            instance=self.settings_obj,
        )
        self.assertTrue(iframe_form.is_valid(), iframe_form.errors)
        saved = iframe_form.save()
        saved.full_clean()
        self.assertEqual(
            saved.google_maps_embed_url,
            f'https://www.google.com/maps/embed?pb={long_pb}',
        )

        # Fallback to address-based embed URL when embed field holds a share link
        self.settings_obj.google_maps_embed_url = 'https://maps.app.goo.gl/oYfEEa4j2jM2N2Uf9'
        self.settings_obj.address = 'Indore, 452009'
        self.assertIn('output=embed', self.settings_obj.safe_maps_embed_url)
        self.assertIn('Indore', self.settings_obj.safe_maps_embed_url)


class ConcurrentBookingTests(BasePlatformSetupMixin, TransactionTestCase):
    def test_concurrent_booking_attempts_allow_only_one(self):
        """Simulate simultaneous booking requests for the same artist & slot."""
        barrier = threading.Barrier(2)
        results = {'success': 0, 'failed': 0}
        results_lock = threading.Lock()

        def attempt(idx):
            close_old_connections()
            try:
                barrier.wait(timeout=5)
                create_booking_atomic(
                    service=self.service,
                    appointment_date=self.future_monday,
                    start_time=datetime.time(16, 0),
                    customer_name=f'Concurrent {idx}',
                    customer_email=f'c{idx}@test.local',
                    customer_phone='9000000009',
                    assigned_staff=self.staff_profile,
                    send_notifications=False,
                )
                with results_lock:
                    results['success'] += 1
            except ValidationError:
                with results_lock:
                    results['failed'] += 1
            finally:
                close_old_connections()

        t1 = threading.Thread(target=attempt, args=(1,))
        t2 = threading.Thread(target=attempt, args=(2,))
        t1.start()
        t2.start()
        t1.join(timeout=10)
        t2.join(timeout=10)

        self.assertEqual(results['success'], 1)
        self.assertEqual(results['failed'], 1)
        self.assertEqual(
            Booking.objects.filter(
                assigned_staff=self.staff_profile,
                appointment_date=self.future_monday,
                start_time=datetime.time(16, 0),
            ).count(),
            1,
        )
