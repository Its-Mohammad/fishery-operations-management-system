import os
from django.core.exceptions import ValidationError
from django.conf import settings

def validate_file_extension(value):
    ext = os.path.splitext(value.name)[1].lower()
    allowed = getattr(settings, 'ALLOWED_UPLOAD_EXTENSIONS', ['.pdf','.xlsx','.jpg','.png'])
    if ext not in allowed:
        raise ValidationError(f'File type "{ext}" not allowed. Allowed: {", ".join(allowed)}')

def validate_file_size(value):
    max_size = getattr(settings, 'MAX_UPLOAD_SIZE_MB', 10) * 1024 * 1024
    if value.size > max_size:
        raise ValidationError(f'File too large ({value.size/1024/1024:.1f}MB). Max: {max_size/1024/1024:.0f}MB.')

def validate_document(value):
    validate_file_extension(value)
    validate_file_size(value)
