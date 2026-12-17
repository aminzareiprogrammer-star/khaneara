from django.urls import path

from . import views

app_name = "accounts"

urlpatterns = [
    path("auth/", views.auth_page, name="auth"),
    path("auth/logout/", views.logout_view, name="logout"),
    path("auth/reset/", views.reset_request, name="reset_request"),
    path("auth/reset/<uidb64>/<token>/", views.reset_confirm, name="reset_confirm"),
    path("account/", views.account, name="account"),
    path("api/auth/login/", views.api_login, name="api_login"),
    path("api/auth/register/", views.api_register, name="api_register"),
]
