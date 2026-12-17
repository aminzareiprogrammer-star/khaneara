import json

from django.core import mail
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse

from accounts.models import Address, User
from shop.models import Order, Pack, Payment, Product
from shop.utils import fmt_toman, gregorian_to_jalali


def post_json(client, url, data):
    return client.post(url, json.dumps(data), content_type="application/json")


class BaseCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", verbosity=0)
        cls.sofa = Product.objects.get(name="مبل دو نفره بوکله")
        cls.vase = Product.objects.get(name="گلدان سرامیکی دست‌ساز")

    def register(self, mobile="09121234567", pw="Str0ng-pass!", email=None):
        return post_json(self.client, reverse("accounts:api_register"), {
            "name": "علی رضایی", "mobile": mobile, "email": email or f"u{mobile}@example.com",
            "pw": pw, "pw2": pw, "terms": True})

    def add(self, pid, delta=1, kind="p"):
        return post_json(self.client, reverse("shop:api_cart"), {"kind": kind, "id": pid, "delta": delta}).json()


class UtilsTests(TestCase):
    def test_jalali(self):
        self.assertEqual(gregorian_to_jalali(2026, 12, 10), (1405, 9, 19))
        self.assertEqual(gregorian_to_jalali(2025, 3, 21), (1404, 1, 1))

    def test_toman(self):
        self.assertEqual(fmt_toman(18500000), "۱۸٬۵۰۰٬۰۰۰")


class PagesTests(BaseCase):
    def test_pages_render(self):
        for name in ("shop:home", "accounts:auth", "accounts:reset_request"):
            self.assertEqual(self.client.get(reverse(name)).status_code, 200, name)

    def test_home_embeds_catalog(self):
        r = self.client.get(reverse("shop:home"))
        self.assertContains(r, 'id="boot"')
        names = [p["n"] for p in r.context["boot"]["products"]]
        self.assertIn("مبل دو نفره بوکله", names)
        self.assertEqual(len(r.context["boot"]["packs"]), 6)

    def test_checkout_requires_login(self):
        r = self.client.get(reverse("shop:checkout"))
        self.assertEqual(r.status_code, 302)
        self.assertIn("/auth/", r["Location"])


class AuthTests(BaseCase):
    def test_register_login_logout(self):
        r = self.register()
        self.assertTrue(r.json()["ok"], r.json())
        self.assertEqual(r.json()["name"], "علی")
        self.client.post(reverse("accounts:logout"))
        # ورود با موبایل فارسی‌نویس و با ایمیل
        for ident in ("۰۹۱۲۱۲۳۴۵۶۷", "U09121234567@EXAMPLE.com"):
            r = post_json(self.client, reverse("accounts:api_login"), {"id": ident, "pw": "Str0ng-pass!"})
            self.assertTrue(r.json()["ok"], (ident, r.json()))
            self.client.post(reverse("accounts:logout"))

    def test_validation_errors(self):
        r = post_json(self.client, reverse("accounts:api_register"), {
            "name": "x", "mobile": "123", "pw": "123", "pw2": "1", "terms": False})
        errs = r.json()["errors"]
        self.assertEqual(r.status_code, 400)
        for k in ("name", "mobile", "pw", "terms"):
            self.assertIn(k, errs)

    def test_duplicate_mobile(self):
        self.register()
        self.client.post(reverse("accounts:logout"))
        r = self.register()
        self.assertIn("mobile", r.json()["errors"])

    def test_wrong_password_and_throttle(self):
        self.register()
        self.client.post(reverse("accounts:logout"))
        for _ in range(5):
            r = post_json(self.client, reverse("accounts:api_login"), {"id": "09121234567", "pw": "wrong-pass"})
            self.assertEqual(r.status_code, 400)
        r = post_json(self.client, reverse("accounts:api_login"), {"id": "09121234567", "pw": "Str0ng-pass!"})
        self.assertEqual(r.status_code, 429)

    def test_open_redirect_blocked(self):
        self.register()
        self.client.post(reverse("accounts:logout"))
        r = post_json(self.client, reverse("accounts:api_login"),
                      {"id": "09121234567", "pw": "Str0ng-pass!", "next": "https://evil.example/"})
        self.assertEqual(r.json()["redirect"], "/")

    def test_password_reset(self):
        self.register()
        self.client.post(reverse("accounts:logout"))
        self.client.post(reverse("accounts:reset_request"), {"identifier": "u09121234567@example.com"})
        self.assertEqual(len(mail.outbox), 1)
        link = [l for l in mail.outbox[0].body.split() if l.startswith("http")][0]
        path = link.split("testserver")[1]
        r = self.client.get(path)
        self.assertEqual(r.status_code, 200)
        r = self.client.post(path, {"new_password1": "An0ther-pass!", "new_password2": "An0ther-pass!"})
        self.assertEqual(r.status_code, 302)
        self.assertTrue(User.objects.get(mobile="09121234567").check_password("An0ther-pass!"))


