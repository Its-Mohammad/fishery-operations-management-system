from django.urls import path
from . import views

urlpatterns = [
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('profile/', views.profile_view, name='profile'),
    path('change-password/', views.change_password_view, name='change_password'),
    path('toggle-theme/', views.toggle_theme, name='toggle_theme'),
    path('dismiss-tour/', views.dismiss_tour, name='dismiss_tour'),
    path('toggle-sidebar/', views.toggle_sidebar, name='toggle_sidebar'),
]
