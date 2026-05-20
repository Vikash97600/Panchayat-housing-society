from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView
from django.utils import timezone
from django.core.cache import cache
from django.db import transaction
from datetime import datetime
from dateutil.relativedelta import relativedelta
import json
import logging

from apps.ai_engine.gemini_client import call_gemini
from apps.accounts.views import log_audit
from .models import MaintenanceCategory, MaintenanceLedger, Due
from .serializers import (
    MaintenanceCategorySerializer, MaintenanceLedgerSerializer,
    MaintenanceLedgerCreateSerializer, DueSerializer, DueCreateSerializer,
    DueMarkPaidSerializer
)

logger = logging.getLogger(__name__)

DEFAULT_MAINTENANCE_CATEGORIES = [
    'Staff Salaries',
    'Lift AMC',
    'Generator Fuel',
    'Water Charges',
    'Sinking Fund',
    'Garden'
]


class IsAdminOrCommittee(permissions.BasePermission):
    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.role in ['admin', 'secretary', 'treasurer', 'committee']


def ensure_maintenance_categories(society):
    """Ensure default maintenance categories exist for a society."""
    for name in DEFAULT_MAINTENANCE_CATEGORIES:
        MaintenanceCategory.objects.get_or_create(
            society=society,
            name=name,
            defaults={'description': f'{name} expenses'}
        )


class MaintenanceCategoryListView(generics.ListAPIView):
    serializer_class = MaintenanceCategorySerializer
    permission_classes = [IsAdminOrCommittee]

    def get_queryset(self):
        user = self.request.user
        if user.role == 'admin':
            return MaintenanceCategory.objects.filter(society=user.society)
        return MaintenanceCategory.objects.filter(society=user.society)


class MaintenanceLedgerListView(generics.ListCreateAPIView):
    serializer_class = MaintenanceLedgerSerializer
    permission_classes = [IsAdminOrCommittee]

    def get_serializer_class(self):
        if self.request.method == 'POST':
            return MaintenanceLedgerCreateSerializer
        return MaintenanceLedgerSerializer

    def get_queryset(self):
        user = self.request.user
        if user.role == 'admin':
            queryset = MaintenanceLedger.objects.filter(society=user.society)
        else:
            queryset = MaintenanceLedger.objects.filter(society=user.society)
        
        month_param = self.request.query_params.get('month')
        if month_param:
            try:
                month_date = datetime.strptime(month_param, '%Y-%m').date().replace(day=1)
                queryset = queryset.filter(month=month_date)
            except ValueError:
                pass
        return queryset.select_related('category', 'society')

    def perform_create(self, serializer):
        serializer.save(society=self.request.user.society)


class MaintenanceSummaryView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, month):
        try:
            month_date = datetime.strptime(month, '%Y-%m').date().replace(day=1)
        except ValueError:
            month_date = timezone.now().date().replace(day=1)

        ledgers = MaintenanceLedger.objects.filter(
            society=request.user.society,
            month=month_date
        ).select_related('category')

        breakdown = []
        total = 0
        for ledger in ledgers:
            breakdown.append({
                'category': ledger.category.name,
                'amount': float(ledger.amount)
            })
            total += float(ledger.amount)

        cache_key = f"maintenance_summary_{request.user.society.id}_{month}"
        cached = cache.get(cache_key)

        ai_summary = ""
        if cached:
            ai_summary = cached
        else:
            try:
                prompt = f"""Explain this housing society maintenance expense breakdown in simple, friendly language for a resident — not an accountant.
Keep it to 2 to 3 sentences only. Mention the biggest expense.
Do not use accounting jargon.

Month: {month}
Total amount: Rs. {total}
Breakdown: {json.dumps(breakdown)}"""
                ai_summary = call_gemini(
                    system_prompt="You are a friendly housing society assistant.",
                    user_message=prompt,
                    max_tokens=200
                )
                cache.set(cache_key, ai_summary, 86400)
            except Exception as e:
                logger.error(f"Maintenance AI error: {e}")
                ai_summary = f"Total maintenance for {month}: ₹{total:,.2f}"

        return Response({
            'success': True,
            'data': {
                'month': month,
                'breakdown': breakdown,
                'total': total,
                'ai_summary': ai_summary
            },
            'message': ''
        })


class DueListCreateView(generics.ListCreateAPIView):
    permission_classes = [IsAdminOrCommittee]

    def get_serializer_class(self):
        if self.request.method == 'POST':
            return DueCreateSerializer
        return DueSerializer

    def get_queryset(self):
        queryset = Due.objects.filter(
            society=self.request.user.society
        ).select_related('resident')
        
        month_param = self.request.query_params.get('month')
        if month_param:
            try:
                month_date = datetime.strptime(month_param, '%Y-%m').date().replace(day=1)
                queryset = queryset.filter(month=month_date)
            except ValueError:
                pass
        
        return queryset.order_by('-month')


class MyDuesView(generics.ListAPIView):
    serializer_class = DueSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return Due.objects.filter(
            resident=self.request.user,
            society=self.request.user.society
        ).order_by('-month')


