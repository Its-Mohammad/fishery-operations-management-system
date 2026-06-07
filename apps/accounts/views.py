from django.shortcuts import render, redirect
from django.contrib.auth import login, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse
from .forms import LoginForm, UserProfileForm, CustomPasswordChangeForm
import logging

logger = logging.getLogger('apps')

def login_view(request):
    if request.user.is_authenticated:
        return redirect('dashboard')
    if request.method == 'POST':
        form = LoginForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            user.update_activity()
            logger.info(f'Login: {user.username} from {request.META.get("REMOTE_ADDR")}')
            messages.success(request, f'Welcome back, {user.display_name}!')
            return redirect(request.GET.get('next', 'dashboard'))
        else:
            messages.error(request, 'Invalid username or password.')
    else:
        form = LoginForm()
    return render(request, 'accounts/login.html', {'form': form})

def logout_view(request):
    if request.user.is_authenticated:
        logger.info(f'Logout: {request.user.username}')
    logout(request)
    messages.info(request, 'Logged out successfully.')
    return redirect('login')

@login_required
def profile_view(request):
    if request.method == 'POST':
        form = UserProfileForm(request.POST, request.FILES, instance=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, 'Profile updated.')
            return redirect('profile')
    else:
        form = UserProfileForm(instance=request.user)
    return render(request, 'accounts/profile.html', {'form': form})

@login_required
def change_password_view(request):
    if request.method == 'POST':
        form = CustomPasswordChangeForm(request.user, request.POST)
        if form.is_valid():
            user = form.save()
            update_session_auth_hash(request, user)
            messages.success(request, 'Password changed.')
            return redirect('profile')
    else:
        form = CustomPasswordChangeForm(request.user)
    return render(request, 'accounts/change_password.html', {'form': form})

@login_required
def toggle_theme(request):
    user = request.user
    user.theme = 'dark' if user.theme == 'light' else 'light'
    user.save(update_fields=['theme'])
    return JsonResponse({'theme': user.theme})

@login_required
def dismiss_tour(request):
    request.user.show_tour = False
    request.user.save(update_fields=['show_tour'])
    return JsonResponse({'ok': True})

@login_required
def toggle_sidebar(request):
    request.user.sidebar_collapsed = not request.user.sidebar_collapsed
    request.user.save(update_fields=['sidebar_collapsed'])
    return JsonResponse({'collapsed': request.user.sidebar_collapsed})
