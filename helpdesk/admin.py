from django.contrib import admin
from .models import Ticket
from django.utils.html import format_html
from django.utils.safestring import mark_safe
from v1.admin_badges import render_status_badge

# Register your models here.

class TicketAdmin(admin.ModelAdmin):
    list_display = ('id', 'title', 'outlet', 'raised_by', 'status_badge', 'media_preview', 'created_at', 'updated_at')
    list_filter = ('status', 'outlet')
    search_fields = ('title', 'description')
    ordering = ('-created_at',)
    readonly_fields = ('created_at', 'updated_at', 'media_preview')
    list_select_related = ('outlet', 'raised_by')

    @admin.display(description='Status', ordering='status')
    def status_badge(self, obj):
        return render_status_badge(obj.status)

    fieldsets = (
        (None, {
            'fields': ('title', 'description', 'media_preview', 'outlet', 'raised_by', 'status')
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )

    def media_preview(self, obj):
        first_media = obj.media_files.first() if obj and obj.pk else None
        if first_media and first_media.file:
            file_url = first_media.file.url
            if first_media.file.name.lower().endswith(('.jpg', '.jpeg', '.png', '.gif', '.webp')):
                return format_html('<img src="{}" width="150" style="border:1px solid #ccc;" />', file_url)
            elif first_media.file.name.lower().endswith('.pdf'):
                return format_html('<a href="{}" target="_blank">View PDF</a>', file_url)
            else:
                return format_html('<a href="{}" target="_blank">Download File</a>', file_url)
        return "No media attached"
    media_preview.short_description = "Media Preview"

# Register the admin
admin.site.register(Ticket, TicketAdmin)