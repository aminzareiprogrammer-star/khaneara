from django.http import JsonResponse
from django.views.decorators.http import require_POST, require_http_methods

from accounts.utils import json_body

from .cart import build_state, cart_change, toggle_wish
from .cart import clear_cart as _clear
from .models import Product, ProductComment
from .templatetags.shop_extras import jdate


def _int(v):
    try:
        return int(v)
    except (TypeError, ValueError):
        return None


@require_POST
def cart_api(request):
    d = json_body(request)
    obj_id, kind = _int(d.get("id")), d.get("kind")
    if obj_id is None or kind not in ("p", "k"):
        return JsonResponse({"ok": False, "message": "درخواست نامعتبر است."}, status=400)
    delta, qty = _int(d.get("delta")), _int(d.get("qty"))
    if delta is None and qty is None:
        return JsonResponse({"ok": False, "message": "درخواست نامعتبر است."}, status=400)
    _, msg = cart_change(request, kind, obj_id, delta=delta, qty=qty)
    return JsonResponse({"ok": True, "message": msg, "state": build_state(request)})


@require_POST
def cart_clear_api(request):
    _clear(request)
    return JsonResponse({"ok": True, "state": build_state(request)})


@require_POST
def wishlist_api(request):
    pid = _int(json_body(request).get("product_id"))

    on = toggle_wish(request, pid) if pid is not None else None

    if on is None:
        return JsonResponse({
            "ok": False,
            "message": "محصول پیدا نشد."
        }, status=404)

    from .models import WishlistItem

    likes_count = WishlistItem.objects.filter(
        product_id=pid
    ).count()

    return JsonResponse({
        "ok": True,
        "on": on,
        "product_id": pid,
        "likes_count": likes_count,
        "state": build_state(request)
    })


# ------------------------------------------------------------------ نظرات محصول
COMMENT_MIN, COMMENT_MAX = 3, 1000


def _comment_json(c):
    return {
        "id": c.pk,
        "author": c.user.first_word if c.user.full_name else "کاربر",
        "text": c.text,
        "date": jdate(c.created_at),
    }


@require_http_methods(["GET", "POST"])
def comments_api(request):
    """GET ?product_id=… ← فهرست نظرها | POST {product_id, text} ← ثبت نظر (فقط کاربر واردشده)."""
    if request.method == "GET":
        pid = _int(request.GET.get("product_id"))
    else:
        if not request.user.is_authenticated:
            return JsonResponse({"ok": False, "message": "برای ثبت نظر ابتدا وارد شوید."}, status=401)
        data = json_body(request)
        pid = _int(data.get("product_id"))

    product = Product.objects.available().filter(pk=pid).first() if pid is not None else None
    if product is None:
        return JsonResponse({"ok": False, "message": "محصول پیدا نشد."}, status=404)

    if request.method == "POST":
        text = (data.get("text") or "").strip()
        if len(text) < COMMENT_MIN:
            return JsonResponse({"ok": False, "message": "متن نظر خیلی کوتاه است."}, status=400)
        if len(text) > COMMENT_MAX:
            return JsonResponse({"ok": False, "message": f"نظر نباید بیشتر از {COMMENT_MAX} نویسه باشد."}, status=400)
        ProductComment.objects.create(product=product, user=request.user, text=text)

    qs = product.comments.filter(is_approved=True).select_related("user")
    return JsonResponse({
        "ok": True,
        "product_id": product.pk,
        "authenticated": request.user.is_authenticated,
        "count": qs.count(),
        "comments": [_comment_json(c) for c in qs[:50]],
    }, status=201 if request.method == "POST" else 200)
