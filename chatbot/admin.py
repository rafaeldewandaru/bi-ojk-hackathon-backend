from django.contrib import admin
from .models import APIKey, PricingSetting

@admin.register(APIKey)
class APIKeyAdmin(admin.ModelAdmin):
    list_display = ("name", "user", "active", "expiry", "created_at")
    list_filter = ("active", "created_at", "expiry")
    search_fields = ("name", "user__email", "key")
    ordering = ("-created_at",)
    readonly_fields = ("id", "key", "created_at")
    
    fieldsets = (
        (None, {"fields": ("user", "name", "key")}),
        ("Status", {"fields": ("active", "expiry")}),
        ("Timestamps", {"fields": ("created_at",)}),
    )

@admin.register(PricingSetting)
class PricingSettingAdmin(admin.ModelAdmin):
    list_display = ("request_price", "description", "updated_by", "updated_at")
    list_filter = ("updated_at",)
    search_fields = ("description", "updated_by__email")
    ordering = ("-updated_at",)
    readonly_fields = ("id", "created_at", "updated_at")
    
    fieldsets = (
        (None, {"fields": ("request_price", "description")}),
        ("Metadata", {"fields": ("updated_by", "created_at", "updated_at")}),
    )
    
    def has_add_permission(self, request):
        """Limit to only one pricing setting"""
        return not PricingSetting.objects.exists()
    
    def save_model(self, request, obj, form, change):
        """Automatically set the updated_by field"""
        if not change:  # If creating new object
            obj.updated_by = request.user
        super().save_model(request, obj, form, change)
