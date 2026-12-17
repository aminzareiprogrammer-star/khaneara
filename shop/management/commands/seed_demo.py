from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from accounts.models import User
from shop.models import Category, Color, Icon, Pack, PackItem, Product, Room, Seller, Style

SELLERS = [
    (1, "کارگاه چوب‌آرا", "اصفهان", "4.8", "۲ تا ۴ روز"),
    (2, "گالری نیلوفر", "تهران", "4.7", "۱ تا ۳ روز"),
    (3, "خانه روشن", "شیراز", "4.9", "۳ تا ۵ روز"),
]
CATS = ["مبلمان", "روشنایی", "لوازم تزئینی", "فرش و پرده"]
S, R, C, I = Style, Room, Color, Icon
# id, نام، دسته، قیمت، سبک، فضا، رنگ، فروشنده، آیکون
PRODUCTS = [
    (1, "مبل دو نفره بوکله", 0, 18500000, S.SCANDI, R.LIVING, C.CREAM, 1, I.SOFA),
    (2, "آباژور ایستاده برنجی", 1, 3200000, S.MODERN, R.LIVING, C.BROWN, 2, I.LAMP),
    (3, "گلدان سرامیکی دست‌ساز", 2, 1100000, S.MINIMAL, R.LIVING, C.CREAM, 2, I.VASE),
    (4, "فرش طرح ماسه‌ای", 3, 9800000, S.MINIMAL, R.BEDROOM, C.CREAM, 3, I.RUG),
    (5, "صندلی راحتی چوب گردو", 0, 7400000, S.CLASSIC, R.OFFICE, C.BROWN, 1, I.CHAIR),
    (6, "میز عسلی مرمرین", 0, 4200000, S.MODERN, R.LIVING, C.GRAY, 1, I.TABLE),
    (7, "آینه قدی بیضی", 2, 5600000, S.MODERN, R.BEDROOM, C.BLACK, 2, I.MIRROR),
    (8, "گیاه زامیفولیا با گلدان", 2, 1600000, S.SCANDI, R.OFFICE, C.GREEN, 2, I.PLANT),
    (9, "چراغ مطالعه رومیزی", 1, 1900000, S.MINIMAL, R.OFFICE, C.BLACK, 3, I.LAMP),
    (10, "پرده کتان دولایه", 3, 4800000, S.SCANDI, R.BEDROOM, C.CREAM, 3, I.RUG),
    (11, "میز کار چوب روکش‌دار", 0, 8900000, S.MINIMAL, R.OFFICE, C.BROWN, 1, I.TABLE),
    (12, "چراغ آویز حصیری", 1, 2700000, S.SCANDI, R.KITCHEN, C.BROWN, 2, I.LAMP),
    (13, "صندلی بار فلزی", 0, 3900000, S.MODERN, R.KITCHEN, C.BLACK, 1, I.CHAIR),
    (14, "ست ظروف سرامیکی", 2, 2400000, S.MINIMAL, R.KITCHEN, C.GRAY, 3, I.VASE),
]
PACKS = [
    ("پک پذیرایی نوردیک", S.SCANDI, R.LIVING, C.CREAM, [1, 3, 2]),
    ("پک آرامش اتاق خواب", S.MINIMAL, R.BEDROOM, C.CREAM, [4, 7, 10]),
    ("پک اتاق کار گرم", S.CLASSIC, R.OFFICE, C.BROWN, [5, 11, 9, 8]),
    ("پک پذیرایی مدرن", S.MODERN, R.LIVING, C.GRAY, [6, 2, 3, 7]),
    ("پک آشپزخانه مینیمال", S.MINIMAL, R.KITCHEN, C.GRAY, [13, 12, 14]),
    ("پک خواب اسکاندیناوی", S.SCANDI, R.BEDROOM, C.GREEN, [10, 8, 4]),
]


class Command(BaseCommand):
    help = "داده‌های نمونه فروشگاه (همان محصولات و پک‌های فرانت) را می‌سازد. چندبار اجرا بی‌خطر است."

    def add_arguments(self, parser):
        parser.add_argument("--demo-user", action="store_true",
                            help="کاربر آزمایشی 09120000000 / demo12345 (فقط در DEBUG)")

    def handle(self, *args, **opts):
        sellers = {}
        for sid, name, city, rating, ship in SELLERS:
            sellers[sid], _ = Seller.objects.get_or_create(
                name=name, defaults={"city": city, "rating": rating, "shipping_time": ship})
        cats = [Category.objects.get_or_create(name=n, defaults={"position": i})[0] for i, n in enumerate(CATS)]
        prods = {}
        for pid, name, ci, price, style, room, color, sid, icon in PRODUCTS:
            prods[pid], _ = Product.objects.get_or_create(name=name, defaults={
                "category": cats[ci], "seller": sellers[sid], "price": price,
                "style": style, "room": room, "color": color, "icon": icon, "stock": 10})
        for name, style, room, color, ids in PACKS:
            pack, created = Pack.objects.get_or_create(
                name=name, defaults={"style": style, "room": room, "color": color, "discount_percent": 8})
            if created:
                PackItem.objects.bulk_create(
                    [PackItem(pack=pack, product=prods[i], position=n) for n, i in enumerate(ids)])
        self.stdout.write(self.style.SUCCESS(
            f"{Seller.objects.count()} فروشنده، {Product.objects.count()} محصول، {Pack.objects.count()} پک."))

        if opts["demo_user"]:
            if not settings.DEBUG:
                raise CommandError("کاربر آزمایشی فقط در حالت DEBUG ساخته می‌شود.")
            if not User.objects.filter(mobile="09120000000").exists():
                u = User(username="09120000000", mobile="09120000000", full_name="کاربر آزمایشی")
                u.set_password("demo12345")
                u.save()
            self.stdout.write("کاربر آزمایشی: 09120000000 / demo12345")
