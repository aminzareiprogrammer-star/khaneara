from django.urls import path

from . import api, views

app_name = "shop"

urlpatterns = [
    path("", views.home, name="home"),
    path("checkout/", views.checkout, name="checkout"),
    path("orders/", views.order_list, name="orders"),
    path("orders/<str:code>/", views.order_detail, name="order_detail"),
    path("orders/<str:code>/cancel/", views.order_cancel, name="order_cancel"),
    path("orders/<str:code>/pay/", views.order_pay, name="order_pay"),
    path("pay/callback/", views.pay_callback, name="pay_callback"),
    path("pay/sandbox/<str:authority>/", views.pay_sandbox, name="pay_sandbox"),
    path("api/cart/", api.cart_api, name="api_cart"),
    path("api/cart/clear/", api.cart_clear_api, name="api_cart_clear"),
    path("api/wishlist/", api.wishlist_api, name="api_wishlist"),
    path("api/comments/", api.comments_api, name="api_comments"),
]
