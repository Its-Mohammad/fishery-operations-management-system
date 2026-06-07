from django.shortcuts import redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from .models import Notification

@login_required
def mark_read(request, pk):
    n = get_object_or_404(Notification, pk=pk, user=request.user)
    n.mark_read()
    if n.farm: return redirect('farm_detail', pk=n.farm.pk)
    return redirect('dashboard')

@login_required
def mark_all_read(request):
    request.user.notifications.filter(is_read=False).update(is_read=True)
    return redirect('dashboard')

@login_required
def notification_count(request):
    return JsonResponse({'count': request.user.notifications.filter(is_read=False).count()})

@login_required
def notification_list(request):
    notifs = request.user.notifications.all()[:50]
    return JsonResponse({'notifications': [
        {'id':n.id,'title':n.title,'message':n.message,'type':n.notification_type,
         'is_read':n.is_read,'created_at':n.created_at.isoformat(),
         'farm_id':n.farm_id} for n in notifs
    ]})
