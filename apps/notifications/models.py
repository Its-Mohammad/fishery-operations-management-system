from django.db import models
from django.conf import settings

class Notification(models.Model):
    TYPE_CHOICES = [('info','Information'),('action_required','Action Required'),('success','Success'),('warning','Warning')]
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='notifications')
    farm = models.ForeignKey('farms.Farm', on_delete=models.CASCADE, null=True, blank=True)
    title = models.CharField(max_length=200)
    message = models.TextField()
    notification_type = models.CharField(max_length=20, choices=TYPE_CHOICES, default='info')
    is_read = models.BooleanField(default=False, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [models.Index(fields=['user','is_read'])]

    def mark_read(self):
        self.is_read = True
        self.save(update_fields=['is_read'])
