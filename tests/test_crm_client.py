import unittest
from unittest.mock import Mock, patch

import requests

from crm_client import sync


class CRMTests(unittest.TestCase):
    @patch('crm_client.requests.post')
    def test_create_normalized(self, post):
        post.side_effect = [Mock(json=lambda: {'result': []}), Mock(json=lambda: {'result': 7})]
        self.assertEqual(sync('local', '  орлова-КИМ   анна  игоревна ', '8 (000) 123-45-67'),
                         ('Создан контакт', 7))
        row = post.call_args.kwargs['json']['fields']
        self.assertEqual((row['LAST_NAME'], row['NAME'], row['SECOND_NAME']),
                         ('Орлова-Ким', 'Анна', 'Игоревна'))
        self.assertEqual(row['PHONE'][0]['VALUE'], '+70001234567')

    @patch('crm_client.requests.post')
    def test_existing(self, post):
        post.return_value.json.return_value = {'result': {'CONTACT': [3]}}
        self.assertEqual(sync('local', 'Орлова Анна', '+70001234567')[1], 3)
        self.assertEqual(post.call_count, 1)

    @patch('crm_client.requests.post')
    def test_bad_input(self, post):
        for name, phone in [('Орлова Анна', '123'), ('А1 И', '+70001234567')]:
            with self.subTest(name=name), self.assertRaises(ValueError):
                sync('local', name, phone)
        post.assert_not_called()

    @patch('crm_client.requests.post', side_effect=requests.Timeout)
    def test_timeout(self, post):
        with self.assertRaises(RuntimeError):
            sync('local', 'Орлова Анна', '+70001234567')
        self.assertEqual(post.call_count, 1)

    @patch('crm_client.requests.post')
    def test_api_error(self, post):
        post.return_value.json.return_value = {'error': 'ACCESS_DENIED'}
        with self.assertRaises(RuntimeError):
            sync('local', 'Орлова Анна', '+70001234567')
        self.assertEqual(post.call_count, 1)
