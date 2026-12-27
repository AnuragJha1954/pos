from django.urls import path
from . import views

urlpatterns = [
    path('upload/<int:outlet_id>/', views.import_menu_from_image, name='import_menu_from_image'),
]
