import os
import sys
import django

# Set up Django environment
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'panchayat.settings')
django.setup()

from apps.accounts.models import CustomUser

users = CustomUser.objects.all()
print(f"Total users: {users.count()}")
for u in users:
    print(f"Email: {u.email}, Role: {u.role}, Society: {u.society.name if u.society else None}, Is Approved: {u.is_approved}")
