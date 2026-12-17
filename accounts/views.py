from django.conf import settings
from django.contrib import messages
from django.contrib.auth import get_user_model, login, logout, update_session_auth_hash, authenticate
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import PasswordChangeForm, SetPasswordForm
from django.contrib.auth.tokens import default_token_generator
from django.core.cache import cache
from django.core.mail import send_mail
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.encoding import force_bytes
from django.utils.http import url_has_allowed_host_and_scheme, urlsafe_base64_decode, urlsafe_base64_encode
from django.views.decorators.http import require_POST

from shop.cart import merge_guest_state, snapshot_guest_state

from .forms import AddressForm, LoginForm, ProfileForm, RegisterForm, ResetRequestForm
from .models import Address
from .utils import first_errors, json_body, normalize_digits

User = get_user_model()
MAX_FAILS, FAIL_WINDOW = 5, 600


def safe_next(request, value):
    if value and url_has_allowed_host_and_scheme(
        value, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        return value
    return reverse("shop:home")


def _client_ip(request):
    return request.META.get("REMOTE_ADDR", "")


def _start_session(request, user, remember):
    guest = snapshot_guest_state(request)
    login(request, user)
    merge_guest_state(request, user, guest)
    request.session.set_expiry(settings.SESSION_COOKIE_AGE if remember else 0)


# ----------------------------------------------------------------- ورود / ثبت‌نام
def auth_page(request):
    nxt = safe_next(request, request.GET.get("next", ""))
    if request.user.is_authenticated:
        return redirect(nxt)
    return render(request, "accounts/auth.html", {
        "next": nxt, "start_mode": "sign" if request.GET.get("mode") == "register" else "login"})


@require_POST
def api_login(request):
    form = LoginForm(json_body(request))
    if not form.is_valid():
        return JsonResponse({"ok": False, "errors": first_errors(form)}, status=400)
    ident, pw = form.cleaned_data["id"], form.cleaned_data["pw"]
    key = f"login-fail:{_client_ip(request)}:{ident}"
    if cache.get(key, 0) >= MAX_FAILS:
        return JsonResponse({"ok": False, "errors": {
            "__all__": "تعداد تلاش‌های ناموفق زیاد است. ۱۰ دقیقه دیگر دوباره تلاش کنید."}}, status=429)
    user = authenticate(request, username=ident, password=pw)
    if user is None:
        cache.set(key, cache.get(key, 0) + 1, FAIL_WINDOW)
        return JsonResponse({"ok": False, "errors": {"__all__": "ایمیل/موبایل یا رمز عبور اشتباه است"}}, status=400)
    cache.delete(key)
    _start_session(request, user, form.cleaned_data["rem"])
    return JsonResponse({
        "ok": True, "name": user.first_word,
        "message": "با موفقیت وارد شدید. در حال انتقال به فروشگاه…",
        "redirect": safe_next(request, json_body(request).get("next", ""))})


@require_POST
def api_register(request):
    data = json_body(request)
    form = RegisterForm(data)
    if not form.is_valid():
        return JsonResponse({"ok": False, "errors": first_errors(form)}, status=400)
    cd = form.cleaned_data
    user = User(username=cd["mobile"], mobile=cd["mobile"], email=cd["email"], full_name=cd["name"])
    user.set_password(cd["pw"])
    user.save()
    user.backend = "accounts.backends.IdentifierBackend"
    _start_session(request, user, True)
    return JsonResponse({
        "ok": True, "name": user.first_word,
        "message": "حساب شما ساخته شد. در حال انتقال به فروشگاه…",
        "redirect": safe_next(request, data.get("next", ""))})


@require_POST
def logout_view(request):
    logout(request)
    messages.success(request, "از حساب خود خارج شدید.")
    return redirect("shop:home")


# ------------------------------------------------------------- بازیابی رمز عبور
def reset_request(request):
    sent = False
    form = ResetRequestForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        ident = normalize_digits(form.cleaned_data["identifier"].strip())
        user = User.objects.filter(email__iexact=ident, is_active=True).exclude(email="").first()
        if user:
            uid = urlsafe_base64_encode(force_bytes(user.pk))
            link = request.build_absolute_uri(
                reverse("accounts:reset_confirm", args=[uid, default_token_generator.make_token(user)]))
            send_mail(
                "بازیابی رمز عبور خانه‌آرا",
                f"سلام {user.first_word}\nبرای تعیین رمز عبور جدید روی لینک زیر بزنید:\n{link}\n\n"
                "اگر این درخواست از طرف شما نبوده، این ایمیل را نادیده بگیرید.",
                None, [user.email], fail_silently=True)
        sent = True  # پاسخ یکسان، تا وجود یا نبود حساب لو نرود
    return render(request, "accounts/reset_request.html", {"form": form, "sent": sent})


def reset_confirm(request, uidb64, token):
    try:
        user = User.objects.get(pk=int(urlsafe_base64_decode(uidb64).decode()))
    except (ValueError, TypeError, OverflowError, User.DoesNotExist):
        user = None
    if user is None or not default_token_generator.check_token(user, token):
        return render(request, "accounts/reset_confirm.html", {"invalid": True})
    form = SetPasswordForm(user, request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "رمز عبور جدید ثبت شد. اکنون وارد شوید.")
        return redirect("accounts:auth")
    return render(request, "accounts/reset_confirm.html", {"form": form})


# ------------------------------------------------------------------- حساب من
@login_required
def account(request):
    user = request.user
    forms_ = {
        "profile": ProfileForm(instance=user),
        "password": PasswordChangeForm(user),
        "address": AddressForm(initial={"full_name": user.full_name, "mobile": user.mobile}),
    }
    if request.method == "POST":
        action = request.POST.get("action")
        if action == "profile":
            forms_["profile"] = f = ProfileForm(
                request.POST,
                request.FILES,
                instance=user
            )
            if f.is_valid():
                f.save()
                messages.success(request, "اطلاعات شما ذخیره شد.")
                return redirect("accounts:account")
        elif action == "password":
            forms_["password"] = f = PasswordChangeForm(user, request.POST)
            if f.is_valid():
                f.save()
                update_session_auth_hash(request, f.user)
                messages.success(request, "رمز عبور تغییر کرد.")
                return redirect("accounts:account")
        elif action == "address_add":
            forms_["address"] = f = AddressForm(request.POST)
            if f.is_valid():
                addr = f.save(commit=False)
                addr.user = user
                addr.is_default = addr.is_default or not user.addresses.exists()
                addr.save()
                messages.success(request, "آدرس اضافه شد.")
                return redirect("accounts:account")
        elif action in ("address_delete", "address_default"):
            addr = get_object_or_404(Address, pk=request.POST.get("id"), user=user)
            if action == "address_delete":
                addr.delete()
                messages.success(request, "آدرس حذف شد.")
            else:
                addr.is_default = True
                addr.save()
                messages.success(request, "آدرس پیش‌فرض تغییر کرد.")
            return redirect("accounts:account")
    return render(request, "accounts/profile.html", {"forms": forms_, "addresses": user.addresses.all()})
