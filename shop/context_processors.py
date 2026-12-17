from .cart import build_state


def boot(request):
    """وضعیت سبد/علاقه‌مندی برای کشوی کناری، در همه صفحه‌های فروشگاه."""
    if request.path.startswith("/admin/"):
        return {}
    return {"boot_state": build_state(request)}
