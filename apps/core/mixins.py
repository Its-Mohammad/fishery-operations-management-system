from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.core.exceptions import PermissionDenied
from django.contrib import messages

class RoleRequiredMixin(LoginRequiredMixin, UserPassesTestMixin):
    allowed_roles = []
    def test_func(self):
        return self.request.user.is_superuser or self.request.user.role in self.allowed_roles
    def handle_no_permission(self):
        if self.request.user.is_authenticated:
            messages.error(self.request, 'Permission denied.')
            raise PermissionDenied
        return super().handle_no_permission()
