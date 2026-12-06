import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

from credential_store import CredentialStoreError
from xiaomi_credentials import load_credentials, save_credentials, StoredXiaomiAccount
from diagnose_login import DiagnosticAccount


class XiaomiCredentialsTests(unittest.TestCase):
    def test_roundtrip_no_plaintext_and_missing_file(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / 'xiaomi.dpapi'
            self.assertIsNone(load_credentials(target))
            save_credentials('test-only-user', 'dummy-password-with-spaces ', target)
            self.assertEqual(load_credentials(target), ('test-only-user', 'dummy-password-with-spaces '))
            self.assertNotIn(b'test-only-user', target.read_bytes())
            self.assertNotIn(b'dummy-password', target.read_bytes())

    def test_empty_password_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaises(CredentialStoreError):
                save_credentials('test-user', '', Path(folder) / 'xiaomi.dpapi')

    def test_corrupted_storage_safe_error(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / 'xiaomi.dpapi'
            target.write_bytes(b'dummy-corruption')
            with self.assertRaises(CredentialStoreError):
                load_credentials(target)


class XiaomiSessionTests(unittest.IsolatedAsyncioTestCase):
    async def test_remembers_pass_token_before_library_discards_session(self):
        account = StoredXiaomiAccount(object(), 'dummy-user', 'dummy-password', None)
        account.token = {'deviceId': 'test-device', 'userId': 'test-user', 'passToken': 'dummy-token',
                         'micoapi': ('dummy-secret', 'dummy-service')}
        with patch.object(DiagnosticAccount, 'mi_request', new_callable=AsyncMock, return_value={'code': 0}):
            await account.mi_request('micoapi', 'https://example.invalid', None, {})
        account.token = None
        async def login(sid):
            self.assertEqual(account.token['passToken'], 'dummy-token')
            return True
        with patch.object(DiagnosticAccount, 'login', side_effect=login):
            self.assertTrue(await account.login('micoapi'))


if __name__ == '__main__':
    unittest.main()
