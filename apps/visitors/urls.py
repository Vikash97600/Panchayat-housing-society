from django.urls import path
from .views import (
    VisitorListCreateView, VisitorDetailView, VisitorApprovalView,
    VisitorCheckInView, VisitorCheckOutView, VisitorVerifyPasscodeView,
    GuardListCreateView, GuardRetrieveUpdateDestroyView, VisitorDeleteOldView, VisitorExportView
)

urlpatterns = [
    path('', VisitorListCreateView.as_view(), name='visitor-list-create'),
    path('<int:pk>/', VisitorDetailView.as_view(), name='visitor-detail'),
    path('<int:pk>/approve/', VisitorApprovalView.as_view(), name='visitor-approve'),
    path('<int:pk>/check-in/', VisitorCheckInView.as_view(), name='visitor-check-in'),
    path('<int:pk>/check-out/', VisitorCheckOutView.as_view(), name='visitor-check-out'),
    path('verify-passcode/', VisitorVerifyPasscodeView.as_view(), name='visitor-verify-passcode'),
    path('guards/', GuardListCreateView.as_view(), name='guard-list-create'),
    path('guards/<int:pk>/', GuardRetrieveUpdateDestroyView.as_view(), name='guard-detail-update-delete'),
    path('delete-old/', VisitorDeleteOldView.as_view(), name='visitor-delete-old'),
    path('export/', VisitorExportView.as_view(), name='visitor-export'),
]
