import secrets

from django.conf import settings
from django.core.validators import MaxValueValidator
from django.db import models, transaction
from django.db.models import F, Q
from django.utils import timezone


# ------------------------------------------------------------------ انتخاب‌ها
class Style(models.TextChoices):
    MINIMAL = "minimal", "مینیمال"
    MODERN = "modern", "مدرن"
    SCANDI = "scandi", "اسکاندیناوی"
    CLASSIC = "classic", "کلاسیک"


class Room(models.TextChoices):
    LIVING = "living", "پذیرایی"
    BEDROOM = "bedroom", "اتاق خواب"
    KITCHEN = "kitchen", "آشپزخانه"
    OFFICE = "office", "اتاق کار"
    Multi = "multi", "چند فضایی"


class Color(models.TextChoices):
    CREAM = "cream", "کرم"
    GREEN = "green", "سبز"
    GRAY = "gray", "خاکستری"
    BROWN = "brown", "قهوه‌ای"
    BLACK = "black", "مشکی"


COLOR_HEX = {
    Color.CREAM: "#EADFC8", Color.GREEN: "#CCD4B8", Color.GRAY: "#D9D5CE",
    Color.BROWN: "#D6BC9F", Color.BLACK: "#BDB5A8",
}


class Icon(models.TextChoices):
    SOFA = "sofa", "مبل"
    LAMP = "lamp", "چراغ"
    VASE = "vase", "گلدان / ظرف"
    RUG = "rug", "فرش / پرده"
    CHAIR = "chair", "صندلی"
    TABLE = "table", "میز"
    MIRROR = "mirror", "آینه"
    PLANT = "plant", "گیاه"


# ------------------------------------------------------------------ کاتالوگ
class Seller(models.Model):
    name = models.CharField("نام", max_length=120)
    city = models.CharField("شهر", max_length=60)
    rating = models.DecimalField("امتیاز", max_digits=2, decimal_places=1, default=4.5)
    shipping_time = models.CharField("زمان ارسال", max_length=60, default="۲ تا ۴ روز")
    is_active = models.BooleanField("فعال", default=True)

    class Meta:
        verbose_name = "فروشنده"
        verbose_name_plural = "فروشندگان"
        ordering = ["id"]

    def __str__(self):
        return self.name


class Category(models.Model):
    name = models.CharField("نام", max_length=80, unique=True)
    position = models.PositiveSmallIntegerField("ترتیب", default=0)

    class Meta:
        verbose_name = "دسته‌بندی"
        verbose_name_plural = "دسته‌بندی‌ها"
        ordering = ["position", "id"]

    def __str__(self):
        return self.name


class ProductQuerySet(models.QuerySet):
    def available(self):
        return self.filter(is_active=True, seller__is_active=True)