class CartTests(BaseCase):
    def test_guest_cart_and_stock_clamp(self):
        s = self.add(self.sofa.pk, 2)["state"]
        self.assertEqual(s["count"], 2)
        self.assertEqual(s["total"], 2 * self.sofa.price)
        self.sofa.stock = 3
        self.sofa.save()
        r = self.add(self.sofa.pk, 5)
        self.assertEqual(r["state"]["count"], 3)
        self.assertTrue(r["message"])
        s = self.add(self.sofa.pk, -10)["state"]
        self.assertEqual(s["count"], 0)

    def test_pack_discount_in_cart(self):
        pack = Pack.objects.get(name="پک پذیرایی نوردیک")
        s = self.add(pack.pk, 1, kind="k")["state"]
        self.assertEqual(s["lines"][0]["p"], pack.total_price)
        self.assertLess(pack.total_price, pack.raw_total)

    def test_guest_cart_merges_on_login(self):
        self.add(self.vase.pk, 2)
        post_json(self.client, reverse("shop:api_wishlist"), {"product_id": self.sofa.pk})
        self.register()
        r = self.client.get(reverse("shop:home"))
        state = r.context["boot_state"]
        self.assertEqual(state["count"], 2)
        self.assertEqual(state["wish"], [self.sofa.pk])

    def test_wishlist_toggle(self):
        self.register()
        r = post_json(self.client, reverse("shop:api_wishlist"), {"product_id": self.sofa.pk}).json()
        self.assertTrue(r["on"])
        r = post_json(self.client, reverse("shop:api_wishlist"), {"product_id": self.sofa.pk}).json()
        self.assertFalse(r["on"])

    def test_inactive_product_rejected(self):
        self.vase.is_active = False
        self.vase.save()
        r = self.add(self.vase.pk)
        self.assertEqual(r["state"]["count"], 0)


