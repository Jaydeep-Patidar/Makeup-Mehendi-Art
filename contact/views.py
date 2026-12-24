from django.contrib import messages
from django.shortcuts import render
from core.models import Notification
from core.notifications import get_admin_notification_emails, notify_admins, send_safe_email
from .forms import ContactForm


def contact_view(request):
    if request.method == 'POST':
        form = ContactForm(request.POST)
        if form.is_valid():
            submission = form.save()
            admin_emails = get_admin_notification_emails()
            send_safe_email(
                subject=f'New Contact Enquiry: {submission.subject or submission.name}',
                body=(
                    f'Name: {submission.name}\n'
                    f'Email: {submission.email}\n'
                    f'Phone: {submission.phone or "N/A"}\n'
                    f'Subject: {submission.subject or "N/A"}\n\n'
                    f'{submission.message}'
                ),
                recipient_list=admin_emails,
            )
            notify_admins(
                title=f'New Enquiry from {submission.name}',
                message=submission.subject or submission.message[:140],
                notification_type=Notification.NotificationType.CONTACT,
                link_url='/dashboard/admin/enquiries/',
            )
            messages.success(request, 'Thank you! Your enquiry has been received.')
            return render(request, 'contact/success.html', {'submission': submission})
    else:
        initial = {}
        if request.user.is_authenticated:
            initial['name'] = request.user.get_full_name() or request.user.username
            initial['email'] = request.user.email
        form = ContactForm(initial=initial)

    return render(request, 'contact/contact.html', {'form': form})
