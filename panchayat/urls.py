from django.contrib import admin
from django.urls import path, include, reverse_lazy
from django.conf import settings
from django.conf.urls.static import static
from django.views.generic import TemplateView
from apps.accounts.views_template import login_view, register_view, admin_view, committee_view, resident_view, security_panel_view


# The API shares the login and register names. Reverse the HTML views directly.
landing = TemplateView.as_view(
    template_name='landing/home.html',
    extra_context={'login_url': reverse_lazy(login_view), 'register_url': reverse_lazy(register_view)},
)

urlpatterns = [
    path('', landing, {'resume_dashboard': True}, name='api-root'),
    path('welcome/', landing, name='welcome'),
    path('django-admin/', admin.site.urls),
    
    # Template views
    path('login/', login_view, name='login'),
    path('register/', register_view, name='register'),
    path('admin-panel/', admin_view, name='admin'),
    path('committee/', committee_view, name='committee'),
    path('resident/', resident_view, name='resident'),
    path('security-panel/', security_panel_view, name='security-panel'),
    
    # API endpoints
    path('api/auth/', include('apps.accounts.urls')),
    path('api/visitors/', include('apps.visitors.urls')),
    path('api/complaints/', include('apps.complaints.urls')),
    path('api/bylaws/', include('apps.bylaws.urls')),
    path('api/services/', include('apps.services.urls')),
    path('api/', include('apps.services.urls')),
    path('api/finance/', include('apps.finance.urls')),
    path('api/notices/', include('apps.notices.urls')),
    path('api/ai/', include('apps.ai_engine.urls')),
    path('api/chat/', include('apps.chat.urls')),
    path('api/alerts/', include('apps.alerts.urls')),
    path('api/polls/', include('apps.polls.urls')),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
