"""سبد خرید و علاقه‌مندی‌ها.

مهمان‌ها: داده در session. کاربران واردشده: داده در دیتابیس.
هنگام ورود، سبد مهمان با سبد کاربر ادغام می‌شود.
سبد = {"p": {product_id: qty}, "k": {pack_id: qty}}
"""
from django.conf import settings
from django.db import transaction

from .models import (COLOR_HEX, CartPackLine, CartProductLine, Color, Pack, Product, WishlistItem)

SESSION_CART, SESSION_WISH = "cart", "wish"


def max_qty():
    return settings.SHOP["MAX_QTY_PER_LINE"]


def _empty():
    return {"p": {}, "k": {}}


def _int(v):
    try:
        return int(v)
    except (TypeError, ValueError):
        return None


def _session_cart(session):
    raw = session.get(SESSION_CART) or {}
    cart = _empty()
    for kind in ("p", "k"):
        for key, qty in (raw.get(kind) or {}).items():
            i, q = _int(key), _int(qty)
            if i is not None and q and q > 0:
                cart[kind][i] = min(q, max_qty())
    return cart


def _store_session(session, cart):
    session[SESSION_CART] = {k: {str(i): q for i, q in v.items()} for k, v in cart.items()}
    session.modified = True


def _db_cart(user):
    cart = _empty()
    for pid, q in CartProductLine.objects.filter(user=user).values_list("product_id", "quantity"):
        cart["p"][pid] = q
    for kid, q in CartPackLine.objects.filter(user=user).values_list("pack_id", "quantity"):
        cart["k"][kid] = q
    return cart


def _store_db(user, cart):
    with transaction.atomic():
        CartProductLine.objects.filter(user=user).delete()
        CartPackLine.objects.filter(user=user).delete()
        CartProductLine.objects.bulk_create(
            [CartProductLine(user=user, product_id=i, quantity=q) for i, q in cart["p"].items()])
        CartPackLine.objects.bulk_create(
            [CartPackLine(user=user, pack_id=i, quantity=q) for i, q in cart["k"].items()])


def load_cart(request):
    if request.user.is_authenticated:
        return _db_cart(request.user)
    return _session_cart(request.session)


def save_cart(request, cart):
    if request.user.is_authenticated:
        _store_db(request.user, cart)
    else:
        _store_session(request.session, cart)


def clear_cart(request):
    save_cart(request, _empty())


def cart_change(request, kind, obj_id, delta=None, qty=None):
    """تغییر تعداد یک خط سبد. خروجی: (cart, message)."""
    kind = "k" if kind == "k" else "p"
    cart = load_cart(request)
    if kind == "p":
        obj = Product.objects.available().filter(pk=obj_id).first()
        limit = obj.stock if obj else 0
    else:
        obj = Pack.objects.available().prefetch_related("packitems__product").filter(pk=obj_id).first()
        limit = obj.stock if obj else 0
    if obj is None:
        cart[kind].pop(obj_id, None)
        save_cart(request, cart)
        return cart, "این مورد دیگر در دسترس نیست."
    new = qty if qty is not None else cart[kind].get(obj_id, 0) + delta
    new, msg = max(0, min(new, max_qty())), ""
    if new > limit:
        new = limit
        msg = "موجودی کافی نیست." if limit else "این مورد ناموجود است."
    if new > 0:
        cart[kind][obj_id] = new
    else:
        cart[kind].pop(obj_id, None)
    save_cart(request, cart)
    return cart, msg


def resolve_lines(cart):
    """خطوط معتبر سبد با قیمت‌های سمت سرور (آیتم‌های غیرفعال حذف می‌شوند)."""
    lines = []
    products = Product.objects.available().select_related("seller").filter(pk__in=cart["p"]).order_by("id")
    for p in products:
        q = cart["p"][p.pk]
        lines.append({"kind": "p", "obj": p, "qty": q, "name": p.name, "unit": p.price, "total": p.price * q})
    packs = Pack.objects.available().prefetch_related("packitems__product__seller").filter(pk__in=cart["k"]).order_by("id")
    for k in packs:
        q = cart["k"][k.pk]
        unit = k.total_price
        lines.append({"kind": "k", "obj": k, "qty": q, "name": k.name, "unit": unit, "total": unit * q})
    return lines


