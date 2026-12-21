from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework_simplejwt.tokens import RefreshToken
from django.contrib.auth import authenticate
from django.utils import timezone
from django.db import transaction
from datetime import timedelta
import hashlib
import logging
import secrets
from smtplib import SMTPException

from django.conf import settings
from django.contrib.auth.password_validation import validate_password
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.core.mail import send_mail
from django.db import IntegrityError
from rest_framework.exceptions import ValidationError as APIValidationError
from rest_framework.throttling import SimpleRateThrottle

from .models import CustomUser, Society, AuditLog, PasswordResetToken, CommitteeMember, Resident
from .serializers import (
    CustomUserSerializer, CustomUserCreateSerializer, 
    UserLoginSerializer, UserProfileSerializer, SocietySerializer,
    ForgotPasswordSerializer, ResetPasswordSerializer, ChangePasswordSerializer,
    AuditLogSerializer, AssignCommitteeSerializer, ResidentSerializer, AddResidentSerializer
)


class IsAdmin(permissions.BasePermission):
    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.role == 'admin'


class IsCommittee(permissions.BasePermission):
    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.role in ['admin', 'secretary', 'treasurer', 'committee']


class IsResident(permissions.BasePermission):
    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.role == 'resident'


class IsAdminOrCommittee(permissions.BasePermission):
    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.role in ['admin', 'secretary', 'treasurer', 'committee']


def log_audit(user, action, model_name=None, object_id=None, details=None, request=None):
    ip = request.META.get('REMOTE_ADDR') if request else None
    AuditLog.objects.create(
        user=user, action=action, model_name=model_name,
        object_id=object_id, details=details, ip_address=ip
    )


class RegisterView(generics.CreateAPIView):
    queryset = CustomUser.objects.all()
    serializer_class = CustomUserCreateSerializer
    permission_classes = [permissions.AllowAny]

    @transaction.atomic
    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        
        log_audit(user, 'user_registered', 'CustomUser', user.id, {'email': user.email})
        
        return Response({
            'success': True,
            'data': CustomUserSerializer(user).data,
            'message': 'Registration successful. Waiting for admin approval.'
        }, status=status.HTTP_201_CREATED)


class LoginView(generics.GenericAPIView):
    serializer_class = UserLoginSerializer
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        user = authenticate(
            username=serializer.validated_data['email'],
            password=serializer.validated_data['password']
        )
        
        if not user:
            return Response({
                'success': False,
                'data': {},
                'message': 'Invalid credentials'
            }, status=status.HTTP_401_UNAUTHORIZED)
        
        if not user.is_approved:
            return Response({
                'success': False,
                'data': {},
                'message': 'Account not approved yet'
            }, status=status.HTTP_403_FORBIDDEN)
        
        if not user.is_active:
            return Response({
                'success': False,
                'data': {},
                'message': 'Account is deactivated'
            }, status=status.HTTP_403_FORBIDDEN)
        
        user.last_login = timezone.now()
        user.save(update_fields=['last_login'])
        
        refresh = RefreshToken.for_user(user)
        
        log_audit(user, 'user_login', 'CustomUser', user.id, request=request)
        
        return Response({
            'success': True,
            'data': {
                'access': str(refresh.access_token),
                'refresh': str(refresh),
                'user': UserProfileSerializer(user).data
            },
            'message': 'Login successful'
        })


