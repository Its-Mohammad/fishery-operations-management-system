from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views
router = DefaultRouter()
router.register('farms', views.FarmViewSet, basename='api-farms')
router.register('harvest-logs', views.HarvestLogViewSet, basename='api-harvest-logs')
urlpatterns = [path('', include(router.urls))]
