from django.db.models.signals import post_save
from django.dispatch import receiver
from .models import Due
from .services.invoice_generator import generate_invoice_pdf
import logging

logger = logging.getLogger(__name__)

@receiver(post_save, sender=Due)
def handle_due_payment(sender, instance, created, **kwargs):
    """
    Signal handler to generate invoice when maintenance due is marked as paid.
    """
    if instance.is_paid:
        from .models import Invoice
        # Only generate if there is no invoice already created for this due
        if not Invoice.objects.filter(maintenance=instance).exists():
            try:
                generate_invoice_pdf(instance)
            except Exception as e:
                logger.error(f"Error in signal handle_due_payment: {e}", exc_info=True)
