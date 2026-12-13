from django.contrib import admin

from .models import Item


@admin.action(description="Mark selected items as returned")
def mark_returned(modeladmin, request, queryset):
    queryset.update(returned=True)


@admin.action(description="Mark selected items as not returned")
def mark_unreturned(modeladmin, request, queryset):
    queryset.update(returned=False)


@admin.register(Item)
class ItemAdmin(admin.ModelAdmin):
    list_display = ["name", "item_type", "location", "status", "returned", "seen_at", "timestamp"]
    list_filter = ["item_type", "returned", "status"]
    list_editable = ["returned"]
    search_fields = ["name", "description", "location", "mobile_number"]
    actions = [mark_returned, mark_unreturned]
