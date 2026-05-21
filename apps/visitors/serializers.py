import random
import string
from rest_framework import serializers
from django.contrib.auth import get_user_model
from apps.accounts.models import Society, Resident
from .models import Visitor

User = get_user_model()


class VisitorSerializer(serializers.ModelSerializer):
    resident_name = serializers.SerializerMethodField()
    created_by_name = serializers.SerializerMethodField()
    society_name = serializers.CharField(source='society.name', read_only=True)

    class Meta:
        model = Visitor
        fields = [
            'id', 'name', 'phone', 'wing', 'flat_no', 'purpose', 'status',
            'resident', 'resident_name', 'created_by', 'created_by_name',
            'society', 'society_name', 'entry_time', 'exit_time', 'passcode',
            'is_pre_approved', 'photo', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'status', 'entry_time', 'exit_time', 'passcode', 'created_at', 'updated_at']

    def get_resident_name(self, obj):
        return obj.resident.get_full_name() if obj.resident else 'N/A'

    def get_created_by_name(self, obj):
        return obj.created_by.get_full_name() if obj.created_by else 'Gate'


class VisitorCreateSerializer(serializers.ModelSerializer):
    wing = serializers.CharField(required=False, allow_blank=True)
    flat_no = serializers.CharField(required=False, allow_blank=True)
    photo = serializers.CharField(required=False, allow_blank=True, allow_null=True)

    class Meta:
        model = Visitor
        fields = ['name', 'phone', 'wing', 'flat_no', 'purpose', 'photo']

    def validate(self, data):
        request = self.context.get('request')
        if not request or not request.user.is_authenticated:
            raise serializers.ValidationError("Authentication required")
        
        user = request.user
        if user.role == 'guard':
            if not data.get('flat_no') or not data.get('wing'):
                raise serializers.ValidationError("Flat number and wing are required to log a visitor.")
        return data

    def create(self, validated_data):
        request = self.context.get('request')
        user = request.user
        society = user.society

        # Determine if creation is by a Guard or a Resident
        if user.role == 'guard':
            # Resolve Resident from flat_no and wing_no
            flat_no = validated_data.get('flat_no')
            wing = validated_data.get('wing')
            
            # Lookup resident profile or custom user
            resident_user = User.objects.filter(
                society=society,
                role='resident',
                flat_no=flat_no,
                wing=wing
            ).first()

            if not resident_user:
                resident_profile = Resident.objects.filter(
                    society=society,
                    flat_no=flat_no,
                    wing_no=wing
                ).first()
                if resident_profile:
                    resident_user = resident_profile.user

            visitor = Visitor.objects.create(
                society=society,
                name=validated_data['name'],
                phone=validated_data['phone'],
                wing=wing,
                flat_no=flat_no,
                purpose=validated_data['purpose'],
                status='pending',
                resident=resident_user,
                created_by=user,
                is_pre_approved=False,
                photo=validated_data.get('photo')
            )
            return visitor
        
        elif user.role in ['resident', 'secretary', 'treasurer', 'committee']:
            # Residents pre-approve a guest.
            # Set flat/wing to their own flat/wing if they are regular residents
            resident_profile = getattr(user, 'resident_profile', None)
            flat_no = user.flat_no or (resident_profile.flat_no if resident_profile else validated_data.get('flat_no'))
            wing = user.wing or (resident_profile.wing_no if resident_profile else validated_data.get('wing'))

            # Generate 6-digit numeric passcode
            passcode = ''.join(random.choices(string.digits, k=6))

            visitor = Visitor.objects.create(
                society=society,
                name=validated_data['name'],
                phone=validated_data['phone'],
                wing=wing or 'N/A',
                flat_no=flat_no or 'N/A',
                purpose=validated_data['purpose'],
                status='approved', # Pre-approved by resident
                resident=user,
                created_by=None,
                passcode=passcode,
                is_pre_approved=True
            )
            return visitor

        else:
            raise serializers.ValidationError("Only guards or residents can log visitors.")


class GuardCreateSerializer(serializers.Serializer):
    name = serializers.CharField()
    email = serializers.EmailField()
    phone = serializers.CharField(required=False, allow_blank=True)
    password = serializers.CharField(min_length=6)
    confirm_password = serializers.CharField()

    def validate(self, data):
        if data['password'] != data['confirm_password']:
            raise serializers.ValidationError("Passwords do not match")
        
        if User.objects.filter(email=data['email']).exists():
            raise serializers.ValidationError("Email already exists")
            
        if User.objects.filter(username=data['email']).exists():
            raise serializers.ValidationError("Username already exists")
            
        return data


class GuardUpdateSerializer(serializers.Serializer):
    name = serializers.CharField()
    email = serializers.EmailField()
    phone = serializers.CharField(required=False, allow_blank=True)
    password = serializers.CharField(required=False, min_length=6, allow_blank=True, write_only=True)
    confirm_password = serializers.CharField(required=False, allow_blank=True, write_only=True)

    def validate(self, data):
        password = data.get('password')
        confirm_password = data.get('confirm_password')
        if password or confirm_password:
            if password != confirm_password:
                raise serializers.ValidationError("Passwords do not match")
        return data

