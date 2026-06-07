def unread_notifications(request):
    if request.user.is_authenticated:
        notifs = request.user.notifications.filter(is_read=False)
        return {'unread_notification_count': notifs.count(), 'recent_notifications': notifs[:5]}
    return {}