class DueMarkPaidView(generics.UpdateAPIView):
    serializer_class = DueMarkPaidSerializer
    permission_classes = [IsAdminOrCommittee]
    queryset = Due.objects.all()

    def update(self, request, *args, **kwargs):
        instance = self.get_object()
        instance.is_paid = True
        instance.paid_at = timezone.now()
        instance.payment_ref = request.data.get('payment_ref', '')
        instance.save()

        log_audit(request.user, 'due_marked_paid', 'Due', instance.id,
                  {'resident': instance.resident.email, 'month': str(instance.month)}, request)

        return Response({
            'success': True,
            'data': DueSerializer(instance).data,
            'message': 'Due marked as paid'
        })


class CategoryCreateView(generics.CreateAPIView):
    serializer_class = MaintenanceCategorySerializer
    permission_classes = [IsAdminOrCommittee]

    def perform_create(self, serializer):
        serializer.save(society=self.request.user.society)


class MaintenanceBulkSaveView(APIView):
    permission_classes = [IsAdminOrCommittee]

    def post(self, request):
        from apps.accounts.models import CustomUser
        
        month_str = request.data.get('month')
        if not month_str:
            return Response({'success': False, 'message': 'Month is required'}, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            month_date = datetime.strptime(month_str, '%Y-%m').date().replace(day=1)
        except ValueError:
            return Response({'success': False, 'message': 'Invalid month format'}, status=status.HTTP_400_BAD_REQUEST)

        category_map = {
            'staff_salaries': 'Staff Salaries',
            'lift_amc': 'Lift AMC',
            'generator_fuel': 'Generator Fuel',
            'water_charges': 'Water Charges',
            'sinking_fund': 'Sinking Fund',
            'garden': 'Garden'
        }

        # Ensure categories exist
        for name in category_map.values():
            MaintenanceCategory.objects.get_or_create(
                society=request.user.society,
                name=name,
                defaults={'description': f'{name} expenses'}
            )

        # Save maintenance entries
        saved_entries = []
        for key, category_name in category_map.items():
            amount = request.data.get(key, 0)
            if amount is None or amount == '':
                amount = 0
            amount = float(amount)
            
            category = MaintenanceCategory.objects.filter(
                society=request.user.society,
                name=category_name
            ).first()
            
            if category and amount > 0:
                ledger, created = MaintenanceLedger.objects.update_or_create(
                    society=request.user.society,
                    category=category,
                    month=month_date,
                    defaults={'amount': amount}
                )
                saved_entries.append({'category': category_name, 'amount': amount})

        total = sum(e['amount'] for e in saved_entries)

        # Generate dues for all residents
        # Include both CustomUser with role='resident' and Resident profiles
        from apps.accounts.models import Resident
        resident_profiles = Resident.objects.filter(society=request.user.society)
        resident_users = CustomUser.objects.filter(society=request.user.society, role='resident')
        
        # Get all unique residents from both sources
        all_residents = set()
        for profile in resident_profiles:
            all_residents.add(profile.user_id)
        for user in resident_users:
            all_residents.add(user.id)
        
        flat_count = len(all_residents)
        created_dues = 0
        
        if flat_count > 0 and total > 0:
            per_flat_amount = round(total / flat_count, 2)
            
            # Create dues for all residents
            for profile in resident_profiles:
                Due.objects.update_or_create(
                    resident=profile.user,
                    society=request.user.society,
                    month=month_date,
                    defaults={'amount': per_flat_amount, 'is_paid': False}
                )
                created_dues += 1
            
            for user in resident_users:
                # Skip if already created via Resident profile
                if user.id not in [p.user_id for p in resident_profiles]:
                    Due.objects.update_or_create(
                        resident=user,
                        society=request.user.society,
                        month=month_date,
                        defaults={'amount': per_flat_amount, 'is_paid': False}
                    )
                    created_dues += 1

        # Clear cache
        cache.delete(f"maintenance_summary_{request.user.society.id}_{month_str}")

        return Response({
            'success': True,
            'message': f'Maintenance saved. {created_dues} dues generated for {flat_count} flats.',
            'data': {
                'month': month_str,
                'entries': saved_entries,
                'total': total,
                'dues_created': created_dues,
                'flat_count': flat_count,
                'per_flat_amount': round(total / flat_count, 2) if flat_count > 0 else 0
            }
        })


from django.http import FileResponse, Http404, HttpResponseForbidden
from django.shortcuts import get_object_or_404
from .models import Invoice

class InvoiceDownloadView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, pk):
        invoice = get_object_or_404(Invoice, pk=pk)
        
        # Security check: owner of invoice or committee/admin
        user = request.user
        is_owner = (invoice.user == user)
        is_privileged = (user.role in ['admin', 'secretary', 'treasurer', 'committee'])
        
        if not (is_owner or is_privileged):
            return HttpResponseForbidden("You do not have permission to download this invoice.")
            
        if not invoice.invoice_file:
            raise Http404("Invoice file not found.")
            
        try:
            return FileResponse(invoice.invoice_file.open('rb'), content_type='application/pdf', filename=f"{invoice.invoice_number}.pdf")
        except Exception as e:
            logger.error(f"Error opening invoice file: {e}")
            raise Http404("Invoice file could not be opened.")