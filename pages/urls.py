from django.urls import path

from . import views

urlpatterns = [
    path("faq/", views.FAQView.as_view(), name="faq"),
    path("privacy/", views.PrivacyView.as_view(), name="privacy"),
    path("terms/", views.TermsView.as_view(), name="terms"),
    path("about/", views.AboutView.as_view(), name="about"),
    path("blog/contact/", views.contact, name="contact"),
]
