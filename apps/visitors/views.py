import csv
import datetime
from datetime import timedelta
from django.http import HttpResponse
from django.utils import timezone
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from django.contrib.auth import get_user_model
from django.db import transaction
from django.shortcuts import get_object_or_404

from apps.accounts.views import IsSecretaryOrTreasurer
from .models import Visitor
from .serializers import VisitorSerializer, VisitorCreateSerializer, GuardCreateSerializer, GuardUpdateSerializer

User = get_user_model()


class IsGuard(permissions.BasePermission):
    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.role == 'guard'


class IsGuardOrCommittee(permissions.BasePermission):
    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.role in ['guard', 'secretary', 'treasurer', 'committee']


class VisitorListCreateView(generics.ListCreateAPIView):
    permission_classes = [permissions.IsAuthenticated]

    def get_serializer_class(self):
        if self.request.method == 'POST':
            return VisitorCreateSerializer
        return VisitorSerializer

    def get_queryset(self):
        user = self.request.user
        queryset = Visitor.objects.all().select_related('society', 'resident', 'created_by')
        
        if user.role == 'admin':
            pass
        elif user.role == 'guard' or user.role in ['secretary', 'treasurer', 'committee']:
            # Guards and committee see all visitors in their society
            queryset = queryset.filter(society=user.society)
        else:
            # Residents see visitors linked to their user account
            queryset = queryset.filter(resident=user)

        # Apply search and filters
        name = self.request.query_params.get('name')
        date = self.request.query_params.get('date')
        month = self.request.query_params.get('month')

        if name:
            queryset = queryset.filter(name__icontains=name)
        if date:
            try:
                # Parse date string YYYY-MM-DD
                parsed_date = datetime.datetime.strptime(date, '%Y-%m-%d').date()
                start_dt = datetime.datetime.combine(parsed_date, datetime.time.min)
                end_dt = datetime.datetime.combine(parsed_date, datetime.time.max)
                if timezone.is_naive(start_dt):
                    start_dt = timezone.make_aware(start_dt)
                if timezone.is_naive(end_dt):
                    end_dt = timezone.make_aware(end_dt)
                queryset = queryset.filter(created_at__range=(start_dt, end_dt))
            except ValueError:
                pass
        if month:
            # Format expected: YYYY-MM
            try:
                year, month_num = map(int, month.split('-'))
                start_date = datetime.date(year, month_num, 1)
                if month_num == 12:
                    end_date = datetime.date(year + 1, 1, 1) - timedelta(days=1)
                else:
                    end_date = datetime.date(year, month_num + 1, 1) - timedelta(days=1)
                start_dt = datetime.datetime.combine(start_date, datetime.time.min)
                end_dt = datetime.datetime.combine(end_date, datetime.time.max)
                if timezone.is_naive(start_dt):
                    start_dt = timezone.make_aware(start_dt)
                if timezone.is_naive(end_dt):
                    end_dt = timezone.make_aware(end_dt)
                queryset = queryset.filter(created_at__range=(start_dt, end_dt))
            except ValueError:
                pass

        return queryset

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        serializer = self.get_serializer(queryset, many=True)
        return Response({
            'success': True,
            'data': serializer.data,
            'message': ''
        })

    def create(self, request, *args, **kwargs):
        # Check for active emergency in the same society
        from apps.alerts.models import EmergencyAlert
        active_emergency = EmergencyAlert.objects.filter(
            society=request.user.society,
            status='active'
        ).exists()
        if active_emergency:
            return Response({
                'success': False,
                'message': 'Emergency Active — Entry Restricted'
            }, status=status.HTTP_400_BAD_REQUEST)

        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        visitor = serializer.save()
        
        return Response({
            'success': True,
            'data': VisitorSerializer(visitor).data,
            'message': 'Visitor registered successfully'
        }, status=status.HTTP_201_CREATED)


class VisitorDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = VisitorSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        queryset = Visitor.objects.all().select_related('society', 'resident', 'created_by')
        
        if user.role == 'admin':
            return queryset
        elif user.role == 'guard' or user.role in ['secretary', 'treasurer', 'committee']:
            return queryset.filter(society=user.society)
        else:
            return queryset.filter(resident=user)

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
        self.perform_update(serializer)
        return Response({
            'success': True,
            'data': serializer.data,
            'message': 'Visitor details updated'
        })

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        self.perform_destroy(instance)
        return Response({
            'success': True,
            'message': 'Visitor deleted successfully'
        })


