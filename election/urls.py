from django.urls import path
from . import views

urlpatterns = [
    path('', views.polling_unit_results, name='polling_unit_results'),
    path('total-results/', views.total_lga_results, name='total_lga_results'),
    path('add-polling-unit/', views.add_polling_unit, name='add_polling_unit'),
    path('get-lgas/', views.get_lgas, name='get_lgas'),
    path('get-wards/', views.get_wards, name='get_wards'),
]