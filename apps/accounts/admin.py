from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import User

@admin.register(User)
class CustomUserAdmin(UserAdmin):
    list_display = ['username','email','first_name','last_name','role','is_available','is_active','theme']
    list_filter = ['role','is_available','is_active','theme']
    search_fields = ['username','first_name','last_name','email']
    fieldsets = UserAdmin.fieldsets + (
        ('Extra', {'fields': ('role','phone','department','avatar','is_available','theme','show_tour','sidebar_collapsed')}),
    )
    add_fieldsets = UserAdmin.add_fieldsets + (
        ('Extra', {'fields': ('role','phone','department')}),
    )
