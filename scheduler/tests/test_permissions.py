from django.test import TestCase
from rest_framework.test import APIClient


class PermissionTests(TestCase):
    def test_unauthenticated_users_cannot_access_scheduler_resources(self):
        response = APIClient().get("/api/scheduler/faculties/")
        self.assertEqual(response.status_code, 401)
