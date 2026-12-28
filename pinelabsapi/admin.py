from django.contrib import admin
from v1.admin_badges import render_status_badge

from .models import PineLabsCredential, PineLabsTransaction


@admin.register(PineLabsCredential)
class PineLabsCredentialAdmin(admin.ModelAdmin):
    list_display = (
        'outlet',
        'merchant_id',
        'client_id',
        'store_id',
        'masked_security_token',
        'is_active',
        'updated_at',
    )
    list_filter = ('is_active',)
    search_fields = ('outlet__outlet_name', 'merchant_id', 'store_id')

    @admin.display(description='Security Token')
    def masked_security_token(self, obj):
        token = obj.security_token or ''
        if len(token) <= 4:
            return '****'
        return f"****{token[-4:]}"


@admin.register(PineLabsTransaction)
class PineLabsTransactionAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'transaction_number',
        'plutus_reference_id',
        'outlet',
        'order',
        'amount',
        'requested_mode',
        'status_badge',
        'created_at',
    )
    list_filter = ('status', 'requested_mode', 'outlet')
    search_fields = ('transaction_number', 'plutus_reference_id', 'order__order_number')
    readonly_fields = ('created_at', 'updated_at')
    list_select_related = ('outlet', 'order')
    raw_id_fields = ('order',)

    @admin.display(description='Status', ordering='status')
    def status_badge(self, obj):
        return render_status_badge(obj.status)
