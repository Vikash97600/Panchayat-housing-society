from rest_framework import serializers
from django.utils import timezone
from apps.accounts.models import CustomUser
from .models import Poll, Option, Vote


class OptionSerializer(serializers.ModelSerializer):
    vote_count = serializers.SerializerMethodField()
    percentage = serializers.SerializerMethodField()

    class Meta:
        model = Option
        fields = ['id', 'text', 'vote_count', 'percentage']

    def get_vote_count(self, obj):
        return getattr(obj, 'vote_count', obj.votes.count())

    def get_percentage(self, obj):
        total_votes = getattr(obj.poll, 'total_votes_count', obj.poll.votes.count())
        if total_votes > 0:
            vote_count = self.get_vote_count(obj)
            return round((vote_count / total_votes) * 100, 2)
        return 0.0


class PollListSerializer(serializers.ModelSerializer):
    options = OptionSerializer(many=True, read_only=True)
    has_voted = serializers.SerializerMethodField()
    voted_option_id = serializers.SerializerMethodField()
    created_by_name = serializers.CharField(source='created_by.get_full_name', read_only=True)
    total_votes = serializers.SerializerMethodField()
    is_expired = serializers.SerializerMethodField()

    class Meta:
        model = Poll
        fields = [
            'id', 'title', 'description', 'created_by', 'created_by_name',
            'start_time', 'end_time', 'is_active', 'allow_multiple',
            'is_anonymous', 'show_results', 'created_at', 'options',
            'has_voted', 'voted_option_id', 'total_votes', 'is_expired'
        ]

    def get_has_voted(self, obj):
        request = self.context.get('request')
        if request and request.user.is_authenticated:
            return obj.votes.filter(user=request.user).exists()
        return False

    def get_voted_option_id(self, obj):
        request = self.context.get('request')
        if request and request.user.is_authenticated:
            vote = obj.votes.filter(user=request.user).first()
            if vote:
                return vote.option.id
        return None

    def get_total_votes(self, obj):
        return getattr(obj, 'total_votes_count', obj.votes.count())

    def get_is_expired(self, obj):
        return timezone.now() > obj.end_time


class PollDetailSerializer(serializers.ModelSerializer):
    options = OptionSerializer(many=True, read_only=True)
    has_voted = serializers.SerializerMethodField()
    voted_option_id = serializers.SerializerMethodField()
    created_by_name = serializers.CharField(source='created_by.get_full_name', read_only=True)
    total_votes = serializers.SerializerMethodField()
    is_expired = serializers.SerializerMethodField()
    total_residents = serializers.SerializerMethodField()
    participation_percentage = serializers.SerializerMethodField()
    voters = serializers.SerializerMethodField()

    class Meta:
        model = Poll
        fields = [
            'id', 'society', 'title', 'description', 'created_by', 'created_by_name',
            'start_time', 'end_time', 'is_active', 'allow_multiple',
            'is_anonymous', 'show_results', 'created_at', 'options',
            'has_voted', 'voted_option_id', 'total_votes', 'is_expired',
            'total_residents', 'participation_percentage', 'voters'
        ]

    def get_has_voted(self, obj):
        request = self.context.get('request')
        if request and request.user.is_authenticated:
            return obj.votes.filter(user=request.user).exists()
        return False

    def get_voted_option_id(self, obj):
        request = self.context.get('request')
        if request and request.user.is_authenticated:
            vote = obj.votes.filter(user=request.user).first()
            if vote:
                return vote.option.id
        return None

    def get_total_votes(self, obj):
        return getattr(obj, 'total_votes_count', obj.votes.count())

    def get_is_expired(self, obj):
        return timezone.now() > obj.end_time

    def get_total_residents(self, obj):
        return CustomUser.objects.filter(society=obj.society, role='resident', is_approved=True).count()

    def get_participation_percentage(self, obj):
        total_residents = self.get_total_residents(obj)
        if total_residents > 0:
            total_votes = self.get_total_votes(obj)
            return round((total_votes / total_residents) * 100, 2)
        return 0.0

    def get_voters(self, obj):
        request = self.context.get('request')
        if not request or not request.user.is_authenticated:
            return None

        # Mask voter identity if anonymous poll
        if obj.is_anonymous:
            return None

        # Return list of voters and their choice if not anonymous
        votes = obj.votes.select_related('user', 'option')
        return [
            {
                'id': vote.user.id,
                'full_name': vote.user.get_full_name(),
                'option_id': vote.option.id,
                'option_text': vote.option.text
            } for vote in votes
        ]


