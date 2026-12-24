from django import forms
from .models import ContactSubmission


class ContactForm(forms.ModelForm):
    # Simple spam honeypot field (hidden from real users)
    website = forms.CharField(required=False, widget=forms.HiddenInput())

    class Meta:
        model = ContactSubmission
        fields = ['name', 'email', 'phone', 'subject', 'message']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Your full name'}),
            'email': forms.EmailInput(attrs={'class': 'form-control', 'placeholder': 'you@example.com'}),
            'phone': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '+91 98XXXXXXXX (optional)'}),
            'subject': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Bridal enquiry, pricing, availability...'}),
            'message': forms.Textarea(attrs={'class': 'form-control', 'rows': 5, 'placeholder': 'Tell us about your event date, venue, and requirements.'}),
        }

    def clean_website(self):
        value = self.cleaned_data.get('website', '')
        if value:
            raise forms.ValidationError('Spam detected.')
        return value
