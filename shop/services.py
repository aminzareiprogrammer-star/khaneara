from collections import Counter

from django.db import transaction
from django.db.models import F

from .cart import clear_cart, compute_totals, load_cart, resolve_lines
from .models import Order, OrderItem, Product


class OrderError(Exception):
    pass


@transaction.atomic
def create_order(request, user, data):
    """از روی سبد فعلی سفارش می‌سازد و موجودی را کم می‌کند.

    کاهش موجودی با یک UPDATE شرطی انجام می‌شود (stock >= تعداد)،
    بنابراین حتی با درخواست‌های همزمان موجودی منفی نمی‌شود.
    """
    lines = resolve_lines(load_cart(request))
    if not lines:
        raise OrderError("سبد خرید شما خالی است.")

    items, need = [], Counter()
    for l in lines:
        if l["kind"] == "p":
            p = l["obj"]
            items.append((p, "", p.price, l["qty"]))
            need[p.pk] += l["qty"]
        else:
            pack = l["obj"]
            for p in pack.products():
                items.append((p, pack.name, pack.unit_price(p), l["qty"]))
                need[p.pk] += l["qty"]

    names = {p.pk: p.name for p, *_ in items}
    for pid, qty in need.items():
        updated = Product.objects.filter(pk=pid, is_active=True, stock__gte=qty).update(stock=F("stock") - qty)
        if not updated:
            raise OrderError(f"موجودی «{names[pid]}» برای تعداد درخواستی کافی نیست.")

    t = compute_totals(lines)
    order = Order.objects.create(
        user=user,
        status=(Order.Status.PENDING if data["payment_method"] == Order.PayMethod.ONLINE
                else Order.Status.PROCESSING),
        payment_method=data["payment_method"],
        full_name=data["full_name"], mobile=data["mobile"], city=data["city"],
        street=data["street"], postal_code=data["postal_code"], note=data.get("note", ""),
        subtotal=t["subtotal"], shipping_cost=t["shipping"], total=t["total"],
    )
    OrderItem.objects.bulk_create([
        OrderItem(order=order, product=p, product_name=p.name, seller_name=p.seller.name,
                  pack_name=pack_name, icon=p.icon, color=p.color, unit_price=unit, quantity=q)
        for p, pack_name, unit, q in items])
    clear_cart(request)
    return order
