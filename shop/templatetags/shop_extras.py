from django import template
from django.utils import timezone

from ..models import COLOR_HEX, Color
from ..utils import fmt_toman, gregorian_to_jalali, to_fa

register = template.Library()


@register.filter
def fa(value):
    return to_fa(value)


@register.filter
def toman(value):
    try:
        return fmt_toman(value)
    except (TypeError, ValueError):
        return ""


def _local(value):
    return timezone.localtime(value) if timezone.is_aware(value) else value


@register.filter
def jdate(value):
    if not value:
        return ""
    v = _local(value)
    y, m, d = gregorian_to_jalali(v.year, v.month, v.day)
    return to_fa(f"{y}/{m:02d}/{d:02d}")


@register.filter
def jdatetime(value):
    if not value:
        return ""
    v = _local(value)
    return f"{jdate(v)} — {to_fa(v.strftime('%H:%M'))}"


@register.filter
def color_hex(value):
    try:
        return COLOR_HEX[Color(value)]
    except ValueError:
        return "#EADFC8"
