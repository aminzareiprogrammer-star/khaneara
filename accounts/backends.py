from django.contrib.auth import get_user_model
from django.contrib.auth.backends import ModelBackend

from .utils import MOBILE_RE, normalize_digits


class IdentifierBackend(ModelBackend):
    """ورود با شماره موبایل، ایمیل، یا نام کاربری (برای ادمین)."""

    def authenticate(self, request, username=None, password=None, **kwargs):
        if username is None or password is None:
            return None
        User = get_user_model()
        ident = normalize_digits(username.strip())
        if MOBILE_RE.match(ident):
            user = User.objects.filter(mobile=ident).first()
        elif "@" in ident:
            user = User.objects.filter(email__iexact=ident).first()
        else:
            user = User.objects.filter(username__iexact=ident).first()
        if user is None:
            User().set_password(password)  # یکسان‌سازی زمان پاسخ
            return None
        if user.check_password(password) and self.user_can_authenticate(user):
            return user
        return None