class PollCreateSerializer(serializers.ModelSerializer):
    options = serializers.ListField(
        child=serializers.CharField(max_length=255),
        write_only=True,
        min_length=2
    )

    class Meta:
        model = Poll
        fields = [
            'title', 'description', 'start_time', 'end_time',
            'allow_multiple', 'is_anonymous', 'show_results', 'options'
        ]

    def validate(self, attrs):
        if attrs['start_time'] >= attrs['end_time']:
            raise serializers.ValidationError("End time must be after start time.")
        return attrs

    def create(self, validated_data):
        options_data = validated_data.pop('options')
        request = self.context.get('request')
        
        validated_data['society'] = request.user.society
        validated_data['created_by'] = request.user
        
        poll = Poll.objects.create(**validated_data)
        for option_text in options_data:
            Option.objects.create(poll=poll, text=option_text)
            
        return poll


class PollUpdateSerializer(serializers.ModelSerializer):
    options = serializers.ListField(
        child=serializers.CharField(max_length=255),
        write_only=True,
        required=False
    )

    class Meta:
        model = Poll
        fields = [
            'title', 'description', 'start_time', 'end_time',
            'is_active', 'is_anonymous', 'show_results', 'options'
        ]

    def validate(self, attrs):
        # Prevent editing if already expired
        if timezone.now() > self.instance.end_time:
            raise serializers.ValidationError("Expired polls cannot be edited.")

        start_time = attrs.get('start_time', self.instance.start_time)
        end_time = attrs.get('end_time', self.instance.end_time)
        
        if start_time >= end_time:
            raise serializers.ValidationError("End time must be after start time.")
            
        # If options are updated, check if any votes have been cast
        if 'options' in attrs:
            if self.instance.votes.count() > 0:
                raise serializers.ValidationError("Cannot modify options because votes have already been cast.")
        
        return attrs

    def update(self, instance, validated_data):
        options_data = validated_data.pop('options', None)
        
        # Standard update fields
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()
        
        # If options were provided and votes are 0, recreate options
        if options_data is not None:
            # Delete old options
            instance.options.all().delete()
            # Create new options
            for option_text in options_data:
                Option.objects.create(poll=instance, text=option_text)
                
        return instance


class VoteSerializer(serializers.Serializer):
    option_id = serializers.IntegerField()

    def validate(self, attrs):
        option_id = attrs.get('option_id')
        request = self.context.get('request')
        poll_id = self.context.get('poll_id')
        
        # Check if poll exists
        try:
            poll = Poll.objects.get(id=poll_id, society=request.user.society)
        except Poll.DoesNotExist:
            raise serializers.ValidationError("Poll does not exist in your society.")
        
        # Check if poll is active
        if not poll.is_active:
            raise serializers.ValidationError("This poll is currently inactive.")
            
        # Check expiry
        now = timezone.now()
        if now < poll.start_time:
            raise serializers.ValidationError("This poll has not started yet.")
        if now > poll.end_time:
            raise serializers.ValidationError("This poll has expired.")
            
        # Check option is valid for this poll
        try:
            option = Option.objects.get(id=option_id, poll=poll)
        except Option.DoesNotExist:
            raise serializers.ValidationError("Invalid option selected for this poll.")
            
        # Prevent duplicate voting (unique_together rule)
        if Vote.objects.filter(user=request.user, poll=poll).exists():
            raise serializers.ValidationError("You have already voted on this poll.")
            
        attrs['poll'] = poll
        attrs['option'] = option
        return attrs

    def save(self, **kwargs):
        request = self.context.get('request')
        poll = self.validated_data['poll']
        option = self.validated_data['option']
        
        return Vote.objects.create(
            user=request.user,
            poll=poll,
            option=option
        )