@override_settings(PAYMENT_ALLOW_SANDBOX=True)
class OrderFlowTests(BaseCase):
    ADDR = {"full_name": "علی رضایی", "mobile": "09121234567", "city": "تهران",
            "street": "خیابان ولیعصر", "postal_code": "1234567890", "save_address": "on"}

    def setUp(self):
        self.register()
        self.add(self.sofa.pk, 1)
        self.add(self.vase.pk, 2)

    def test_checkout_page(self):
        r = self.client.get(reverse("shop:checkout"))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "مبل دو نفره بوکله")

    def test_invalid_address_blocks_order(self):
        r = self.client.post(reverse("shop:checkout"), {"payment_method": "cod", "city": "تهران"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(Order.objects.count(), 0)

    def test_cod_order(self):
        before = Product.objects.get(pk=self.sofa.pk).stock
        r = self.client.post(reverse("shop:checkout"), {**self.ADDR, "payment_method": "cod"})
        order = Order.objects.get()
        self.assertRedirects(r, reverse("shop:order_detail", args=[order.code]))
        self.assertEqual(order.status, Order.Status.PROCESSING)
        self.assertEqual(order.subtotal, self.sofa.price + 2 * self.vase.price)
        self.assertEqual(order.total, order.subtotal + order.shipping_cost)
        self.assertEqual(Product.objects.get(pk=self.sofa.pk).stock, before - 1)
        self.assertEqual(Address.objects.filter(user=order.user).count(), 1)
        self.assertEqual(self.client.get(reverse("shop:home")).context["boot_state"]["count"], 0)
        self.assertContains(self.client.get(reverse("shop:order_detail", args=[order.code])), order.code)
        self.assertContains(self.client.get(reverse("shop:orders")), order.code)

    def test_online_payment_success(self):
        r = self.client.post(reverse("shop:checkout"), {**self.ADDR, "payment_method": "online"})
        self.assertEqual(r.status_code, 302)
        self.assertIn("/pay/sandbox/", r["Location"])
        order = Order.objects.get()
        self.assertEqual(order.status, Order.Status.PENDING)
        self.assertEqual(self.client.get(r["Location"]).status_code, 200)
        auth = Payment.objects.get().authority
        r = self.client.get(reverse("shop:pay_callback"), {"Authority": auth, "Status": "OK"})
        self.assertRedirects(r, reverse("shop:order_detail", args=[order.code]))
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.PAID)
        self.assertIsNotNone(order.paid_at)
        # بازگشت دوباره از درگاه چیزی را خراب نمی‌کند
        self.client.get(reverse("shop:pay_callback"), {"Authority": auth, "Status": "OK"})
        self.assertEqual(Payment.objects.filter(status="success").count(), 1)

    def test_online_payment_failed_then_retry_then_cancel_restocks(self):
        stock = Product.objects.get(pk=self.vase.pk).stock
        self.client.post(reverse("shop:checkout"), {**self.ADDR, "payment_method": "online"})
        order = Order.objects.get()
        auth = Payment.objects.get().authority
        self.client.get(reverse("shop:pay_callback"), {"Authority": auth, "Status": "NOK"})
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.PENDING)
        r = self.client.post(reverse("shop:order_pay", args=[order.code]))
        self.assertIn("/pay/sandbox/", r["Location"])
        self.client.post(reverse("shop:order_cancel", args=[order.code]))
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.CANCELLED)
        self.assertEqual(Product.objects.get(pk=self.vase.pk).stock, stock)
        # لغو دوباره موجودی را دوباره زیاد نمی‌کند
        self.client.post(reverse("shop:order_cancel", args=[order.code]))
        self.assertEqual(Product.objects.get(pk=self.vase.pk).stock, stock)

    def test_insufficient_stock_blocks_order(self):
        Product.objects.filter(pk=self.vase.pk).update(stock=1)
        r = self.client.post(reverse("shop:checkout"), {**self.ADDR, "payment_method": "cod"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(Order.objects.count(), 0)
        self.assertEqual(Product.objects.get(pk=self.sofa.pk).stock, 10)  # rollback کامل

    def test_pack_order_uses_discount(self):
        post_json(self.client, reverse("shop:api_cart_clear"), {})
        pack = Pack.objects.get(name="پک آرامش اتاق خواب")
        self.add(pack.pk, 1, kind="k")
        self.client.post(reverse("shop:checkout"), {**self.ADDR, "payment_method": "cod"})
        order = Order.objects.get()
        self.assertEqual(order.subtotal, pack.total_price)
        self.assertEqual(order.items.count(), 3)

    def test_other_user_cannot_see_order(self):
        self.client.post(reverse("shop:checkout"), {**self.ADDR, "payment_method": "cod"})
        code = Order.objects.get().code
        self.client.post(reverse("accounts:logout"))
        self.register(mobile="09129999999")
        self.assertEqual(self.client.get(reverse("shop:order_detail", args=[code])).status_code, 404)

    def test_account_page(self):
        r = self.client.get(reverse("accounts:account"))
        self.assertEqual(r.status_code, 200)
        r = self.client.post(reverse("accounts:account"), {
            "action": "address_add", "title": "خانه", "full_name": "علی", "mobile": "09121234567",
            "city": "تهران", "street": "x", "postal_code": "1234567890"})
        self.assertEqual(r.status_code, 302)
        self.assertTrue(Address.objects.get().is_default)


class SandboxLockedTests(BaseCase):
    """در production (DEBUG=False) بدون پرچم صریح، درگاه آزمایشی کار نمی‌کند."""

    def test_sandbox_disabled_by_default(self):
        self.register()
        self.add(self.sofa.pk)
        r = self.client.post(reverse("shop:checkout"), {
            "full_name": "ع", "mobile": "09121234567", "city": "تهران", "street": "x",
            "postal_code": "1234567890", "payment_method": "online"})
        order = Order.objects.get()
        self.assertRedirects(r, reverse("shop:order_detail", args=[order.code]))
        self.assertEqual(self.client.get("/pay/sandbox/abc/").status_code, 404)
        self.assertEqual(order.status, Order.Status.PENDING)
