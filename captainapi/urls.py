from django.urls import path
from . import views

urlpatterns = [
    path('tables/<int:outlet_id>/', views.get_tables, name='captain_get_tables'),
    path('products/<int:outlet_id>/', views.get_products, name='captain_get_products'),
    path('order/place/<int:outlet_id>/', views.place_order, name='captain_place_order'),
    path('order/active/<int:outlet_id>/', views.get_active_order, name='captain_get_active_order'),
    path('order/checkout/<int:outlet_id>/<int:order_id>/', views.request_checkout, name='captain_request_checkout'),
]
