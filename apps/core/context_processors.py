from django.conf import settings

def global_context(request):
    return {
        'APP_VERSION': '3.0',
        'DEBUG': settings.DEBUG,
    }
