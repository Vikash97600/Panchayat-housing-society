"""Monthly maintenance allocation. Callers serialize writes on the society row."""
from decimal import Decimal

from rest_framework.exceptions import ValidationError

from apps.accounts.models import CustomUser
from .models import Due, MaintenanceLedger


def billable_flats(society):
    users = CustomUser.objects.filter(
        society=society, role='resident', is_active=True, is_approved=True
    ).select_related('resident_profile').order_by('pk')
    flats = {}
    for user in users:
        profile = getattr(user, 'resident_profile', None)
        if profile and profile.society_id != society.pk:
            raise ValidationError({'message': 'Correct the resident society assignment before billing.'})
        wing, flat = (profile.wing_no, profile.flat_no) if profile else (user.wing, user.flat_no)
        if not (flat or '').strip():
            raise ValidationError({'message': 'An approved resident is missing a flat number.'})
        key = ((wing or '').strip().casefold(), flat.strip().casefold())
        # Prefer the registered flat holder over legacy accounts sharing that flat.
        if profile or key not in flats:
            flats[key] = user.pk
    return [flats[key] for key in sorted(flats)]


def allocate_month(society, month):
    entries = MaintenanceLedger.objects.filter(society=society, month=month).select_related('category')
    total = sum((entry.amount for entry in entries), Decimal('0.00'))
    residents = billable_flats(society)
    amounts = {}
    if residents and total:
        base, remainder = divmod(int(total * 100), len(residents))
        for index, resident_id in enumerate(residents):
            amount = Decimal(base + (index < remainder)).scaleb(-2)
            if amount > Decimal('99999999.99') or amount <= 0:
                raise ValidationError({'message': 'Check the monthly amount for each flat.'})
            amounts[resident_id] = amount

    existing = Due.objects.select_for_update().filter(society=society, month=month)
    removed = []
    for due in existing:
        target = amounts.pop(due.resident_id, None)
        if due.amount == target:
            continue
        if due.is_paid or due.paid_at or due.payment_ref or due.invoices.exists():
            raise ValidationError({'message': 'This change would alter a settled bill. Review the payments before revising this month.'})
        if target is None:
            removed.append({'id': due.pk, 'resident': due.resident_id, 'amount': str(due.amount)})
            due.delete()
        else:
            due.amount = target
            due.save(update_fields=['amount'])

    Due.objects.bulk_create([
        Due(society=society, month=month, resident_id=uid, amount=amount)
        for uid, amount in amounts.items()
    ])
    return entries, total, len(residents), removed
