import logging, time

logger = logging.getLogger('apps')

class RequestLoggingMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        start = time.time()
        response = self.get_response(request)
        duration = time.time() - start
        if duration > 1.0:
            logger.warning(f'Slow: {request.method} {request.path} {duration:.2f}s user={request.user}')
        return response
