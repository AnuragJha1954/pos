from django.conf import settings
from django.db import models
from django.db.models import Q

from v1.models import Order, Outlet


class PineLabsCredential(models.Model):
    outlet = models.OneToOneField(
        Outlet,
        on_delete=models.CASCADE,
        related_name='pinelabs_credential',
    )
    merchant_id = models.CharField(max_length=100)
    client_id = models.CharField(max_length=100)
    store_id = models.CharField(max_length=100)
    security_token = models.CharField(max_length=255)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.outlet.outlet_name} - {self.merchant_id}"


class PineLabsTransaction(models.Model):
    STATUS_CHOICES = [
        ('initiated', 'Initiated'),
        ('success', 'Success'),
        ('failed', 'Failed'),
        ('cancelled', 'Cancelled'),
        ('timeout', 'Timeout'),
    ]

    outlet = models.ForeignKey(
        Outlet,
        on_delete=models.CASCADE,
        related_name='pinelabs_transactions',
    )
    order = models.ForeignKey(
        Order,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='pinelabs_transactions',
    )
    transaction_number = models.CharField(max_length=100, unique=True)
    plutus_reference_id = models.CharField(
        max_length=100,
        null=True,
        blank=True,
        db_index=True,
    )
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    requested_mode = models.CharField(max_length=20)
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='initiated',
    )
    response_code = models.CharField(max_length=50, null=True, blank=True)
    response_message = models.TextField(null=True, blank=True)
    raw_response = models.JSONField(null=True, blank=True)
    pending_payments = models.JSONField(null=True, blank=True)
    initiated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='pinelabs_transactions',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['order'],
                condition=Q(status='initiated', order__isnull=False),
                name='unique_active_pinelabs_txn_per_order',
            )
        ]

    def __str__(self):
        return f"{self.transaction_number} ({self.status}) - ₹{self.amount}"
