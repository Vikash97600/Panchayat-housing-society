from django.core.management.base import BaseCommand
from django.db import transaction

from apps.accounts.models import CustomUser


class Command(BaseCommand):
    help = 'Seed database with only admin user (no society)'

    def handle(self, *args, **options):
        with transaction.atomic():

            admin, created = CustomUser.objects.get_or_create(
                email='admin@panchayat.com',
                defaults={
                    'username': 'admin',
                    'first_name': 'Super',
                    'last_name': 'Admin',
                    'role': 'admin',
                    'society': None,
                    'phone': '9900000001',
                    'is_approved': True,
                    'is_active': True
                }
            )

            if created:
                admin.set_password('Admin@123')
                admin.save()
                self.stdout.write(self.style.SUCCESS('✅ Admin user created'))
            else:
                self.stdout.write('⚠️ Admin already exists')

        self.stdout.write(self.style.SUCCESS('🚀 Admin-only database seeded successfully!'))