class Product(models.Model):
    name = models.CharField("نام", max_length=160)
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name="products", verbose_name="دسته")
    seller = models.ForeignKey(Seller, on_delete=models.PROTECT, related_name="products", verbose_name="فروشنده")
    price = models.PositiveBigIntegerField("قیمت (تومان)")
    style = models.CharField("سبک", max_length=20, choices=Style.choices)
    room = models.CharField("فضا", max_length=20, choices=Room.choices)
    color = models.CharField("رنگ", max_length=20, choices=Color.choices)
    icon = models.CharField("آیکون", max_length=20, choices=Icon.choices, default=Icon.SOFA)
    stock = models.PositiveIntegerField("موجودی", default=10)
    is_active = models.BooleanField("فعال", default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    image = models.ImageField(
        "تصویر اصلی",
        upload_to="products/",
        blank=True,
        null=True,
    )
    objects = ProductQuerySet.as_manager()

    class Meta:
        verbose_name = "محصول"
        verbose_name_plural = "محصولات"
        ordering = ["id"]

    def __str__(self):
        return self.name


class PackQuerySet(models.QuerySet):
    def available(self):
        """پک‌های فعالی که همه اقلامشان در دسترس‌اند."""
        bad = Product.objects.filter(Q(is_active=False) | Q(seller__is_active=False))
        return (self.filter(is_active=True, packitems__isnull=False)
                .exclude(packitems__product__in=bad).distinct())


class Pack(models.Model):
    name = models.CharField("نام", max_length=160)
    style = models.CharField("سبک", max_length=20, choices=Style.choices)
    room = models.CharField("فضا", max_length=20, choices=Room.choices)
    color = models.CharField("رنگ غالب", max_length=20, choices=Color.choices)
    discount_percent = models.PositiveSmallIntegerField(
        "تخفیف پک (٪)", default=8, validators=[MaxValueValidator(90)])
    is_active = models.BooleanField("فعال", default=True)

    objects = PackQuerySet.as_manager()

    class Meta:
        verbose_name = "پک دکوراسیون"
        verbose_name_plural = "پک‌های دکوراسیون"
        ordering = ["id"]

    def __str__(self):
        return self.name

    def products(self):
        return [pi.product for pi in self.packitems.all()]

    def unit_price(self, product):
        """قیمت یک قلم پس از تخفیف پک (محاسبه عدد صحیح)."""
        return product.price * (100 - self.discount_percent) // 100

    @property
    def raw_total(self):
        return sum(p.price for p in self.products())

    @property
    def total_price(self):
        return sum(self.unit_price(p) for p in self.products())

    @property
    def stock(self):
        items = self.products()
        return min((p.stock for p in items), default=0)


class PackItem(models.Model):
    pack = models.ForeignKey(Pack, on_delete=models.CASCADE, related_name="packitems")
    product = models.ForeignKey(Product, on_delete=models.CASCADE, verbose_name="محصول")
    position = models.PositiveSmallIntegerField("ترتیب", default=0)

    class Meta:
        verbose_name = "قلم پک"
        verbose_name_plural = "اقلام پک"
        ordering = ["position", "id"]
        constraints = [models.UniqueConstraint(fields=["pack", "product"], name="uniq_pack_product")]


# ------------------------------------------------------------------ سبد و علاقه‌مندی
class CartProductLine(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="cart_products")
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    quantity = models.PositiveSmallIntegerField(default=1)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["user", "product"], name="uniq_cart_product")]


class CartPackLine(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="cart_packs")
    pack = models.ForeignKey(Pack, on_delete=models.CASCADE)
    quantity = models.PositiveSmallIntegerField(default=1)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["user", "pack"], name="uniq_cart_pack")]


class WishlistItem(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="wishlist")
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-id"]
        constraints = [models.UniqueConstraint(fields=["user", "product"], name="uniq_wish_product")]


class ProductComment(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="comments", verbose_name="محصول")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="product_comments",
                             verbose_name="کاربر")
    text = models.TextField("متن نظر", max_length=1000)
    is_approved = models.BooleanField("نمایش داده شود", default=True)
    created_at = models.DateTimeField("تاریخ ثبت", auto_now_add=True)

    class Meta:
        verbose_name = "نظر محصول"
        verbose_name_plural = "نظرات محصولات"
        ordering = ["-created_at", "-id"]

    def __str__(self):
        return f"{self.user} ← {self.product}"


# ------------------------------------------------------------------ سفارش
_CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def generate_order_code():
    while True:
        code = "KH-" + "".join(secrets.choice(_CODE_ALPHABET) for _ in range(8))
        if not Order.objects.filter(code=code).exists():
            return code


