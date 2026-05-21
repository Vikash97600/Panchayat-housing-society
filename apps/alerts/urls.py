from django.urls import path
from . import views

urlpatterns = [
    path('', views.AlertListCreateView.as_view(), name='alert-list-create'),
    path('<int:pk>/cancel/', views.AlertCancelView.as_view(), name='alert-cancel'),
    path('<int:pk>/resolve/', views.AlertResolveView.as_view(), name='alert-resolve'),
]
