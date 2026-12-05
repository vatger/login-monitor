import os
import unittest
from unittest.mock import patch

import requests

os.environ.setdefault('FLASK_SECRET_KEY', 'test-secret')
os.environ.setdefault('OAUTH_CLIENT_ID', 'test-client')
os.environ.setdefault('OAUTH_CLIENT_SECRET', 'test-secret')

import monitor
from monitor import core_requests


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
            response = self.client.get('/api/check/123?token=secret&station_name=EDDF_TWR')
        self.assertEqual(response.status_code, 503)
        self.assertNotIn('may_control', response.json)

    @patch('monitor.get_rating', return_value=5)
    @patch('monitor.get_theory_roster', return_value=[])
    @patch('monitor.get_endorsements', return_value=[])
    @patch('monitor.get_roster', return_value=[123])
    @patch('monitor.get_station_data', return_value=[{'logon': 'EDDF_TWR'}])
    @patch('monitor.get_fams', return_value={})
    @patch('monitor.monitor_login.required_courses', return_value=[])
    def test_api_looks_up_rating_from_cid(self, _, __, ___, ____, _____, ______, get_rating):
        with patch.object(monitor, 'api_token', 'secret'):
            response = self.client.get('/api/check/123?token=secret&station_name=EDDF_TWR')
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json['may_control'])
        get_rating.assert_called_once_with(123)

    @patch('monitor.core_requests.get_json', return_value={'isoverallcomplete': True})
    def test_moodle_completion_uses_proxy_and_token(self, get_json):
        core_requests.get_quiz_completion.cache_clear()
        with patch.object(core_requests, 'vatger_api_base', 'http://vatsim-germany.org/api'), \
             patch.object(core_requests, 'vatger_api_token', 'test-token'):
            self.assertTrue(core_requests.check_quiz_completion({'link': 'https://moodle.example/mod/quiz/view.php?id=42'}, 123))
        get_json.assert_called_once_with(
            'http://vatsim-germany.org/api/moodle/activity/42/user/123/completion',
            headers={'Authorization': 'Token test-token'},
        )

    @patch('monitor.get_fams', return_value={123: ['EDGG', 'EDMM'], 456: ['EDWW']})
    def test_familiarisations_endpoint_returns_records(self, _):
        with patch.object(monitor, 'api_token', 'secret'):
            response = self.client.get('/api/familiarisations/123?token=secret')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json['data'], [
            {'user_id': 123, 'sector': 'EDGG'}, {'user_id': 123, 'sector': 'EDMM'},
        ])

    @patch('monitor.get_fams')
    def test_familiarisations_endpoint_requires_token(self, get_fams):
        with patch.object(monitor, 'api_token', 'secret'):
            self.assertEqual(self.client.get('/api/familiarisations/123?token=wrong').status_code, 401)
        get_fams.assert_not_called()

    @patch('monitor.get_fams', side_effect=requests.Timeout())
    def test_familiarisations_endpoint_reports_outage(self, _):
        with patch.object(monitor, 'api_token', 'secret'):
            response = self.client.get('/api/familiarisations/123?token=secret')
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json, {'error': 'Familiarisations service temporarily unavailable'})

    @patch('monitor.get_theory_roster', return_value=[123])
    @patch('monitor.get_roster', return_value=[123, 456])
    def test_roster_memberships(self, _, __):
        with patch.object(monitor, 'api_token', 'secret'):
            response = self.client.get('/api/rosters/123?token=secret')
            other = self.client.get('/api/rosters/456?token=secret')
        self.assertEqual(response.json, {'user_id': 123, 'on_roster': True, 'on_s1_theory_roster': True})
        self.assertEqual(other.json, {'user_id': 456, 'on_roster': True, 'on_s1_theory_roster': False})

    @patch('monitor.get_roster', side_effect=requests.Timeout())
    def test_roster_outage_is_not_absent_membership(self, _):
        with patch.object(monitor, 'api_token', 'secret'):
            response = self.client.get('/api/rosters/123?token=secret')
        self.assertEqual(response.status_code, 503)
        self.assertNotIn('on_roster', response.json)

    @patch('monitor.check_quiz_completion', side_effect=lambda course, cid: course['name'] == 'Passed')
    @patch('monitor.get_course_requirements', return_value=[
        {'station': 'EDLW_TWR', 'courses': [{'name': 'Passed', 'link': 'x?id=1'}]},
        {'station': 'EDDG_TWR', 'courses': [{'name': 'Missing', 'link': 'x?id=2'}]},
    ])
    def test_course_status_reports_complete_and_incomplete(self, _, __):
        with patch.object(monitor, 'api_token', 'secret'):
            response = self.client.get('/api/course-status/123?token=secret')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json['stations'], [
            {'station': 'EDLW_TWR', 'course_requirements_met': True},
            {'station': 'EDDG_TWR', 'course_requirements_met': False},
        ])

    @patch('monitor.check_quiz_completion', side_effect=requests.Timeout())
    @patch('monitor.get_course_requirements', return_value=[{'station': 'EDLW_TWR', 'courses': [{'name': 'Test'}]}])
    def test_course_outage_returns_no_partial_results(self, _, __):
        with patch.object(monitor, 'api_token', 'secret'):
            response = self.client.get('/api/course-status/123?token=secret')
        self.assertEqual(response.status_code, 503)
        self.assertNotIn('stations', response.json)

    def test_new_endpoints_require_token(self):
        with patch.object(monitor, 'api_token', 'secret'):
            for path in ['/api/rosters/123', '/api/course-status/123']:
                self.assertEqual(self.client.get(path).status_code, 401)

    @patch('monitor.requests.request', side_effect=requests.Timeout())
    def test_sign_in_failure_is_readable(self, _):
        response = self.client.get('/callback?code=abc')
        self.assertEqual(response.status_code, 503)
        self.assertIn(b'temporarily unavailable', response.data)


if __name__ == '__main__':
    unittest.main()
