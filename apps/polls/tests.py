from django.urls import reverse
from django.utils import timezone
from datetime import timedelta
from rest_framework import status
from rest_framework.test import APITestCase

from apps.accounts.models import Society, CustomUser
from .models import Poll, Option, Vote


class PollsAPITests(APITestCase):

    def setUp(self):
        # Create Society
        self.society = Society.objects.create(
            name="Test Society",
            address="123 Street",
            city="Test City",
            state="Test State",
            total_flats=10
        )
        
        # Create Committee Member
        self.committee_user = CustomUser.objects.create_user(
            username="committee",
            email="committee@test.com",
            password="password123",
            role="committee",
            society=self.society,
            is_approved=True
        )
        
        # Create Resident Member
        self.resident_user = CustomUser.objects.create_user(
            username="resident",
            email="resident@test.com",
            password="password123",
            role="resident",
            society=self.society,
            is_approved=True
        )

        self.list_create_url = reverse('polls:poll-list-create')

    def test_list_polls_empty(self):
        self.client.force_authenticate(user=self.resident_user)
        response = self.client.get(self.list_create_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data.get('results', [])), 0)

    def test_committee_create_poll(self):
        self.client.force_authenticate(user=self.committee_user)
        data = {
            "title": "Paint Building?",
            "description": "Choose paint color style.",
            "start_time": timezone.now().isoformat(),
            "end_time": (timezone.now() + timedelta(days=1)).isoformat(),
            "allow_multiple": False,
            "is_anonymous": False,
            "show_results": True,
            "options": ["Blue Theme", "Green Theme", "Glassmorphism Look"]
        }
        response = self.client.post(self.list_create_url, data, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(response.data['success'])
        self.assertEqual(response.data['data']['title'], "Paint Building?")
        self.assertEqual(Option.objects.filter(poll_id=response.data['data']['id']).count(), 3)

    def test_resident_blocked_from_creating_poll(self):
        self.client.force_authenticate(user=self.resident_user)
        data = {
            "title": "Resident Title",
            "start_time": timezone.now().isoformat(),
            "end_time": (timezone.now() + timedelta(days=1)).isoformat(),
            "options": ["Opt1", "Opt2"]
        }
        response = self.client.post(self.list_create_url, data, format='json')
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_resident_voting_flow(self):
        # Create a poll
        poll = Poll.objects.create(
            society=self.society,
            title="Vote Test",
            created_by=self.committee_user,
            start_time=timezone.now() - timedelta(hours=1),
            end_time=timezone.now() + timedelta(days=1),
            is_active=True
        )
        opt1 = Option.objects.create(poll=poll, text="Option A")
        opt2 = Option.objects.create(poll=poll, text="Option B")

        # Authenticate resident
        self.client.force_authenticate(user=self.resident_user)
        vote_url = reverse('polls:poll-vote', kwargs={'pk': poll.id})
        
        # Vote on Option A
        response = self.client.post(vote_url, {"option_id": opt1.id}, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data['success'])
        self.assertEqual(Vote.objects.filter(poll=poll, user=self.resident_user).count(), 1)

    def test_duplicate_voting_prevention(self):
        poll = Poll.objects.create(
            society=self.society,
            title="Duplicate Test",
            created_by=self.committee_user,
            start_time=timezone.now() - timedelta(hours=1),
            end_time=timezone.now() + timedelta(days=1),
            is_active=True
        )
        opt1 = Option.objects.create(poll=poll, text="Option A")
        opt2 = Option.objects.create(poll=poll, text="Option B")

        self.client.force_authenticate(user=self.resident_user)
        vote_url = reverse('polls:poll-vote', kwargs={'pk': poll.id})
        
        # First vote
        response = self.client.post(vote_url, {"option_id": opt1.id}, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        # Second vote
        response2 = self.client.post(vote_url, {"option_id": opt2.id}, format='json')
        self.assertEqual(response2.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(response2.data['success'])
        self.assertIn("already voted", response2.data['message'])

    def test_voting_after_expiry(self):
        poll = Poll.objects.create(
            society=self.society,
            title="Expired Test",
            created_by=self.committee_user,
            start_time=timezone.now() - timedelta(hours=2),
            end_time=timezone.now() - timedelta(hours=1),
            is_active=True
        )
        opt1 = Option.objects.create(poll=poll, text="Option A")

        self.client.force_authenticate(user=self.resident_user)
        vote_url = reverse('polls:poll-vote', kwargs={'pk': poll.id})
        
        response = self.client.post(vote_url, {"option_id": opt1.id}, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(response.data['success'])
        self.assertIn("expired", response.data['message'])

    def test_anonymous_voting_privacy(self):
        poll = Poll.objects.create(
            society=self.society,
            title="Anonymous Test",
            created_by=self.committee_user,
            start_time=timezone.now() - timedelta(hours=1),
            end_time=timezone.now() + timedelta(days=1),
            is_active=True,
            is_anonymous=True
        )
        opt1 = Option.objects.create(poll=poll, text="Option A")

        self.client.force_authenticate(user=self.resident_user)
        vote_url = reverse('polls:poll-vote', kwargs={'pk': poll.id})
        
        # Vote on Option A
        self.client.post(vote_url, {"option_id": opt1.id}, format='json')

        # Retrieve poll details
        detail_url = reverse('polls:poll-detail-delete', kwargs={'pk': poll.id})
        response = self.client.get(detail_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        # Voters list should be masked (None or omitted)
        self.assertNilOrEmptyList(response.data.get('voters'))

    def test_committee_edit_poll_metadata(self):
        poll = Poll.objects.create(
            society=self.society,
            title="Old Title",
            description="Old Desc",
            created_by=self.committee_user,
            start_time=timezone.now(),
            end_time=timezone.now() + timedelta(days=1),
            is_active=True
        )
        Option.objects.create(poll=poll, text="Opt 1")
        Option.objects.create(poll=poll, text="Opt 2")

        self.client.force_authenticate(user=self.committee_user)
        detail_url = reverse('polls:poll-detail-delete', kwargs={'pk': poll.id})
        
        # Edit title and description
        data = {
            "title": "New Title",
            "description": "New Desc",
            "start_time": poll.start_time.isoformat(),
            "end_time": (poll.end_time + timedelta(days=1)).isoformat(),
            "is_active": True,
            "is_anonymous": False,
            "show_results": True
        }
        response = self.client.put(detail_url, data, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data['success'])
        
        # Verify db updated
        poll.refresh_from_db()
        self.assertEqual(poll.title, "New Title")
        self.assertEqual(poll.description, "New Desc")

    def test_committee_edit_poll_options_no_votes(self):
        poll = Poll.objects.create(
            society=self.society,
            title="Options Test",
            created_by=self.committee_user,
            start_time=timezone.now(),
            end_time=timezone.now() + timedelta(days=1),
            is_active=True
        )
        Option.objects.create(poll=poll, text="Old A")
        Option.objects.create(poll=poll, text="Old B")

        self.client.force_authenticate(user=self.committee_user)
        detail_url = reverse('polls:poll-detail-delete', kwargs={'pk': poll.id})
        
        # Edit options as well
        data = {
            "title": "Options Test",
            "start_time": poll.start_time.isoformat(),
            "end_time": poll.end_time.isoformat(),
            "is_active": True,
            "is_anonymous": False,
            "show_results": True,
            "options": ["New A", "New B", "New C"]
        }
        response = self.client.put(detail_url, data, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # Verify options in DB
        self.assertEqual(poll.options.count(), 3)
        self.assertEqual(list(poll.options.values_list('text', flat=True)), ["New A", "New B", "New C"])

    def test_committee_edit_poll_options_with_votes_blocked(self):
        poll = Poll.objects.create(
            society=self.society,
            title="Blocked Test",
            created_by=self.committee_user,
            start_time=timezone.now() - timedelta(hours=1),
            end_time=timezone.now() + timedelta(days=1),
            is_active=True
        )
        opt1 = Option.objects.create(poll=poll, text="Option A")
        opt2 = Option.objects.create(poll=poll, text="Option B")
        
        # Resident votes
        Vote.objects.create(user=self.resident_user, poll=poll, option=opt1)

        self.client.force_authenticate(user=self.committee_user)
        detail_url = reverse('polls:poll-detail-delete', kwargs={'pk': poll.id})
        
        # Attempt to change options
        data = {
            "title": "Blocked Test",
            "start_time": poll.start_time.isoformat(),
            "end_time": poll.end_time.isoformat(),
            "is_active": True,
            "is_anonymous": False,
            "show_results": True,
            "options": ["Mutated A", "Mutated B"]
        }
        response = self.client.put(detail_url, data, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_committee_edit_poll_expired_blocked(self):
        poll = Poll.objects.create(
            society=self.society,
            title="Expired Edit Test",
            created_by=self.committee_user,
            start_time=timezone.now() - timedelta(days=2),
            end_time=timezone.now() - timedelta(days=1),
            is_active=True
        )
        Option.objects.create(poll=poll, text="Opt A")
        Option.objects.create(poll=poll, text="Opt B")

        self.client.force_authenticate(user=self.committee_user)
        detail_url = reverse('polls:poll-detail-delete', kwargs={'pk': poll.id})
        
        # Attempt to edit expired poll
        data = {
            "title": "Mutated Title",
            "start_time": poll.start_time.isoformat(),
            "end_time": poll.end_time.isoformat(),
            "is_active": True,
            "is_anonymous": False,
            "show_results": True
        }
        response = self.client.put(detail_url, data, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def assertNilOrEmptyList(self, val):
        self.assertTrue(val is None or val == [])
