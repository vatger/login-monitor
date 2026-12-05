import unittest
from unittest.mock import patch

from monitor.monitor_login import check_connection


class FamiliarisationTests(unittest.TestCase):
    @patch('monitor.monitor_login.required_courses', return_value=[])
    def test_familiarisation_requirements(self, _):
        connection = {'cid': 123, 'callsign': 'EDGG_CTR', 'rating': 5, 'frequency': 'website'}
        stations = [{'logon': 'EDGG_CTR', 'required_familiarisations': ['A+B', 'C']}]
        cases = [({}, False), ({123: []}, False), ({123: ['A']}, False),
                 ({123: ['A', 'B']}, False), ({123: ['C']}, False),
                 ({123: ['A', 'B', 'C']}, True), ({123: ['a', 'b', 'c']}, True)]
        for fams, expected in cases:
            with self.subTest(fams=fams):
                result = check_connection(connection, stations, [], [], [], [123], [], fams)
                self.assertEqual(result['may_control'], expected)
                if not expected:
                    self.assertIn('familiarisations', result['website_msg'])
                    self.assertIn('A AND B AND C', result['website_msg'])

    @patch('monitor.monitor_login.required_courses', return_value=[])
    def test_eduu_amm_requires_both_familiarisations(self, _):
        connection = {'cid': 123, 'callsign': 'EDUU_AMM_CTR', 'rating': 5, 'frequency': 'website'}
        stations = [{'logon': 'EDUU_AMM_CTR', 'required_familiarisations': ['STA', 'WLD']}]
        for held, expected in [(['STA'], False), (['WLD'], False), (['STA', 'WLD'], True)]:
            with self.subTest(held=held):
                result = check_connection(connection, stations, [], [], [], [123], [], {123: held})
                self.assertEqual(result['may_control'], expected)

    @patch('monitor.monitor_login.required_courses', return_value=[])
    def test_station_without_requirements_does_not_need_familiarisations(self, _):
        connection = {'cid': 123, 'callsign': 'EDGG_CTR', 'rating': 5, 'frequency': 'website'}
        result = check_connection(connection, [{'logon': 'EDGG_CTR'}], [], [], [], [123], [], {})
        self.assertTrue(result['may_control'])


if __name__ == '__main__':
    unittest.main()
