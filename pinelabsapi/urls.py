from django.urls import path
from . import views

urlpatterns = [
    path('transactions/<int:outlet_id>/initiate/', views.initiate_transaction, name='pinelabs_initiate'),
    path('transactions/<int:outlet_id>/<int:transaction_id>/status/', views.transaction_status, name='pinelabs_status'),
    path('transactions/<int:outlet_id>/<int:transaction_id>/cancel/', views.cancel_transaction_view, name='pinelabs_cancel'),
    path('orders/<int:order_id>/transaction/', views.order_latest_transaction, name='pinelabs_order_transaction'),
]
