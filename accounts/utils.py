import json
import re

_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "0123456789" * 2)
MOBILE_RE = re.compile(r"^09\d{9}$")
POSTAL_RE = re.compile(r"^\d{10}$")


def normalize_digits(value):
    """ارقام فارسی و عربی را به لاتین تبدیل می‌کند."""
    return (value or "").translate(_DIGITS)


def json_body(request):
    try:
        data = json.loads(request.body or b"{}")
    except (ValueError, UnicodeDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def first_errors(form):
    """{field: اولین پیام خطا} برای پاسخ JSON."""
    return {k: v[0] for k, v in form.errors.items()}
