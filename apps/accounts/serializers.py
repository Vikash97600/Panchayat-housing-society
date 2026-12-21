from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as ModelError
from django.db import IntegrityError, transaction
from rest_framework import serializers
from .models import CustomUser, Society, AuditLog, CommitteeMember, Resident


class SocietySerializer(serializers.ModelSerializer):
    class Meta:
        model = Society
        fields = '__all__'
        read_only_fields = ['is_active']


class CustomUserSerializer(serializers.ModelSerializer):
    society_name = serializers.CharField(source='society.name', read_only=True)
    flat_no = serializers.SerializerMethodField()
    wing = serializers.SerializerMethodField()
    full_name = serializers.SerializerMethodField()

    class Meta:
        model = CustomUser
        fields = ['id', 'email', 'full_name', 'role', 'flat_no', 'wing', 'phone', 
                  'society', 'society_name', 'is_approved', 'is_active', 'created_at', 'last_login']
        read_only_fields = ['created_at', 'last_login']

    def get_full_name(self, obj):
        return obj.get_full_name()
    
    def get_flat_no(self, obj):
        if obj.flat_no:
            return obj.flat_no
        if hasattr(obj, 'resident_profile') and obj.resident_profile:
            return obj.resident_profile.flat_no
        return None
    
    def get_wing(self, obj):
        if obj.wing:
            return obj.wing
        if hasattr(obj, 'resident_profile') and obj.resident_profile:
            return obj.resident_profile.wing_no
        return None


class CustomUserCreateSerializer(serializers.Serializer):
    email = serializers.EmailField(max_length=150)
    first_name = serializers.CharField(max_length=150)
    last_name = serializers.CharField(max_length=150, allow_blank=True, default='')
    phone = serializers.RegexField(r'^\+?[0-9]{10,14}$', error_messages={
        'invalid': 'Enter a phone number with 10 to 14 digits.'
    })
    society = serializers.PrimaryKeyRelatedField(queryset=Society.objects.filter(is_active=True))
    flat_no = serializers.CharField(max_length=20)
    wing = serializers.CharField(max_length=10)
    role = serializers.ChoiceField(choices=['resident'], default='resident')
    password = serializers.CharField(write_only=True, trim_whitespace=False)
    password_confirm = serializers.CharField(write_only=True, trim_whitespace=False)

    def get_fields(self):
        fields = super().get_fields()
        request = self.context.get('request')
        if request and request.user.is_authenticated and getattr(request.user, 'role', None) == 'admin':
            fields['role'] = serializers.ChoiceField(choices=['resident', 'committee', 'admin'])
            values = getattr(self, 'initial_data', {})
            if isinstance(values, dict) and values.get('role') in ('committee', 'admin'):
                for name in ('flat_no', 'wing', 'phone'):
                    fields[name].required = False
                    fields[name].allow_blank = True
                if values['role'] == 'admin':
                    fields['society'].required = False
        return fields

    def validate_email(self, value):
        if CustomUser.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError('This email is already registered.')
        return value.lower()

    def validate(self, data):
        for field in ('first_name', 'last_name', 'flat_no', 'wing'):
            if any(char in data.get(field, '') for char in '<>'):
                raise serializers.ValidationError({field: 'Enter plain text without angle brackets.'})
        if data.pop('password_confirm') != data['password']:
            raise serializers.ValidationError({'password_confirm': 'Passwords do not match.'})
        data['username'] = data['email']
        validate_password(data['password'], CustomUser(**data))
        if data['role'] == 'resident' and Resident.objects.filter(
                                   society=data['society'], flat_no__iexact=data['flat_no'],
                                   wing_no__iexact=data['wing']).exists():
            raise serializers.ValidationError({'flat_no': 'This flat already has a resident. Contact your committee.'})
        return data

    def create(self, validated_data):
        try:
            with transaction.atomic():
                return CustomUser.objects.create_user(is_approved=False, **validated_data)
        except (IntegrityError, ModelError) as exc:
            raise serializers.ValidationError({'email': 'Unable to register with these details.'}) from exc


class UserLoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(trim_whitespace=False)


