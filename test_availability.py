import os
import unittest
from unittest.mock import patch

import requests

os.environ.setdefault('FLASK_SECRET_KEY', 'test-secret')
os.environ.setdefault('OAUTH_CLIENT_ID', 'test-client')
os.environ.setdefault('OAUTH_CLIENT_SECRET', 'test-secret')

import monitor


class AvailabilityTests(unittest.TestCase):
    def setUp(self):
        self.app = monitor.create_app()
        self.app.testing = True
        self.client = self.app.test_client()
        with self.client.session_transaction() as session:
            session.update(user_id=123, user_name='Test', rating=3)

    @patch('monitor.get_theory_roster', side_effect=requests.Timeout())
    def test_form_loads_without_upstream_and_check_reports_outage(self, _):
        self.assertEqual(self.client.get('/').status_code, 200)
        response = self.client.post('/', data={'station': 'EDDF_TWR'})
        self.assertEqual(response.status_code, 503)
        self.assertIn(b'temporarily unavailable', response.data)
        self.assertIn(b'<form', response.data)

    @patch('monitor.get_theory_roster', side_effect=requests.ConnectionError())
    def test_api_reports_unavailable_without_eligibility_result(self, _):
        with patch.object(monitor, 'api_token', 'secret'):
            response = self.client.get('/api/check?token=secret&user_id=123&rating=3&station_name=EDDF_TWR')
        self.assertEqual(response.status_code, 503)
        self.assertNotIn('may_control', response.json)

    @patch('monitor.requests.request', side_effect=requests.Timeout())
    def test_sign_in_failure_is_readable(self, _):
        response = self.client.get('/callback?code=abc')
        self.assertEqual(response.status_code, 503)
        self.assertIn(b'temporarily unavailable', response.data)


if __name__ == '__main__':
    unittest.main()
