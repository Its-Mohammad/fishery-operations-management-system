from django.urls import path
from . import views
urlpatterns = [
    path('<int:pk>/read/', views.mark_read, name='notification_read'),
    path('mark-all-read/', views.mark_all_read, name='notifications_mark_all_read'),
    path('count/', views.notification_count, name='notification_count'),
    path('list/', views.notification_list, name='notification_list'),
]
