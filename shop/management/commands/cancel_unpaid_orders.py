from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from shop.models import Order


class Command(BaseCommand):
    help = "سفارش‌های پرداخت‌نشده قدیمی را لغو و موجودی را برمی‌گرداند (با cron اجرا شود)."

    def add_arguments(self, parser):
        parser.add_argument("--hours", type=int, default=24)

    def handle(self, *args, **opts):
        cutoff = timezone.now() - timedelta(hours=opts["hours"])
        stale = Order.objects.filter(status=Order.Status.PENDING,
                                     payment_method=Order.PayMethod.ONLINE, created_at__lt=cutoff)
        n = sum(1 for o in stale if o.cancel())
        self.stdout.write(self.style.SUCCESS(f"{n} سفارش لغو شد."))
