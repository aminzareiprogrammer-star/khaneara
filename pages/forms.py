from django import forms
from .models import ContactMessage


class ContactForm(forms.ModelForm):
    class Meta:
        model = ContactMessage
        fields = ["name", "email", "subject", "message"]
        widgets = {
            "name": forms.TextInput(attrs={"autocomplete": "name"}),
            "email": forms.EmailInput(attrs={"dir": "ltr", "autocomplete": "email"}),
            "subject": forms.TextInput(),
            "message": forms.Textarea(attrs={"rows": 6}),
        }
        error_messages = {
            "email": {"invalid": "ایمیل معتبر وارد کنید."},
        }
