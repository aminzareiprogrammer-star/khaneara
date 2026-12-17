from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Count, Q
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.models import Address

from .cart import compute_totals, load_cart, load_wish, resolve_lines
from .forms import CheckoutForm
from .models import COLOR_HEX, Category, Color, Order, Pack, Product, Room, Seller, Style
from .payments import GatewayError, finalize_payment, sandbox_allowed, start_payment
from .services import OrderError, create_order


def home(request):
    """صفحه اصلی؛ داده‌ها با قالب‌های Django رندر می‌شوند، نه ساخت HTML در JavaScript."""
    style = request.GET.get("style", "")
    room = request.GET.get("room", "")
    color = request.GET.get("color", "")
    category = request.GET.get("cat", "")

    valid_styles = {value for value, _ in Style.choices}
    valid_rooms = {value for value, _ in Room.choices}
    valid_colors = {value for value, _ in Color.choices}
    if style not in valid_styles:
        style = ""
    if room not in valid_rooms:
        room = ""
    if color not in valid_colors:
        color = ""

    try:
        budget = int(request.GET.get("budget", 100000000))
    except (TypeError, ValueError):
        budget = 100000000
    budget = max(100000000, min(budget, 5000000000))

    sellers = Seller.objects.filter(is_active=True).annotate(
        cnt=Count("products", filter=Q(products__is_active=True))
    ).order_by("id")

    categories = list(Category.objects.filter(
        products__is_active=True, products__seller__is_active=True
    ).distinct().order_by("position", "id").values_list("name", flat=True))
    products = Product.objects.available().select_related(
        "category", "seller"
    ).annotate(
        likes_count=Count("wishlistitem", distinct=True),
        comments_count=Count("comments", filter=Q(comments__is_approved=True), distinct=True),
    ).order_by("id")
    if category and category in categories:
        products = products.filter(category__name=category)
    else:
        category = ""

    packs = list(Pack.objects.available().prefetch_related("packitems__product").order_by("id"))
    pack_cards = []
    recommendations = []
    has_preferences = bool(style or room or color)

    for pack in packs:
        items = pack.products()
        raw_total = sum(product.price for product in items)
        total = sum(pack.unit_price(product) for product in items)
        card = {"pack": pack, "items": items[:4], "all_items": items,
                "raw_total": raw_total, "total": total, "discount": raw_total - total, "stock": pack.stock}
        pack_cards.append(card)

        score = (3 if style and pack.style == style else 0)
        score += (3 if room and pack.room == room else 0)
        score += (2 if color and pack.color == color else 0)
        if has_preferences and total <= budget and score:
            recommendations.append({**card, "score": score})

    recommendations.sort(key=lambda item: (-item["score"], item["total"]))
    context = {
        "sellers": sellers,
        "products": products,
        "categories": categories,
        "selected_category": category,
        "pack_cards": pack_cards,
        "recommendations": recommendations[:4],
        "has_preferences": has_preferences,
        "selected_style": style,
        "selected_room": room,
        "selected_color": color,
        "budget": budget,
        "styles": Style.choices,
        "rooms": Room.choices,
        "colors": [(value, label, COLOR_HEX[Color(value)]) for value, label in Color.choices],
    }


    # درخواست AJAX
    if request.headers.get("x-requested-with") == "XMLHttpRequest":
        from django.template.loader import render_to_string

        html = render_to_string(
            "partials/planner_results.html",
            context,
            request=request
        )

        products_html = render_to_string(
            "partials/product_results.html",
            context,
            request=request
        )

        return JsonResponse({
            "ok": True,
            "html": html,
            "products_html": products_html
        })

    # نمایش صفحه اصلی در درخواست معمولی
    return render(request, "shop/home.html", context)



