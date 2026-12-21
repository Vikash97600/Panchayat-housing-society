from django.contrib.auth.backends import ModelBackend
from apps.accounts.models import CustomUser


class EmailBackend(ModelBackend):
    def authenticate(self, request, username=None, password=None, **kwargs):
        if username is None:
            username = kwargs.get('email')
        
        if username is None or password is None:
            return None

        try:
            user = CustomUser.objects.get(email__iexact=username)
        except (CustomUser.DoesNotExist, CustomUser.MultipleObjectsReturned):
            return None

        if user.check_password(password) and self.user_can_authenticate(user):
            return user
        return None

    def user_can_authenticate(self, user):
        is_active = getattr(user, 'is_active', None)
        is_approved = getattr(user, 'is_approved', False)
        return is_active is True and is_approved is True

    def get_user(self, user_id):
        try:
            return CustomUser.objects.get(pk=user_id)
        except (CustomUser.DoesNotExist, CustomUser.MultipleObjectsReturned):
            return None