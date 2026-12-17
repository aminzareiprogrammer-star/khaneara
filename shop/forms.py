from django import forms
from django.core.exceptions import ValidationError

from accounts.models import Address
from accounts.utils import MOBILE_RE, POSTAL_RE, normalize_digits

from .models import Order


class CheckoutForm(forms.Form):
    address = forms.ModelChoiceField(queryset=Address.objects.none(), required=False)
    full_name = forms.CharField(required=False, max_length=120)
    mobile = forms.CharField(required=False)
    city = forms.CharField(required=False, max_length=60)
    street = forms.CharField(required=False)
    postal_code = forms.CharField(required=False)
    save_address = forms.BooleanField(required=False)
    payment_method = forms.ChoiceField(choices=Order.PayMethod.choices,
                                       error_messages={"required": "روش پرداخت را انتخاب کنید."})
    note = forms.CharField(required=False, max_length=500)

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["address"].queryset = Address.objects.filter(user=user)

    def clean(self):
        data = super().clean()
        addr = data.get("address")
        if addr:
            data.update(full_name=addr.full_name, mobile=addr.mobile, city=addr.city,
                        street=addr.street, postal_code=addr.postal_code)
            return data
        required = {"full_name": "نام گیرنده را وارد کنید.", "city": "شهر را وارد کنید.",
                    "street": "نشانی کامل را وارد کنید."}
        for f, msg in required.items():
            data[f] = (data.get(f) or "").strip()
            if not data[f]:
                self.add_error(f, msg)
        m = normalize_digits((data.get("mobile") or "").strip())
        if not MOBILE_RE.match(m):
            self.add_error("mobile", "شماره موبایل را به شکل ۰۹۱۲۳۴۵۶۷۸۹ وارد کنید.")
        data["mobile"] = m
        p = normalize_digits((data.get("postal_code") or "").strip())
        if not POSTAL_RE.match(p):
            self.add_error("postal_code", "کد پستی باید ۱۰ رقم باشد.")
        data["postal_code"] = p
        return data
