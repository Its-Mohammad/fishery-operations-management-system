from django import forms
from django.contrib.auth.forms import AuthenticationForm, PasswordChangeForm
from django.core.exceptions import ValidationError
from PIL import Image
from .models import User

class LoginForm(AuthenticationForm):
    username = forms.CharField(widget=forms.TextInput(attrs={'class':'form-control form-control-lg','placeholder':'Username','autofocus':True}))
    password = forms.CharField(widget=forms.PasswordInput(attrs={'class':'form-control form-control-lg','placeholder':'Password'}))

class UserProfileForm(forms.ModelForm):
    AVATAR_ALLOWED_EXTENSIONS = ('.jpg', '.jpeg', '.png')
    AVATAR_MAX_SIZE_MB = 5

    class Meta:
        model = User
        fields = ['first_name','last_name','email','phone','avatar','theme']
        widgets = {
            'first_name': forms.TextInput(attrs={'class':'form-control'}),
            'last_name': forms.TextInput(attrs={'class':'form-control'}),
            'email': forms.EmailInput(attrs={'class':'form-control'}),
            'phone': forms.TextInput(attrs={'class':'form-control'}),
            'avatar': forms.FileInput(attrs={'class':'form-control','accept':'.jpg,.jpeg,.png,image/jpeg,image/png'}),
            'theme': forms.Select(attrs={'class':'form-select'}),
        }

    def clean_avatar(self):
        avatar = self.cleaned_data.get('avatar')
        if not avatar:
            return avatar
        name = avatar.name.lower()
        if not name.endswith(self.AVATAR_ALLOWED_EXTENSIONS):
            raise ValidationError('Avatar must be a JPG or PNG image.')
        max_size = self.AVATAR_MAX_SIZE_MB * 1024 * 1024
        if avatar.size > max_size:
            raise ValidationError(f'Avatar must be smaller than {self.AVATAR_MAX_SIZE_MB}MB.')
        try:
            image = Image.open(avatar)
            image.verify()
        except Exception as exc:
            raise ValidationError('Uploaded avatar is not a valid image file.') from exc
        avatar.seek(0)
        return avatar

class CustomPasswordChangeForm(PasswordChangeForm):
    old_password = forms.CharField(widget=forms.PasswordInput(attrs={'class':'form-control','placeholder':'Current password'}))
    new_password1 = forms.CharField(widget=forms.PasswordInput(attrs={'class':'form-control','placeholder':'New password'}))
    new_password2 = forms.CharField(widget=forms.PasswordInput(attrs={'class':'form-control','placeholder':'Confirm password'}))
