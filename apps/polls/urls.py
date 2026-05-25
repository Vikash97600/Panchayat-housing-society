from django.urls import path
from .views import PollListCreateView, PollDetailDeleteView, VoteAPIView

app_name = 'polls'

urlpatterns = [
    path('', PollListCreateView.as_view(), name='poll-list-create'),
    path('<int:pk>/', PollDetailDeleteView.as_view(), name='poll-detail-delete'),
    path('<int:pk>/vote/', VoteAPIView.as_view(), name='poll-vote'),
]