class LogoutView(generics.GenericAPIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        try:
            refresh_token = request.data.get('refresh')
            if refresh_token:
                token = RefreshToken(refresh_token)
                token.blacklist()
            
            log_audit(request.user, 'user_logout', 'CustomUser', request.user.id, request=request)
            
            return Response({
                'success': True,
                'data': {},
                'message': 'Logged out successfully'
            })
        except Exception:
            return Response({
                'success': True,
                'data': {},
                'message': 'Logged out'
            })


class MeView(generics.RetrieveUpdateAPIView):
    serializer_class = UserProfileSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_object(self):
        return self.request.user

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        serializer = self.get_serializer(instance)
        return Response({
            'success': True,
            'data': serializer.data,
            'message': ''
        })

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop('partial', False)
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            old_email = instance.email
            serializer.save()
            if old_email != instance.email:
                PasswordResetToken.objects.filter(user=instance).delete()

        log_audit(request.user, 'user_updated', 'CustomUser', instance.id, request=request)
        
        return Response({
            'success': True,
            'data': serializer.data,
            'message': 'Profile updated'
        })


class UserListView(generics.ListAPIView):
    serializer_class = CustomUserSerializer
    permission_classes = [IsAdminOrCommittee]

    def get_queryset(self):
        user = self.request.user
        if user.role == 'admin':
            return CustomUser.objects.all().select_related('society').prefetch_related('resident_profile')
        return CustomUser.objects.filter(society=user.society).select_related('society').prefetch_related('resident_profile')

    def list(self, request, *args, **kwargs):
        queryset = self.get_queryset()
        serializer = self.get_serializer(queryset, many=True)
        return Response({
            'success': True,
            'data': serializer.data,
            'message': ''
        })


class ApproveUserView(generics.UpdateAPIView):
    permission_classes = [IsCommittee]

    def get_queryset(self):
        users = CustomUser.objects.select_for_update()
        if self.request.user.role == 'admin':
            return users
        return users.filter(society=self.request.user.society, role='resident')

    @transaction.atomic
    def update(self, request, *args, **kwargs):
        user = self.get_object()
        # Pending requests must not reserve a flat or enter billing and gate lists.
        if user.role == 'resident' and not hasattr(user, 'resident_profile'):
            if not (user.society_id and user.society.is_active and user.flat_no and user.wing and user.phone):
                raise APIValidationError({'message': 'Check the active society and resident details before approval.'})
            try:
                with transaction.atomic():
                    Resident.objects.create(user=user, society=user.society, flat_no=user.flat_no,
                                            wing_no=user.wing, mobile_no=user.phone)
            except IntegrityError:
                return Response({'success': False, 'message': 'This flat already has a resident.'}, status=409)
        user.is_approved = True
        user.save(update_fields=['is_approved'])
        
        log_audit(request.user, 'user_approved', 'CustomUser', user.id)
        
        return Response({
            'success': True,
            'data': CustomUserSerializer(user).data,
            'message': f'User {user.email} approved'
        })


class SocietyListCreateView(generics.ListCreateAPIView):
    queryset = Society.objects.all()
    serializer_class = SocietySerializer
    permission_classes = [IsAdmin]

    def list(self, request, *args, **kwargs):
        queryset = self.get_queryset()
        serializer = self.get_serializer(queryset, many=True)
        return Response({
            'success': True,
            'data': serializer.data,
            'message': ''
        })

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        society = serializer.save()
        
        log_audit(request.user, 'society_created', 'Society', society.id, {'name': society.name})
        
        return Response({
            'success': True,
            'data': serializer.data,
            'message': 'Society created successfully'
        }, status=status.HTTP_201_CREATED)


class SocietyDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = Society.objects.all()
    serializer_class = SocietySerializer
    permission_classes = [IsAdmin]

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        serializer = self.get_serializer(instance)
        return Response({
            'success': True,
            'data': serializer.data,
            'message': ''
        })

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop('partial', False)
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        society = serializer.save()
        
        log_audit(request.user, 'society_updated', 'Society', society.id, {'name': society.name})
        
        return Response({
            'success': True,
            'data': serializer.data,
            'message': 'Society updated successfully'
        })

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        society_name = instance.name
        society_id = instance.id
        
        with transaction.atomic():
            instance.delete()
        
        log_audit(request.user, 'society_deleted', 'Society', society_id, {'name': society_name}, request)
        
        return Response({
            'success': True,
            'message': f'Society "{society_name}" and all related data deleted successfully'
        })


class RecoveryThrottle(SimpleRateThrottle):
    rate = '20/min'
    scope = 'recovery'

    def get_cache_key(self, request, view):
        return self.cache_format % {'scope': self.scope, 'ident': request.META.get('REMOTE_ADDR')}


def reset_digest(code):
    # Legacy plaintext tokens are intentionally never accepted.
    return hashlib.sha256(code.encode()).hexdigest()


class ForgotPasswordView(generics.GenericAPIView):
    serializer_class = ForgotPasswordSerializer
    permission_classes = [permissions.AllowAny]
    throttle_classes = [RecoveryThrottle]

    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        if settings.EMAIL_BACKEND == 'django.core.mail.backends.smtp.EmailBackend' and not (
            settings.EMAIL_HOST and settings.DEFAULT_FROM_EMAIL
        ):
            return Response({'success': False, 'message': 'Email recovery is unavailable. Contact your administrator.'},
                            status=status.HTTP_503_SERVICE_UNAVAILABLE)

        result = Response({
            'success': True, 'data': {},
            'message': 'If your account is eligible, check your email for a reset code. It expires in one hour.'
        })
        email = serializer.validated_data['email']
        if not cache.add('reset-mail:' + reset_digest(email.casefold()), True, timeout=60):
            return result
        try:
            user = CustomUser.objects.get(email__iexact=email)
        except (CustomUser.DoesNotExist, CustomUser.MultipleObjectsReturned):
            return result
        if not (user.is_active and user.is_approved and user.has_usable_password()):
            return result

        code = secrets.token_urlsafe(32)
        digest = reset_digest(code)
        PasswordResetToken.objects.update_or_create(
            user=user, defaults={'token': digest, 'expires_at': timezone.now() + timedelta(hours=1)}
        )
        try:
            sent = send_mail(
                'Panchayat password reset',
                'Enter this one-time code on the Panchayat login page under Forgot password. '
                'It expires in one hour. Never share it. If you did not request a reset, ignore this email.'
                f'\n\n{code}\n',
                settings.DEFAULT_FROM_EMAIL, [user.email],
            )
        except (SMTPException, OSError):
            sent = 0
        if not sent:
            PasswordResetToken.objects.filter(user=user, token=digest).delete()
            logging.getLogger(__name__).error('Password reset mail delivery failed. Check the mail relay.')
            return result
        log_audit(user, 'password_reset_requested', 'CustomUser', user.id, request=request)
        return result


class ResetPasswordView(generics.GenericAPIView):
    serializer_class = ResetPasswordSerializer
    permission_classes = [permissions.AllowAny]
    throttle_classes = [RecoveryThrottle]

    @transaction.atomic
    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        digest = reset_digest(serializer.validated_data['token'])
        invalid = Response({'success': False, 'data': {}, 'message': 'Invalid or expired reset code.'}, status=400)
        reset = PasswordResetToken.objects.select_for_update().filter(token=digest).first()
        if not reset:
            return invalid
        user = reset.user
        if not (reset.is_valid() and user.is_active and user.is_approved and user.has_usable_password()):
            reset.delete()
            return invalid
        password = serializer.validated_data['password']
        try:
            validate_password(password, user)
        except ValidationError as exc:
            return Response({'success': False, 'message': ' '.join(exc.messages)}, status=400)
        deleted, _ = PasswordResetToken.objects.filter(pk=reset.pk, token=digest).delete()
        if not deleted:
            return invalid
        user.set_password(password)
        user.save(update_fields=['password'])
        log_audit(user, 'password_reset', 'CustomUser', user.id, request=request)
        return Response({'success': True, 'data': {}, 'message': 'Password reset. Sign in with your new password.'})


class ChangePasswordView(generics.GenericAPIView):
    serializer_class = ChangePasswordSerializer
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        user = request.user
        current_password = serializer.validated_data['current_password']
        new_password = serializer.validated_data['new_password']
        
        # Verify current password
        if not user.check_password(current_password):
            return Response({
                'success': False,
                'data': {},
                'message': 'Current password is incorrect'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        # Check if new password is different from current
        if user.check_password(new_password):
            return Response({
                'success': False,
                'data': {},
                'message': 'New password must be different from current password'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        # Update password
        with transaction.atomic():
            user.set_password(new_password)
            user.save(update_fields=['password'])
            PasswordResetToken.objects.filter(user=user).delete()
        
        log_audit(user, 'password_changed', 'CustomUser', user.id, request=request)
        
        return Response({
            'success': True,
            'data': {},
            'message': 'Password changed successfully. Please login again with your new password.'
        }, status=status.HTTP_200_OK)


class AuditLogListView(generics.ListAPIView):
    queryset = AuditLog.objects.all().order_by('-timestamp')
    serializer_class = AuditLogSerializer
    permission_classes = [IsAdmin]
    
    def list(self, request, *args, **kwargs):
        queryset = self.get_queryset()
        serializer = self.get_serializer(queryset, many=True)
        return Response({
            'success': True,
            'data': serializer.data,
            'message': ''
        })

    def get(self, request, *args, **kwargs):
        return self.list(request, *args, **kwargs)


class AssignCommitteeView(generics.GenericAPIView):
    serializer_class = AssignCommitteeSerializer
    permission_classes = [IsAdmin]

    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        society_id = data['society_id']
        secretary_data = data['secretary']
        treasurer_data = data['treasurer']

        try:
            society = Society.objects.get(id=society_id)
        except Society.DoesNotExist:
            return Response({
                'success': False,
                'data': {},
                'message': 'Society not found'
            }, status=status.HTTP_404_NOT_FOUND)

        if CustomUser.objects.filter(email=secretary_data['email']).exists():
            return Response({
                'success': False,
                'data': {},
                'message': f"Secretary email {secretary_data['email']} already exists"
            }, status=status.HTTP_400_BAD_REQUEST)

        if CustomUser.objects.filter(email=treasurer_data['email']).exists():
            return Response({
                'success': False,
                'data': {},
                'message': f"Treasurer email {treasurer_data['email']} already exists"
            }, status=status.HTTP_400_BAD_REQUEST)

        secretary = CustomUser.objects.create_user(
            username=secretary_data['email'],
            email=secretary_data['email'],
            first_name=secretary_data.get('name', '').split()[0] if secretary_data.get('name') else '',
            last_name=' '.join(secretary_data.get('name', '').split()[1:]) if secretary_data.get('name') else '',
            phone=secretary_data.get('mobile', ''),
            password=secretary_data['password'],
            role='secretary',
            society=society,
            is_approved=True
        )

        treasurer = CustomUser.objects.create_user(
            username=treasurer_data['email'],
            email=treasurer_data['email'],
            first_name=treasurer_data.get('name', '').split()[0] if treasurer_data.get('name') else '',
            last_name=' '.join(treasurer_data.get('name', '').split()[1:]) if treasurer_data.get('name') else '',
            phone=treasurer_data.get('mobile', ''),
            password=treasurer_data['password'],
            role='treasurer',
            society=society,
            is_approved=True
        )

        CommitteeMember.objects.create(user=secretary, society=society, role='secretary')
        CommitteeMember.objects.create(user=treasurer, society=society, role='treasurer')

        society.is_active = True
        society.save(update_fields=['is_active'])

        log_audit(request.user, 'committee_assigned', 'Society', society.id, {
            'society_id': society.id,
            'secretary_id': secretary.id,
            'treasurer_id': treasurer.id
        }, request)

        return Response({
            'success': True,
            'data': {
                'society': SocietySerializer(society).data,
                'secretary': CustomUserSerializer(secretary).data,
                'treasurer': CustomUserSerializer(treasurer).data
            },
            'message': 'Committee members assigned successfully. Society is now active.'
        }, status=status.HTTP_201_CREATED)


class IsSecretaryOrTreasurer(permissions.BasePermission):
    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.role in ['secretary', 'treasurer', 'committee']


class AddResidentView(generics.GenericAPIView):
    serializer_class = AddResidentSerializer
    permission_classes = [IsSecretaryOrTreasurer]

    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        committee_user = request.user
        society = committee_user.society

        if CustomUser.objects.filter(email=data['email']).exists():
            return Response({
                'success': False,
                'data': {},
                'message': 'Email already exists'
            }, status=status.HTTP_400_BAD_REQUEST)

        if Resident.objects.filter(society=society, flat_no=data['flat_no'], wing_no=data['wing_no']).exists():
            return Response({
                'success': False,
                'data': {},
                'message': 'Flat No and Wing No combination already exists for this society'
            }, status=status.HTTP_400_BAD_REQUEST)

        user = CustomUser.objects.create_user(
            username=data['email'],
            email=data['email'],
            first_name=data.get('name', '').split()[0] if data.get('name') else '',
            last_name=' '.join(data.get('name', '').split()[1:]) if data.get('name') else '',
            phone=data.get('mobile_no', ''),
            password=data['password'],
            role='resident',
            society=society,
            is_approved=True
        )

        resident = Resident.objects.create(
            user=user,
            society=society,
            flat_no=data['flat_no'],
            wing_no=data['wing_no'],
            mobile_no=data['mobile_no']
        )

        log_audit(request.user, 'resident_added', 'Resident', resident.id, {
            'resident_id': resident.id,
            'user_id': user.id,
            'email': user.email,
            'flat_no': data['flat_no'],
            'wing_no': data['wing_no']
        }, request)

        return Response({
            'success': True,
            'data': {
                'resident': ResidentSerializer(resident).data,
                'user': CustomUserSerializer(user).data
            },
            'message': 'Resident added successfully'
        }, status=status.HTTP_201_CREATED)


class ResidentListView(generics.ListAPIView):
    serializer_class = ResidentSerializer
    permission_classes = [IsSecretaryOrTreasurer]

    def get_queryset(self):
        committee_user = self.request.user
        return Resident.objects.filter(society=committee_user.society).select_related('user', 'society')

    def list(self, request, *args, **kwargs):
        queryset = self.get_queryset()
        serializer = self.get_serializer(queryset, many=True)
        return Response({
            'success': True,
            'data': serializer.data,
            'message': ''
        })