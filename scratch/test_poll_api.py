import os
import sys
import django

# Set up Django environment
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'panchayat.settings')
django.setup()

from django.utils import timezone
from datetime import timedelta
from rest_framework.test import APIClient
from apps.accounts.models import CustomUser

def run_test():
    try:
        secretary = CustomUser.objects.get(email="secretary@splendour.com")
    except CustomUser.DoesNotExist:
        print("secretary@splendour.com does not exist!")
        return

    client = APIClient()
    client.force_authenticate(user=secretary)
    
    url = '/api/polls/'
    data = {
        "title": "Paint Mahindra Building?",
        "description": "Choose paint color style.",
        "start_time": timezone.now().isoformat(),
        "end_time": (timezone.now() + timedelta(days=1)).isoformat(),
        "allow_multiple": False,
        "is_anonymous": False,
        "show_results": True,
        "options": ["Blue", "Green"]
    }
    
    print("Sending POST request to /api/polls/...")
    response = client.post(url, data, format='json')
    print("Response status code:", response.status_code)
    print("Response data:", response.data)

if __name__ == '__main__':
    run_test()