# --------------------------------------------------------------------- پرداخت
@login_required
def checkout(request):
    lines = resolve_lines(load_cart(request))
    if not lines:
        messages.info(request, "سبد خرید شما خالی است.")
        return redirect("shop:home")
    totals = compute_totals(lines)
    addresses = list(Address.objects.filter(user=request.user))
    default_addr = next((a for a in addresses if a.is_default), addresses[0] if addresses else None)

    if request.method == "POST":
        form = CheckoutForm(request.POST, user=request.user)
        if form.is_valid():
            cd = form.cleaned_data
            try:
                order = create_order(request, request.user, cd)
            except OrderError as e:
                form.add_error(None, str(e))
            else:
                if not cd["address"] and cd["save_address"]:
                    Address.objects.create(
                        user=request.user, full_name=cd["full_name"], mobile=cd["mobile"], city=cd["city"],
                        street=cd["street"], postal_code=cd["postal_code"], is_default=not addresses)
                if order.payment_method == Order.PayMethod.ONLINE:
                    try:
                        return redirect(start_payment(request, order))
                    except GatewayError as e:
                        messages.error(request, f"{e} می‌توانید از صفحه سفارش دوباره تلاش کنید.")
                else:
                    messages.success(request, "سفارش شما ثبت شد. پرداخت هنگام تحویل انجام می‌شود.")
                return redirect("shop:order_detail", code=order.code)
        selected = request.POST.get("address", "")
    else:
        form = CheckoutForm(user=request.user, initial={
            "full_name": request.user.full_name, "mobile": request.user.mobile,
            "payment_method": Order.PayMethod.ONLINE})
        selected = str(default_addr.pk) if default_addr else ""

    return render(request, "shop/checkout.html", {
        "form": form, "lines": lines, "totals": totals, "addresses": addresses,
        "selected": selected, "free_over": settings.SHOP["FREE_SHIPPING_OVER"]})


@login_required
def order_list(request):
    return render(request, "shop/orders.html", {"orders": Order.objects.filter(user=request.user)})


def _own_order(request, code):
    return get_object_or_404(Order.objects.prefetch_related("items", "payments"), code=code, user=request.user)


@login_required
def order_detail(request, code):
    return render(request, "shop/order_detail.html", {"order": _own_order(request, code)})


@login_required
@require_POST
def order_cancel(request, code):
    order = _own_order(request, code)
    if order.can_cancel and order.cancel():
        messages.success(request, "سفارش لغو شد و موجودی کالاها به انبار برگشت.")
    else:
        messages.error(request, "این سفارش دیگر قابل لغو نیست.")
    return redirect("shop:order_detail", code=code)


@login_required
@require_POST
def order_pay(request, code):
    order = _own_order(request, code)
    if not order.can_pay:
        messages.error(request, "این سفارش در انتظار پرداخت نیست.")
        return redirect("shop:order_detail", code=code)
    try:
        return redirect(start_payment(request, order))
    except GatewayError as e:
        messages.error(request, str(e))
        return redirect("shop:order_detail", code=code)


def pay_callback(request):
    """بازگشت کاربر از درگاه (پارامترهای Authority و Status مطابق زرین‌پال)."""
    authority = request.GET.get("Authority", "")
    ok = request.GET.get("Status") == "OK"
    payment, success = finalize_payment(authority, ok, request.GET)
    if payment is None:
        raise Http404
    if success:
        messages.success(request, f"پرداخت با موفقیت انجام شد. شماره ارجاع: {payment.ref_id}")
    else:
        messages.error(request, "پرداخت انجام نشد. در صورت کسر وجه، مبلغ به حساب شما برمی‌گردد.")
    return redirect("shop:order_detail", code=payment.order.code)


def pay_sandbox(request, authority):
    """صفحه درگاه آزمایشی. فقط برای توسعه."""
    if not sandbox_allowed():
        raise Http404
    from .models import Payment
    payment = get_object_or_404(Payment.objects.select_related("order"), authority=authority,
                                gateway="sandbox", status=Payment.Status.INIT)
    return render(request, "shop/pay_sandbox.html", {"payment": payment})
