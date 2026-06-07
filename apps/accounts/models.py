from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils import timezone

class User(AbstractUser):
    ROLE_CHOICES = [
        ('fishery_staff', 'Fishery Department Staff'),
        ('fishery_manager', 'Fishery Department Manager'),
        ('deputy_manager', 'Deputy General Manager'),
        ('qc_manager', 'Quality Control Manager'),
        ('inspector', 'Inspector / Auditor'),
        ('contract_manager', 'Contracts Manager'),
        ('lab_controller', 'Lab Results Controller'),
        ('processing_staff', 'Processing Staff'),
        ('transport_staff', 'Transportation Manager'),
        ('admin', 'System Administrator'),
    ]
    THEME_CHOICES = [('light', 'Light'), ('dark', 'Dark'), ('auto', 'Auto')]

    role = models.CharField(max_length=30, choices=ROLE_CHOICES, default='fishery_staff', db_index=True)
    phone = models.CharField(max_length=20, blank=True)
    department = models.CharField(max_length=100, blank=True)
    avatar = models.ImageField(upload_to='avatars/', blank=True, null=True)
    is_available = models.BooleanField(default=True, db_index=True)
    last_activity = models.DateTimeField(null=True, blank=True)
    theme = models.CharField(max_length=10, choices=THEME_CHOICES, default='light')
    show_tour = models.BooleanField(default=True)
    sidebar_collapsed = models.BooleanField(default=False)

    class Meta:
        ordering = ['username']
        indexes = [models.Index(fields=['role', 'is_available']), models.Index(fields=['role', 'is_active'])]

    def __str__(self):
        return f"{self.get_full_name() or self.username} ({self.get_role_display()})"

    @property
    def display_name(self):
        return self.get_full_name() or self.username

    @property
    def initials(self):
        if self.first_name and self.last_name:
            return f"{self.first_name[0]}{self.last_name[0]}".upper()
        return self.username[0].upper()

    def update_activity(self):
        self.last_activity = timezone.now()
        self.save(update_fields=['last_activity'])

    def has_role(self, *roles):
        return self.role in roles or self.is_superuser
