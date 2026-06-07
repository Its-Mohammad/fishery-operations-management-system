from django.urls import path
from . import views
urlpatterns = [
    path('export/farms/', views.export_farms_excel, name='export_farms'),
    path('export/farm/<int:pk>/', views.export_farm_detail_excel, name='export_farm_detail'),
    path('summary/', views.summary_report, name='summary_report'),
]