class VisitorApprovalView(generics.GenericAPIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, pk):
        try:
            # Filter queryset by resident to ensure only the authorized resident (or society committee) can approve
            user = request.user
            if user.role in ['secretary', 'treasurer', 'committee']:
                visitor = Visitor.objects.get(id=pk, society=user.society)
            else:
                visitor = Visitor.objects.get(id=pk, resident=user)
        except Visitor.DoesNotExist:
            return Response({
                'success': False,
                'message': 'Visitor request not found'
            }, status=status.HTTP_404_NOT_FOUND)

        action = request.data.get('action')
        if action not in ['approve', 'deny']:
            return Response({
                'success': False,
                'message': "Action must be 'approve' or 'deny'"
            }, status=status.HTTP_400_BAD_REQUEST)

        visitor.status = 'approved' if action == 'approve' else 'denied'
        visitor.save(update_fields=['status'])

        return Response({
            'success': True,
            'data': VisitorSerializer(visitor).data,
            'message': f"Visitor request {action}d successfully"
        })


class VisitorCheckInView(generics.GenericAPIView):
    permission_classes = [IsGuard]

    def post(self, request, pk):
        # Check for active emergency in the same society
        from apps.alerts.models import EmergencyAlert
        active_emergency = EmergencyAlert.objects.filter(
            society=request.user.society,
            status='active'
        ).exists()
        if active_emergency:
            return Response({
                'success': False,
                'message': 'Emergency Active — Entry Restricted'
            }, status=status.HTTP_400_BAD_REQUEST)

        try:
            visitor = Visitor.objects.get(id=pk, society=request.user.society)
        except Visitor.DoesNotExist:
            return Response({
                'success': False,
                'message': 'Visitor not found'
            }, status=status.HTTP_404_NOT_FOUND)

        if visitor.status not in ['approved', 'pending']:
            return Response({
                'success': False,
                'message': f"Cannot check-in visitor with status: {visitor.status}"
            }, status=status.HTTP_400_BAD_REQUEST)

        visitor.status = 'entered'
        visitor.entry_time = timezone.now()
        visitor.save(update_fields=['status', 'entry_time'])

        return Response({
            'success': True,
            'data': VisitorSerializer(visitor).data,
            'message': 'Visitor marked inside society'
        })


class VisitorCheckOutView(generics.GenericAPIView):
    permission_classes = [IsGuard]

    def post(self, request, pk):
        try:
            visitor = Visitor.objects.get(id=pk, society=request.user.society)
        except Visitor.DoesNotExist:
            return Response({
                'success': False,
                'message': 'Visitor not found'
            }, status=status.HTTP_404_NOT_FOUND)

        if visitor.status != 'entered':
            return Response({
                'success': False,
                'message': "Visitor is not marked inside the society"
            }, status=status.HTTP_400_BAD_REQUEST)

        visitor.status = 'exited'
        visitor.exit_time = timezone.now()
        visitor.save(update_fields=['status', 'exit_time'])

        return Response({
            'success': True,
            'data': VisitorSerializer(visitor).data,
            'message': 'Visitor checked out successfully'
        })


class VisitorVerifyPasscodeView(generics.GenericAPIView):
    permission_classes = [IsGuard]

    def post(self, request):
        # Check for active emergency in the same society
        from apps.alerts.models import EmergencyAlert
        active_emergency = EmergencyAlert.objects.filter(
            society=request.user.society,
            status='active'
        ).exists()
        if active_emergency:
            return Response({
                'success': False,
                'message': 'Emergency Active — Entry Restricted'
            }, status=status.HTTP_400_BAD_REQUEST)

        passcode = request.data.get('passcode')
        if not passcode:
            return Response({
                'success': False,
                'message': 'Passcode is required'
            }, status=status.HTTP_400_BAD_REQUEST)

        # Look up approved/pre-approved visitor with this passcode in the guard's society
        visitor = Visitor.objects.filter(
            society=request.user.society,
            passcode=passcode,
            status='approved',
            is_pre_approved=True
        ).first()

        if not visitor:
            return Response({
                'success': False,
                'message': 'Invalid passcode or visitor already checked in'
            }, status=status.HTTP_404_NOT_FOUND)

        return Response({
            'success': True,
            'data': VisitorSerializer(visitor).data,
            'message': 'Passcode verified successfully. You can now check them in.'
        })


class GuardListCreateView(generics.ListCreateAPIView):
    permission_classes = [IsSecretaryOrTreasurer]
    serializer_class = GuardCreateSerializer

    def get_queryset(self):
        # Filter users by role='guard' and society
        return User.objects.filter(role='guard', society=self.request.user.society)

    def list(self, request, *args, **kwargs):
        guards = self.get_queryset()
        data = [{
            'id': guard.id,
            'name': guard.get_full_name(),
            'email': guard.email,
            'phone': guard.phone,
            'is_active': guard.is_active,
            'created_at': guard.created_at
        } for guard in guards]
        return Response({
            'success': True,
            'data': data,
            'message': ''
        })

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        with transaction.atomic():
            guard = User.objects.create_user(
                username=data['email'],
                email=data['email'],
                first_name=data['name'].split()[0] if len(data['name'].split()) > 0 else data['name'],
                last_name=' '.join(data['name'].split()[1:]) if len(data['name'].split()) > 1 else '',
                phone=data.get('phone', ''),
                password=data['password'],
                role='guard',
                society=request.user.society,
                is_approved=True # Guards are pre-approved by the committee
            )

        return Response({
            'success': True,
            'data': {
                'id': guard.id,
                'name': guard.get_full_name(),
                'email': guard.email,
                'phone': guard.phone,
                'is_active': guard.is_active
            },
            'message': 'Security Guard added successfully'
        }, status=status.HTTP_201_CREATED)


