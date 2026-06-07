from django.utils import timezone
import uuid

def generate_reference_number(prefix='FRM'):
    now = timezone.now()
    return f'{prefix}-{now.strftime("%Y%m%d")}-{uuid.uuid4().hex[:6].upper()}'