def compute_totals(lines):
    subtotal = sum(l["total"] for l in lines)
    s = settings.SHOP
    shipping = 0 if (not subtotal or subtotal >= s["FREE_SHIPPING_OVER"]) else s["SHIPPING_FLAT"]
    return {"subtotal": subtotal, "shipping": shipping, "total": subtotal + shipping,
            "count": sum(l["qty"] for l in lines)}


# ---------------------------------------------------------------- علاقه‌مندی
def load_wish(request):
    if request.user.is_authenticated:
        ids = list(WishlistItem.objects.filter(user=request.user).values_list("product_id", flat=True))
    else:
        ids = [i for i in (_int(x) for x in request.session.get(SESSION_WISH, [])) if i is not None]
    ok = set(Product.objects.available().filter(pk__in=ids).values_list("pk", flat=True))
    return [i for i in ids if i in ok]


def toggle_wish(request, product_id):
    """وضعیت جدید را برمی‌گرداند (True = اضافه شد). None اگر محصول وجود ندارد."""
    if not Product.objects.available().filter(pk=product_id).exists():
        return None
    if request.user.is_authenticated:
        obj, created = WishlistItem.objects.get_or_create(user=request.user, product_id=product_id)
        if not created:
            obj.delete()
        return created
    ids = [i for i in (_int(x) for x in request.session.get(SESSION_WISH, [])) if i is not None]
    on = product_id not in ids
    ids = ids + [product_id] if on else [i for i in ids if i != product_id]
    request.session[SESSION_WISH] = ids
    return on


# ---------------------------------------------------------------- ادغام هنگام ورود
def snapshot_guest_state(request):
    return {"cart": _session_cart(request.session),
            "wish": [i for i in (_int(x) for x in request.session.get(SESSION_WISH, [])) if i is not None]}


def merge_guest_state(request, user, guest):
    cart = _db_cart(user)
    for kind in ("p", "k"):
        for i, q in guest["cart"][kind].items():
            cart[kind][i] = min(cart[kind].get(i, 0) + q, max_qty())
    # فقط موارد موجود در دیتابیس
    cart["p"] = {i: q for i, q in cart["p"].items() if Product.objects.filter(pk=i).exists()}
    cart["k"] = {i: q for i, q in cart["k"].items() if Pack.objects.filter(pk=i).exists()}
    _store_db(user, cart)
    for pid in Product.objects.filter(pk__in=guest["wish"]).values_list("pk", flat=True):
        WishlistItem.objects.get_or_create(user=user, product_id=pid)
    request.session.pop(SESSION_CART, None)
    request.session.pop(SESSION_WISH, None)


# ---------------------------------------------------------------- وضعیت برای فرانت
def build_state(request):
    cart = load_cart(request)
    lines = resolve_lines(cart)
    out = []
    for l in lines:
        o = l["obj"]
        if l["kind"] == "p":
            icon, color = o.icon, o.color
            img = o.image.url if o.image else ""
        else:
            items = o.products()
            icon, color = (items[0].icon if items else "sofa"), o.color
            img = next((i.image.url for i in items if i.image), "")
        out.append({"kind": l["kind"], "id": o.pk, "n": l["name"], "p": l["unit"], "q": l["qty"],
                    "c": COLOR_HEX.get(Color(color), "#EADFC8"), "ic": icon, "img": img})
    wish_ids = load_wish(request)
    by_id = {p.pk: p for p in Product.objects.available().filter(pk__in=wish_ids)}
    wish_items = [{"id": i, "n": by_id[i].name, "p": by_id[i].price, "ic": by_id[i].icon,
                   "img": by_id[i].image.url if by_id[i].image else "",
                   "c": COLOR_HEX.get(Color(by_id[i].color), "#EADFC8"), "st": by_id[i].stock}
                  for i in wish_ids if i in by_id]
    t = compute_totals(lines)
    return {"lines": out, "total": t["subtotal"], "count": t["count"],
            "wish": wish_ids, "wishItems": wish_items,
            "user": {"name": request.user.first_word} if request.user.is_authenticated else None}
