import re

from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.validators import validate_email

from .models import Address
from .utils import MOBILE_RE, POSTAL_RE, normalize_digits

User = get_user_model()


def _email_taken(email, exclude_pk=None):
    qs = User.objects.filter(email__iexact=email)
    if exclude_pk:
        qs = qs.exclude(pk=exclude_pk)
    return qs.exists()


class LoginForm(forms.Form):
    id = forms.CharField(error_messages={"required": "ایمیل یا شماره موبایل معتبر وارد کنید"})
    pw = forms.CharField(error_messages={"required": "رمز عبور را وارد کنید"}, strip=False)
    rem = forms.BooleanField(required=False)

    def clean_id(self):
        return normalize_digits(self.cleaned_data["id"].strip())


class RegisterForm(forms.Form):
    name = forms.CharField(min_length=3, max_length=120, error_messages={
        "required": "نام کامل را وارد کنید", "min_length": "نام کامل را وارد کنید"})
    mobile = forms.CharField(error_messages={"required": "شماره موبایل را به شکل ۰۹۱۲۳۴۵۶۷۸۹ وارد کنید"})
    email = forms.CharField(required=False)
    pw = forms.CharField(strip=False, error_messages={"required": "رمز عبور حداقل ۸ نویسه باشد"})
    pw2 = forms.CharField(strip=False, error_messages={"required": "تکرار رمز با رمز عبور یکسان نیست"})
    terms = forms.BooleanField(error_messages={"required": "پذیرش قوانین الزامی است"})

    def clean_name(self):
        return " ".join(self.cleaned_data["name"].split())

    def clean_mobile(self):
        m = normalize_digits(self.cleaned_data["mobile"].strip())
        if not MOBILE_RE.match(m):
            raise ValidationError("شماره موبایل را به شکل ۰۹۱۲۳۴۵۶۷۸۹ وارد کنید")
        if User.objects.filter(mobile=m).exists():
            raise ValidationError("این شماره موبایل قبلاً ثبت‌نام کرده است")
        return m

    def clean_email(self):
        e = (self.cleaned_data.get("email") or "").strip().lower()
        if not e:
            return ""
        try:
            validate_email(e)
        except ValidationError:
            raise ValidationError("ایمیل معتبر نیست")
        if _email_taken(e):
            raise ValidationError("این ایمیل قبلاً ثبت‌نام کرده است")
        return e

    def clean(self):
        data = super().clean()
        pw, pw2 = data.get("pw"), data.get("pw2")
        if pw:
            try:
                validate_password(pw, User(username=data.get("mobile") or "", email=data.get("email") or ""))
            except ValidationError as e:
                self.add_error("pw", e)
            else:
                if pw2 is not None and pw != pw2:
                    self.add_error("pw2", "تکرار رمز با رمز عبور یکسان نیست")
        return data


class ProfileForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ["full_name", "email", "mobile", "profile_image"]
        labels = {"full_name": "نام و نام خانوادگی", "email": "ایمیل", "mobile": "شماره موبایل", "profile_image": "تصویر پروفایل"}

    def clean_mobile(self):
        m = normalize_digits((self.cleaned_data.get("mobile") or "").strip())
        if not m:
            return None
        if not MOBILE_RE.match(m):
            raise ValidationError("شماره موبایل را به شکل ۰۹۱۲۳۴۵۶۷۸۹ وارد کنید")
        if User.objects.filter(mobile=m).exclude(pk=self.instance.pk).exists():
            raise ValidationError("این شماره موبایل قبلاً ثبت شده است")
        return m

    def clean_email(self):
        e = (self.cleaned_data.get("email") or "").strip().lower()
        if e and _email_taken(e, self.instance.pk):
            raise ValidationError("این ایمیل قبلاً ثبت شده است")
        return e


class AddressForm(forms.ModelForm):
    class Meta:
        model = Address
        fields = ["title", "full_name", "mobile", "city", "street", "postal_code", "is_default"]
        widgets = {"street": forms.Textarea(attrs={"rows": 3})}

    def clean_mobile(self):
        m = normalize_digits(self.cleaned_data["mobile"].strip())
        if not MOBILE_RE.match(m):
            raise ValidationError("شماره موبایل را به شکل ۰۹۱۲۳۴۵۶۷۸۹ وارد کنید")
        return m

    def clean_postal_code(self):
        p = normalize_digits(self.cleaned_data["postal_code"].strip())
        if not POSTAL_RE.match(p):
            raise ValidationError("کد پستی باید ۱۰ رقم باشد")
        return p


class ResetRequestForm(forms.Form):
    identifier = forms.CharField(label="ایمیل ثبت‌شده")
