"""لایه درگاه پرداخت.

دو درگاه پیاده‌سازی شده:
  - sandbox  : درگاه آزمایشی داخلی (برای توسعه و تست)
  - zarinpal : زرین‌پال (REST v4)؛ با PAYMENT_GATEWAY=zarinpal فعال می‌شود
برای افزودن درگاه دیگر یک کلاس با دو متد request و verify بنویسید.
"""
import json
import secrets
import urllib.error
import urllib.request

from django.conf import settings
from django.db import transaction
from django.urls import reverse
from django.utils import timezone

from .models import Order, Payment


class GatewayError(Exception):
    pass


class SandboxGateway:
    name = "sandbox"

    def request(self, payment, callback_url):
        payment.authority = secrets.token_hex(16)
        payment.save(update_fields=["authority"])
        return reverse("shop:pay_sandbox", args=[payment.authority])

    def verify(self, payment, params):
        return secrets.token_hex(6).upper()  # شماره ارجاع آزمایشی


class ZarinpalGateway:
    name = "zarinpal"

    @property
    def _base(self):
        host = "sandbox.zarinpal.com" if settings.ZARINPAL_SANDBOX else "api.zarinpal.com"
        return f"https://{host}/pg/v4/payment"

    def _post(self, path, payload):
        req = urllib.request.Request(
            f"{self._base}/{path}.json", data=json.dumps(payload).encode(),
            headers={"Content-Type": "application/json", "Accept": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=15) as r:
                return json.loads(r.read().decode())
        except (urllib.error.URLError, ValueError, TimeoutError) as e:
            raise GatewayError("ارتباط با درگاه پرداخت برقرار نشد.") from e

    def request(self, payment, callback_url):
        res = self._post("request", {
            "merchant_id": settings.ZARINPAL_MERCHANT_ID,
            "amount": payment.amount * 10,  # تومان → ریال
            "callback_url": callback_url,
            "description": f"سفارش {payment.order.code}",
        })
        data = res.get("data") or {}
        if data.get("code") != 100 or not data.get("authority"):
            raise GatewayError("درگاه پرداخت درخواست را نپذیرفت.")
        payment.authority = data["authority"]
        payment.save(update_fields=["authority"])
        host = "sandbox.zarinpal.com" if settings.ZARINPAL_SANDBOX else "www.zarinpal.com"
        return f"https://{host}/pg/StartPay/{payment.authority}"

    def verify(self, payment, params):
        res = self._post("verify", {
            "merchant_id": settings.ZARINPAL_MERCHANT_ID,
            "amount": payment.amount * 10, "authority": payment.authority})
        data = res.get("data") or {}
        if data.get("code") not in (100, 101):
            raise GatewayError("پرداخت توسط درگاه تأیید نشد.")
        return str(data.get("ref_id", ""))


def get_gateway(name=None):
    if (name or settings.PAYMENT_GATEWAY) == "zarinpal":
        return ZarinpalGateway()
    return SandboxGateway()


def sandbox_allowed():
    return settings.DEBUG or settings.PAYMENT_ALLOW_SANDBOX


def start_payment(request, order):
    """پرداخت جدید می‌سازد و آدرس هدایت کاربر به درگاه را برمی‌گرداند."""
    gw = get_gateway()
    if gw.name == "sandbox" and not sandbox_allowed():
        raise GatewayError("درگاه آزمایشی در این محیط فعال نیست.")
    payment = Payment.objects.create(order=order, gateway=gw.name, amount=order.total)
    try:
        return gw.request(payment, request.build_absolute_uri(reverse("shop:pay_callback")))
    except GatewayError:
        payment.status = Payment.Status.FAILED
        payment.save(update_fields=["status"])
        raise


def finalize_payment(authority, gateway_ok, params):
    """بازگشت از درگاه. خروجی: (payment, موفق؟). چندبار صدا زدن بی‌خطر است."""
    with transaction.atomic():
        payment = Payment.objects.select_for_update().select_related("order").filter(authority=authority).first()
        if payment is None:
            return None, False
        if payment.status == Payment.Status.SUCCESS:
            return payment, True
        order = payment.order
        if order.status != Order.Status.PENDING:
            return payment, False
        if not gateway_ok:
            payment.status = Payment.Status.FAILED
            payment.save(update_fields=["status"])
            return payment, False
        gw = get_gateway(payment.gateway)
        try:
            if gw.name == "sandbox" and not sandbox_allowed():
                raise GatewayError("درگاه آزمایشی فعال نیست.")
            ref = gw.verify(payment, params)
        except GatewayError:
            payment.status = Payment.Status.FAILED
            payment.save(update_fields=["status"])
            return payment, False
        now = timezone.now()
        payment.status, payment.ref_id, payment.verified_at = Payment.Status.SUCCESS, ref, now
        payment.save(update_fields=["status", "ref_id", "verified_at"])
        order.status, order.paid_at = Order.Status.PAID, now
        order.save(update_fields=["status", "paid_at"])
        return payment, True
