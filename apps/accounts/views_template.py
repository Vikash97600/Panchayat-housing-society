from django.shortcuts import render

from .models import Society

def login_view(request):
    return render(request, 'login.html')

def register_view(request):
    societies = Society.objects.filter(is_active=True).order_by('name', 'city').values('id', 'name', 'city')
    return render(request, 'register.html', {'societies': societies})

def admin_view(request):
    return render(request, 'admin.html')

def committee_view(request):
    return render(request, 'committee.html')

def resident_view(request):
    return render(request, 'resident.html')

def security_panel_view(request):
    return render(request, 'security_panel.html')