class Order(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "در انتظار پرداخت"
        PAID = "paid", "پرداخت‌شده"
        PROCESSING = "processing", "در حال آماده‌سازی"
        SHIPPED = "shipped", "ارسال‌شده"
        DELIVERED = "delivered", "تحویل‌شده"
        CANCELLED = "cancelled", "لغوشده"

    class PayMethod(models.TextChoices):
        ONLINE = "online", "پرداخت آنلاین"
        COD = "cod", "پرداخت در محل"

    code = models.CharField("کد پیگیری", max_length=16, unique=True, default=generate_order_code, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="orders",
                             verbose_name="کاربر")
    status = models.CharField("وضعیت", max_length=20, choices=Status.choices, default=Status.PENDING)
    payment_method = models.CharField("روش پرداخت", max_length=10, choices=PayMethod.choices)

    full_name = models.CharField("نام گیرنده", max_length=120)
    mobile = models.CharField("موبایل", max_length=11)
    city = models.CharField("شهر", max_length=60)
    street = models.TextField("نشانی")
    postal_code = models.CharField("کد پستی", max_length=10)
    note = models.CharField("توضیحات", max_length=500, blank=True)

    subtotal = models.PositiveBigIntegerField("جمع اقلام (تومان)")
    shipping_cost = models.PositiveBigIntegerField("هزینه ارسال (تومان)", default=0)
    total = models.PositiveBigIntegerField("مبلغ قابل پرداخت (تومان)")

    created_at = models.DateTimeField("تاریخ ثبت", auto_now_add=True)
    paid_at = models.DateTimeField("تاریخ پرداخت", null=True, blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "سفارش"
        verbose_name_plural = "سفارش‌ها"
        ordering = ["-id"]

    def __str__(self):
        return self.code

    @property
    def can_pay(self):
        return self.status == self.Status.PENDING and self.payment_method == self.PayMethod.ONLINE

    @property
    def can_cancel(self):
        return self.status == self.Status.PENDING or (
            self.status == self.Status.PROCESSING and self.payment_method == self.PayMethod.COD)

    @transaction.atomic
    def cancel(self):
        """لغو سفارش و برگرداندن موجودی انبار. اگر لغو شد True برمی‌گرداند."""
        order = Order.objects.select_for_update().get(pk=self.pk)
        if order.status in (self.Status.CANCELLED, self.Status.DELIVERED):
            return False
        for it in order.items.exclude(product__isnull=True):
            Product.objects.filter(pk=it.product_id).update(stock=F("stock") + it.quantity)
        order.status = self.Status.CANCELLED
        order.cancelled_at = timezone.now()
        order.save(update_fields=["status", "cancelled_at"])
        self.status, self.cancelled_at = order.status, order.cancelled_at
        return True


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey(Product, on_delete=models.SET_NULL, null=True, blank=True)
    product_name = models.CharField("محصول", max_length=160)
    seller_name = models.CharField("فروشنده", max_length=120, blank=True)
    pack_name = models.CharField("پک", max_length=160, blank=True)
    icon = models.CharField(max_length=20, blank=True)
    color = models.CharField(max_length=20, blank=True)
    unit_price = models.PositiveBigIntegerField("قیمت واحد")
    quantity = models.PositiveSmallIntegerField("تعداد")

    class Meta:
        verbose_name = "قلم سفارش"
        verbose_name_plural = "اقلام سفارش"

    @property
    def line_total(self):
        return self.unit_price * self.quantity


class Payment(models.Model):
    class Status(models.TextChoices):
        INIT = "init", "در انتظار"
        SUCCESS = "success", "موفق"
        FAILED = "failed", "ناموفق"

    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="payments")
    gateway = models.CharField("درگاه", max_length=20)
    amount = models.PositiveBigIntegerField("مبلغ (تومان)")
    authority = models.CharField(max_length=64, blank=True, db_index=True)
    ref_id = models.CharField("شماره ارجاع", max_length=64, blank=True)
    status = models.CharField("وضعیت", max_length=10, choices=Status.choices, default=Status.INIT)
    created_at = models.DateTimeField(auto_now_add=True)
    verified_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "پرداخت"
        verbose_name_plural = "پرداخت‌ها"
        ordering = ["-id"]
