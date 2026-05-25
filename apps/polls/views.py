from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView
from django.db.models import Count, Prefetch
from django.utils import timezone
import logging

from apps.accounts.views import log_audit
from .models import Poll, Option, Vote
from .serializers import (
    PollListSerializer, PollDetailSerializer, PollCreateSerializer, PollUpdateSerializer, VoteSerializer
)

logger = logging.getLogger(__name__)


class IsAdminOrCommittee(permissions.BasePermission):
    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.role in ['admin', 'secretary', 'treasurer', 'committee']


class PollListCreateView(generics.ListCreateAPIView):
    permission_classes = [permissions.IsAuthenticated]

    def get_serializer_class(self):
        if self.request.method == 'POST':
            return PollCreateSerializer
        return PollListSerializer

    def get_permissions(self):
        if self.request.method == 'POST':
            return [IsAdminOrCommittee()]
        return super().get_permissions()

    def get_queryset(self):
        user = self.request.user
        queryset = Poll.objects.filter(society=user.society).prefetch_related(
            Prefetch('options', queryset=Option.objects.annotate(vote_count=Count('votes'))),
            'votes'
        ).annotate(total_votes_count=Count('votes', distinct=True)).order_by('-created_at')

        status_filter = self.request.query_params.get('status')
        now = timezone.now()
        if status_filter == 'active':
            queryset = queryset.filter(is_active=True, start_time__lte=now, end_time__gte=now)
        elif status_filter == 'expired':
            queryset = queryset.filter(end_time__lt=now)

        return queryset

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        poll = serializer.save()
        log_audit(request.user, 'poll_created', 'Poll', poll.id, {'title': poll.title}, request)
        
        # Return updated serialized poll structure
        return Response({
            'success': True,
            'data': PollListSerializer(poll, context={'request': request}).data,
            'message': 'Poll created successfully'
        }, status=status.HTTP_201_CREATED)


class PollDetailDeleteView(generics.RetrieveUpdateDestroyAPIView):
    permission_classes = [permissions.IsAuthenticated]

    def get_serializer_class(self):
        if self.request.method in ['PUT', 'PATCH']:
            return PollUpdateSerializer
        return PollDetailSerializer

    def get_permissions(self):
        if self.request.method in ['DELETE', 'PUT', 'PATCH']:
            return [IsAdminOrCommittee()]
        return super().get_permissions()

    def get_queryset(self):
        user = self.request.user
        return Poll.objects.filter(society=user.society).prefetch_related(
            Prefetch('options', queryset=Option.objects.annotate(vote_count=Count('votes'))),
            'votes'
        ).annotate(total_votes_count=Count('votes', distinct=True)).order_by('-created_at')

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop('partial', False)
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        self.perform_update(serializer)
        
        log_audit(request.user, 'poll_updated', 'Poll', instance.id, {'title': instance.title}, request)
        
        # Return detail format of the updated poll
        return Response({
            'success': True,
            'data': PollDetailSerializer(instance, context={'request': request}).data,
            'message': 'Poll updated successfully'
        })

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        poll_id = instance.id
        poll_title = instance.title
        instance.delete()
        log_audit(request.user, 'poll_deleted', 'Poll', poll_id, {'title': poll_title}, request)
        return Response({
            'success': True,
            'message': 'Poll deleted successfully'
        })


class VoteAPIView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, pk):
        serializer = VoteSerializer(
            data=request.data,
            context={'request': request, 'poll_id': pk}
        )
        if not serializer.is_valid():
            # Get the first validation error message and return as standard error message
            error_key = next(iter(serializer.errors))
            error_msg = serializer.errors[error_key]
            if isinstance(error_msg, list):
                error_msg = error_msg[0]
            elif isinstance(error_msg, dict):
                error_msg = str(error_msg)
            return Response({
                'success': False,
                'message': error_msg
            }, status=status.HTTP_400_BAD_REQUEST)

        vote = serializer.save()
        log_audit(request.user, 'poll_voted', 'Vote', vote.id, {'poll_id': pk, 'option_id': vote.option.id}, request)

        # Get updated poll details with vote counts annotated
        poll = Poll.objects.prefetch_related(
            Prefetch('options', queryset=Option.objects.annotate(vote_count=Count('votes'))),
            'votes'
        ).annotate(total_votes_count=Count('votes', distinct=True)).get(id=pk)

        return Response({
            'success': True,
            'data': PollDetailSerializer(poll, context={'request': request}).data,
            'message': 'Your vote has been cast successfully'
        })
