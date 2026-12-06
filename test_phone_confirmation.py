import unittest
from contextlib import asynccontextmanager
from types import SimpleNamespace
from unittest.mock import patch
from diagnose_login import DiagnosticAccount

class ConfirmationTests(unittest.IsolatedAsyncioTestCase):
    async def test_yes_continues(self):
        account = DiagnosticAccount(object(), 'test', 'test', None)
        calls = []
        @asynccontextmanager
        async def request(url, **kwargs):
            calls.append(url)
            async def read():
                return b''
            yield SimpleNamespace(read=read)
        account.request = request
        response = SimpleNamespace(url='https://account.xiaomi.com/fe/service/verifyPhone?confirmUrl=%2Fpass%2FserviceLoginAuth2%2Fend')
        with patch('builtins.input', return_value='yes'):
            await account._confirm_phone(response, {})
        self.assertEqual(calls, ['https://account.xiaomi.com/pass/serviceLoginAuth2/end'])

    async def test_no_stops(self):
        account = DiagnosticAccount(object(), 'test', 'test', None)
        response = SimpleNamespace(url='https://account.xiaomi.com/fe/service/verifyPhone?confirmUrl=%2Fpass%2FserviceLoginAuth2%2Fend')
        with patch('builtins.input', return_value='n'):
            with self.assertRaises(RuntimeError):
                await account._confirm_phone(response, {})

    async def test_external_url_rejected(self):
        account = DiagnosticAccount(object(), 'test', 'test', None)
        response = SimpleNamespace(url='https://account.xiaomi.com/fe/service/verifyPhone?confirmUrl=https%3A%2F%2Fexample.com%2F')
        with self.assertRaises(RuntimeError):
            await account._confirm_phone(response, {})

if __name__ == '__main__':
    unittest.main()