class GuardRetrieveUpdateDestroyView(generics.RetrieveUpdateDestroyAPIView):
    permission_classes = [IsSecretaryOrTreasurer]

    def get_queryset(self):
        return User.objects.filter(role='guard', society=self.request.user.society)

    def get_serializer_class(self):
        if self.request.method in ['PUT', 'PATCH']:
            return GuardUpdateSerializer
        return GuardCreateSerializer

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        return Response({
            'success': True,
            'data': {
                'id': instance.id,
                'name': instance.get_full_name(),
                'email': instance.email,
                'phone': instance.phone,
                'is_active': instance.is_active
            }
        })

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop('partial', False)
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        with transaction.atomic():
            email = data.get('email')
            if email:
                if User.objects.filter(email=email).exclude(pk=instance.pk).exists() or \
                   User.objects.filter(username=email).exclude(pk=instance.pk).exists():
                    return Response({
                        'success': False,
                        'message': 'Username or email already exists'
                    }, status=status.HTTP_400_BAD_REQUEST)
                instance.email = email
                instance.username = email

            name = data.get('name')
            if name:
                parts = name.split()
                instance.first_name = parts[0] if len(parts) > 0 else name
                instance.last_name = ' '.join(parts[1:]) if len(parts) > 1 else ''

            if 'phone' in data:
                instance.phone = data['phone']

            password = data.get('password')
            if password:
                instance.set_password(password)

            instance.save()

        return Response({
            'success': True,
            'data': {
                'id': instance.id,
                'name': instance.get_full_name(),
                'email': instance.email,
                'phone': instance.phone,
                'is_active': instance.is_active
            },
            'message': 'Security Guard updated successfully'
        })

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        name = instance.get_full_name()
        instance.delete()
        return Response({
            'success': True,
            'message': f"Security Guard '{name}' deleted successfully"
        })


class VisitorDeleteOldView(generics.GenericAPIView):
    permission_classes = [IsGuardOrCommittee]

    def delete(self, request):
        user = request.user
        one_month_ago = timezone.now() - timedelta(days=30)
        
        old_visitors = Visitor.objects.filter(
            society=user.society,
            created_at__lt=one_month_ago
        )
        count = old_visitors.count()
        old_visitors.delete()
        
        return Response({
            'success': True,
            'message': f"Deleted {count} visitor logs older than a month."
        })


class VisitorExportView(generics.GenericAPIView):
    permission_classes = [IsGuardOrCommittee]

    def get(self, request):
        user = request.user
        date_str = request.query_params.get('date')
        if not date_str:
            return Response({
                'success': False,
                'message': 'Date parameter is required'
            }, status=status.HTTP_400_BAD_REQUEST)

        # Filter by date and society (range-based)
        try:
            parsed_date = datetime.datetime.strptime(date_str, '%Y-%m-%d').date()
            start_dt = datetime.datetime.combine(parsed_date, datetime.time.min)
            end_dt = datetime.datetime.combine(parsed_date, datetime.time.max)
            if timezone.is_naive(start_dt):
                start_dt = timezone.make_aware(start_dt)
            if timezone.is_naive(end_dt):
                end_dt = timezone.make_aware(end_dt)
            queryset = Visitor.objects.filter(
                society=user.society,
                created_at__range=(start_dt, end_dt)
            ).select_related('resident')
        except ValueError:
            return Response({
                'success': False,
                'message': 'Invalid date format. Expected YYYY-MM-DD'
            }, status=status.HTTP_400_BAD_REQUEST)

        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = f'attachment; filename="visitor_logs_{date_str}.csv"'

        writer = csv.writer(response)
        writer.writerow(['Visitor Name', 'Phone', 'Wing', 'Flat No', 'Purpose', 'Status', 'Host Resident', 'Entry Time', 'Exit Time', 'Created At'])

        for v in queryset:
            writer.writerow([
                v.name,
                v.phone,
                v.wing,
                v.flat_no,
                v.purpose,
                v.status,
                v.resident.get_full_name() if v.resident else 'N/A',
                v.entry_time.isoformat() if v.entry_time else '-',
                v.exit_time.isoformat() if v.exit_time else '-',
                v.created_at.isoformat()
            ])

        return response
