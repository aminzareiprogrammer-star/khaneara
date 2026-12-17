from django.contrib import admin, messages

from .models import (
    Category, Order, OrderItem, Pack, PackItem,
    Payment, Product, ProductComment, Seller, WishlistItem
)

@admin.register(WishlistItem)
class WishlistItemAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "product", "created_at")
    list_filter = ("created_at",)
    search_fields = (
        "user__username",
        "product__name",
    )
    readonly_fields = ("created_at",)
@admin.register(ProductComment)
class ProductCommentAdmin(admin.ModelAdmin):
    list_display = ("id", "product", "user", "short_text", "is_approved", "created_at")
    list_editable = ("is_approved",)
    list_filter = ("is_approved", "created_at")
    search_fields = ("text", "product__name", "user__username", "user__full_name")
    readonly_fields = ("created_at",)

    @admin.display(description="متن نظر")
    def short_text(self, obj):
        return obj.text[:60]


@admin.register(Seller)
class SellerAdmin(admin.ModelAdmin):
    list_display = ("name", "city", "rating", "shipping_time", "is_active")
    list_filter = ("is_active", "city")
    search_fields = ("name",)


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "position")
    list_editable = ("position",)


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ("name", "category", "seller", "price", "stock", "style", "room", "color", "is_active")
    list_editable = ("price", "stock", "is_active")
    list_filter = ("is_active", "category", "style", "room", "color", "seller")
    search_fields = ("name",)


class PackItemInline(admin.TabularInline):
    model = PackItem
    extra = 1
    autocomplete_fields = ("product",)


@admin.register(Pack)
class PackAdmin(admin.ModelAdmin):
    list_display = ("name", "style", "room", "color", "discount_percent", "is_active")
    list_filter = ("is_active", "style", "room")
    inlines = [PackItemInline]


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    can_delete = False
    fields = ("product_name", "seller_name", "pack_name", "unit_price", "quantity")
    readonly_fields = fields

    def has_add_permission(self, request, obj=None):
        return False


class PaymentInline(admin.TabularInline):
    model = Payment
    extra = 0
    can_delete = False
    fields = ("gateway", "amount", "status", "ref_id", "authority", "created_at", "verified_at")
    readonly_fields = fields

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ("code", "user", "status", "payment_method", "total", "created_at")
    list_filter = ("status", "payment_method", "created_at")
    search_fields = ("code", "full_name", "mobile", "user__username")
    readonly_fields = ("code", "user", "status", "payment_method", "subtotal", "shipping_cost", "total",
                       "created_at", "paid_at", "cancelled_at")
    inlines = [OrderItemInline, PaymentInline]
    actions = ["mark_processing", "mark_shipped", "mark_delivered", "cancel_orders"]

    def has_add_permission(self, request):
        return False

    def _set(self, request, qs, status, allowed_from):
        n = qs.filter(status__in=allowed_from).update(status=status)
        self.message_user(request, f"وضعیت {n} سفارش تغییر کرد.", messages.SUCCESS)

    @admin.action(description="در حال آماده‌سازی")
    def mark_processing(self, request, qs):
        self._set(request, qs, Order.Status.PROCESSING, [Order.Status.PAID])

    @admin.action(description="ارسال‌شده")
    def mark_shipped(self, request, qs):
        self._set(request, qs, Order.Status.SHIPPED, [Order.Status.PAID, Order.Status.PROCESSING])

    @admin.action(description="تحویل‌شده")
    def mark_delivered(self, request, qs):
        self._set(request, qs, Order.Status.DELIVERED, [Order.Status.SHIPPED])

    @admin.action(description="لغو سفارش و برگرداندن موجودی")
    def cancel_orders(self, request, qs):
        n = sum(1 for o in qs if o.cancel())
        self.message_user(request, f"{n} سفارش لغو شد. (بازپرداخت وجه آنلاین دستی انجام می‌شود.)", messages.WARNING)

