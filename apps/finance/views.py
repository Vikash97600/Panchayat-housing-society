from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView
from django.utils import timezone
from django.core.cache import cache
from django.db import transaction
from django.db.models import Q
from decimal import Decimal
from rest_framework import serializers
from rest_framework.exceptions import ValidationError
from rest_framework.pagination import PageNumberPagination
from apps.accounts.models import Society
from .billing import allocate_month, billable_flats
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
        user = request.user
        if not user.is_authenticated:
            return False
        if user.role == 'admin' and request.method in permissions.SAFE_METHODS:
            return True
        return user.society_id is not None and user.role in ('admin', 'secretary', 'treasurer', 'committee')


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

    @transaction.atomic
    def perform_create(self, serializer):
        society = Society.objects.select_for_update().get(pk=self.request.user.society_id)
        data = serializer.validated_data
        if data['category'].society_id != society.pk or data['amount'] < 0:
            raise ValidationError({'message': 'Invalid category or amount.'})
        month = data['month'].replace(day=1)
        if MaintenanceLedger.objects.filter(society=society, category=data['category'], month=month).exists():
            raise ValidationError({'message': 'This category already has an entry for that month.'})
        serializer.save(society=society, month=month)
        if society.dues.filter(month=month).exists():
            allocate_month(society, month)
        transaction.on_commit(lambda: cache.delete(f"maintenance_summary_{society.pk}_{month:%Y-%m}"))


class MaintenanceSummaryView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, month):
        if not request.user.society_id:
            raise ValidationError({'message': 'Select a society before viewing maintenance.'})
        try:
            month_date = datetime.strptime(month, '%Y-%m').date().replace(day=1)
        except ValueError:
            month_date = timezone.now().date().replace(day=1)

        ledgers = MaintenanceLedger.objects.filter(
            society=request.user.society,
            month=month_date
        ).select_related('category')

        breakdown = []
        total = Decimal('0.00')
        for ledger in ledgers:
            breakdown.append({
                'category': ledger.category.name,
                'amount': float(ledger.amount)
            })
            total += ledger.amount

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
                'total': float(total),
                'ai_summary': ai_summary
            },
            'message': ''
        })


class DuesPagination(PageNumberPagination):
    page_size_query_param = 'page_size'
    max_page_size = 100


class DueListCreateView(generics.ListCreateAPIView):
    pagination_class = DuesPagination

    def list(self, request, *args, **kwargs):
        response = super().list(request, *args, **kwargs)
        response.data['unpaid_count'] = self.get_queryset().filter(is_paid=False).count()
        return response

    @transaction.atomic
    def perform_create(self, serializer):
        society = Society.objects.select_for_update().get(pk=self.request.user.society_id)
        data = serializer.validated_data
        month = data['month'].replace(day=1)
        resident = data['resident']
        if resident.pk not in billable_flats(society) or data['amount'] <= 0:
            raise ValidationError({'message': 'Select a billable resident and a positive amount.'})
        if Due.objects.filter(resident=resident, month=month).exists():
            raise ValidationError({'message': 'A bill already exists for this resident and month.'})
        serializer.save(society=society, month=month)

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
        
        term = self.request.query_params.get('search', '').strip()
        if term:
            queryset = queryset.filter(
                Q(resident__first_name__icontains=term) | Q(resident__last_name__icontains=term) |
                Q(resident__flat_no__icontains=term) | Q(resident__resident_profile__flat_no__icontains=term)
            )
        return queryset.select_related('resident__resident_profile').prefetch_related(
            'invoices'
        ).order_by('-month', 'pk')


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

    def get_queryset(self):
        return Due.objects.select_for_update().filter(society=self.request.user.society)

    @transaction.atomic
    def update(self, request, *args, **kwargs):
        Society.objects.select_for_update().get(pk=request.user.society_id)
        instance = self.get_object()
        if instance.is_paid:
            return Response({'success': True, 'data': DueSerializer(instance).data, 'message': 'Already paid'})
        if instance.paid_at or instance.payment_ref or instance.invoices.exists():
            raise ValidationError({'message': 'This bill has previous payment records. Review before collecting again.'})
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        instance.is_paid = True
        instance.paid_at = timezone.now()
        instance.payment_ref = serializer.validated_data.get('payment_ref', '')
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

    @transaction.atomic
    def perform_create(self, serializer):
        society = Society.objects.select_for_update().get(pk=self.request.user.society_id)
        if society.maintenance_categories.filter(name__iexact=serializer.validated_data['name']).exists():
            raise ValidationError({'message': 'This maintenance category already exists.'})
        serializer.save(society=society)


class MaintenanceBulkSaveView(APIView):
    permission_classes = [IsAdminOrCommittee]

    @transaction.atomic
    def post(self, request):
        
        month_str = request.data.get('month') if isinstance(request.data, dict) else None
        if not month_str:
            return Response({'success': False, 'message': 'Month is required'}, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            month_date = datetime.strptime(month_str, '%Y-%m').date().replace(day=1)
        except (ValueError, TypeError):
            return Response({'success': False, 'message': 'Invalid month format'}, status=status.HTTP_400_BAD_REQUEST)

        category_map = {
            'staff_salaries': 'Staff Salaries',
            'lift_amc': 'Lift AMC',
            'generator_fuel': 'Generator Fuel',
            'water_charges': 'Water Charges',
            'sinking_fund': 'Sinking Fund',
            'garden': 'Garden'
        }

        society = Society.objects.select_for_update().get(pk=request.user.society_id)
        amount_field = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=Decimal('0'))
        if not category_map.keys() & request.data.keys():
            raise ValidationError({'message': 'Provide at least one maintenance amount.'})
        for key, name in category_map.items():
            if key not in request.data:
                continue
            raw = request.data[key]
            try:
                amount = amount_field.run_validation(0 if raw in (None, '') else raw)
            except ValidationError:
                raise ValidationError({'message': f'Enter a valid non-negative amount for {name} with up to two decimal places.'})
            try:
                category, _ = MaintenanceCategory.objects.get_or_create(society=society, name=name)
            except MaintenanceCategory.MultipleObjectsReturned:
                raise ValidationError({'message': f'Review duplicate categories for {name} before saving.'})
            MaintenanceLedger.objects.update_or_create(
                society=society, category=category, month=month_date, defaults={'amount': amount}
            )

        entries, total, count, removed = allocate_month(society, month_date)
        log_audit(request.user, 'maintenance_saved', 'Society', society.pk, {
            'month': month_str, 'total': str(total), 'flat_count': count, 'removed_unpaid': removed
        }, request)
        transaction.on_commit(lambda: cache.delete(f'maintenance_summary_{society.pk}_{month_str}'))
        billed = count if total else 0
        return Response({
            'success': True,
            'message': f'Maintenance saved. {billed} flats billed.',
            'data': {
                'month': month_str, 'total': float(total), 'flat_count': count,
                'entries': [{'category': e.category.name, 'amount': float(e.amount)} for e in entries],
                'dues_created': billed, 'per_flat_amount': float(round(total / count, 2)) if count else 0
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
        
        if invoice.maintenance.society_id != user.society_id or not (is_owner or is_privileged):
            return HttpResponseForbidden("You do not have permission to download this invoice.")
            
        if not invoice.invoice_file:
            raise Http404("Invoice file not found.")
            
        try:
            return FileResponse(invoice.invoice_file.open('rb'), content_type='application/pdf', filename=f"{invoice.invoice_number}.pdf")
        except Exception as e:
            logger.error(f"Error opening invoice file: {e}")
            raise Http404("Invoice file could not be opened.")