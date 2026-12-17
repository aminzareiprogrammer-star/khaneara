from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin

from .models import Address, User


class AddressInline(admin.StackedInline):
    model = Address
    extra = 0


@admin.register(User)
class UserAdmin(DjangoUserAdmin):
    fieldsets = DjangoUserAdmin.fieldsets + (
        ("پروفایل", {
            "fields": ("full_name", "mobile", "profile_image")
        }),
    )
    add_fieldsets = DjangoUserAdmin.add_fieldsets + (
        ("پروفایل", {
            "fields": ("full_name", "mobile", "email", "profile_image")
        }),
    )
    list_display = ("username", "full_name", "mobile", "email", "is_staff", "date_joined")
    search_fields = ("username", "full_name", "mobile", "email")
    inlines = [AddressInline]
