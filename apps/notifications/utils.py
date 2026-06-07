from channels.layers import get_channel_layer
from asgiref.sync import async_to_sync
import logging

logger = logging.getLogger('apps')

def send_ws_notification(user_id, data):
    try:
        channel_layer = get_channel_layer()
        async_to_sync(channel_layer.group_send)(
            f'notifications_{user_id}',
            {'type': 'send_notification', 'data': data}
        )
    except Exception as exc:
        logger.warning('WebSocket notification skipped for user %s: %s', user_id, exc)
