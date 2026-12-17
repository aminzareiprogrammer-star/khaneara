from django.contrib import messages
from django.shortcuts import redirect, render
from django.views.generic import TemplateView

from .forms import ContactForm

# پرسش و پاسخ‌ها را از اینجا ویرایش کنید
FAQS = [
    ("چطور سفارش ثبت کنم؟",
     "محصول یا پک دلخواه را به سبد خرید اضافه کنید، سپس از سبد خرید به مرحله پرداخت بروید و اطلاعات ارسال را وارد کنید."),
    ("پک دکوراسیون چیست؟",
     "پک مجموعه‌ای از محصولات هماهنگ از نظر سبک، رنگ و فضاست. خرید یکجا یک پک معمولاً با تخفیف نسبت به خرید تکی همراه است."),
    ("پیشنهاد پک بر چه اساسی انجام می‌شود؟",
     "بر اساس سبک، فضا، رنگ‌های مورد علاقه و بودجه‌ای که انتخاب می‌کنید، نزدیک‌ترین پک‌ها به سلیقه‌تان نمایش داده می‌شود."),
    ("زمان و هزینه ارسال چقدر است؟",
     "زمان ارسال به فروشنده و شهر مقصد بستگی دارد و در صفحه‌ی هر فروشنده نوشته شده است. هزینه ارسال پیش از پرداخت نهایی نمایش داده می‌شود."),
    ("اگر محصول آسیب‌دیده یا اشتباه رسید چه کنم؟",
     "همان روز تحویل از طریق صفحه‌ی تماس با ما به ما اطلاع دهید و تصویر محصول را ارسال کنید تا پیگیری کنیم."),
    ("امکان مرجوع کردن کالا وجود دارد؟",
     "شرایط مرجوعی در بخش شرایط استفاده توضیح داده شده است. محصولات سفارشی‌سازی‌شده معمولاً قابل مرجوع نیستند."),
    ("فروشندگان چطور انتخاب می‌شوند؟",
     "فروشندگان پیش از همکاری از نظر کیفیت محصول، سابقه و تعهد به زمان ارسال بررسی می‌شوند."),
    ("چطور با پشتیبانی در تماس باشم؟",
     "از صفحه‌ی تماس با ما پیام بفرستید. معمولاً در روزهای کاری پاسخ می‌دهیم."),
]


class FAQView(TemplateView):
    template_name = "pages/faq.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["faqs"] = FAQS
        return ctx


class PrivacyView(TemplateView):
    template_name = "pages/privacy.html"


class TermsView(TemplateView):
    template_name = "pages/terms.html"


class AboutView(TemplateView):
    template_name = "pages/about.html"


def contact(request):
    if request.method == "POST":
        form = ContactForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, "پیام شما ارسال شد. به‌زودی پاسخ می‌دهیم.")
            return redirect("contact")
    else:
        form = ContactForm()
    return render(request, "pages/contact.html", {"form": form})