class UserProfileSerializer(serializers.ModelSerializer):
    society_name = serializers.CharField(source='society.name', read_only=True)
    flat_no = serializers.SerializerMethodField()
    wing = serializers.SerializerMethodField()
    full_name = serializers.SerializerMethodField()

    class Meta:
        model = CustomUser
        fields = ['id', 'email', 'full_name', 'role', 'flat_no', 'wing', 'phone', 
                  'society', 'society_name', 'is_approved', 'is_active', 'created_at', 'last_login']
        read_only_fields = ['created_at', 'last_login', 'role', 'society', 'is_approved', 'is_active']

    def validate_email(self, value):
        if CustomUser.objects.filter(email__iexact=value).exclude(pk=self.instance.pk).exists():
            raise serializers.ValidationError('This email is already registered.')
        return value

    def get_full_name(self, obj):
        return obj.get_full_name()
    
    def get_flat_no(self, obj):
        if obj.flat_no:
            return obj.flat_no
        if hasattr(obj, 'resident_profile') and obj.resident_profile:
            return obj.resident_profile.flat_no
        return None
    
    def get_wing(self, obj):
        if obj.wing:
            return obj.wing
        if hasattr(obj, 'resident_profile') and obj.resident_profile:
            return obj.resident_profile.wing_no
        return None


class ForgotPasswordSerializer(serializers.Serializer):
    email = serializers.EmailField()


class ResetPasswordSerializer(serializers.Serializer):
    token = serializers.CharField(max_length=128)
    password = serializers.CharField(trim_whitespace=False)
    password_confirm = serializers.CharField(trim_whitespace=False)

    def validate(self, data):
        if data['password'] != data['password_confirm']:
            raise serializers.ValidationError("Passwords do not match")
        return data


class ChangePasswordSerializer(serializers.Serializer):
    current_password = serializers.CharField()
    new_password = serializers.CharField(min_length=6)
    confirm_password = serializers.CharField(min_length=6)

    def validate(self, data):
        if data['new_password'] != data['confirm_password']:
            raise serializers.ValidationError("New passwords do not match")
        return data


class AuditLogSerializer(serializers.ModelSerializer):
    user_name = serializers.SerializerMethodField()
    
    class Meta:
        model = AuditLog
        fields = ['id', 'user_name', 'action', 'model_name', 'object_id', 'details', 'ip_address', 'timestamp']
        read_only_fields = ['timestamp']
    
    def get_user_name(self, obj):
        return obj.user.get_full_name() if obj.user else 'System'


class CommitteeMemberSerializer(serializers.ModelSerializer):
    user_name = serializers.SerializerMethodField()
    user_email = serializers.EmailField(source='user.email', read_only=True)

    class Meta:
        model = CommitteeMember
        fields = ['id', 'user', 'user_name', 'user_email', 'society', 'role', 'created_at']
        read_only_fields = ['created_at']

    def get_user_name(self, obj):
        return obj.user.get_full_name() if obj.user else ''


class AssignCommitteeSerializer(serializers.Serializer):
    society_id = serializers.IntegerField()
    secretary = serializers.DictField()
    treasurer = serializers.DictField()


class ResidentSerializer(serializers.ModelSerializer):
    user_name = serializers.SerializerMethodField()
    user_email = serializers.EmailField(source='user.email', read_only=True)

    class Meta:
        model = Resident
        fields = ['id', 'user', 'user_name', 'user_email', 'society', 'flat_no', 'wing_no', 'mobile_no', 'created_at']
        read_only_fields = ['created_at']

    def get_user_name(self, obj):
        return obj.user.get_full_name() if obj.user else ''


class AddResidentSerializer(serializers.Serializer):
    name = serializers.CharField()
    email = serializers.EmailField()
    mobile_no = serializers.CharField()
    flat_no = serializers.CharField()
    wing_no = serializers.CharField()
    password = serializers.CharField(min_length=6)
    confirm_password = serializers.CharField()

    def validate(self, data):
        if data['password'] != data['confirm_password']:
            raise serializers.ValidationError("Passwords do not match")
        return data
