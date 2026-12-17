from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    full_name = models.CharField("نام و نام خانوادگی", max_length=120, blank=True)
    mobile = models.CharField("شماره موبایل", max_length=12, unique=True, null=True, blank=True)
    profile_image = models.ImageField(
        "تصویر پروفایل",
        upload_to="profiles/",
        blank=True,
        null=True
    )

    class Meta:
        verbose_name = "کاربر"
        verbose_name_plural = "کاربران"

    def __str__(self):
        return self.full_name or self.mobile or self.username

    @property
    def first_word(self):
        name = (self.full_name or self.username or "").split()
        return name[0] if name else ""


class Address(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="addresses")
    title = models.CharField("عنوان", max_length=40, blank=True, help_text="مثلاً خانه یا محل کار")
    full_name = models.CharField("نام گیرنده", max_length=120)
    mobile = models.CharField("موبایل گیرنده", max_length=11)
    city = models.CharField("شهر", max_length=60)
    street = models.TextField("نشانی کامل")
    postal_code = models.CharField("کد پستی", max_length=10)
    is_default = models.BooleanField("پیش‌فرض", default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "آدرس"
        verbose_name_plural = "آدرس‌ها"
        ordering = ["-is_default", "-id"]

    def __str__(self):
        return f"{self.full_name} — {self.city}"

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        if self.is_default:
            Address.objects.filter(user=self.user).exclude(pk=self.pk).update(is_default=False)
