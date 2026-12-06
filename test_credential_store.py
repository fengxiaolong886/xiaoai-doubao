import os
import asyncio
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, AsyncMock

from credential_store import CredentialStoreError, get_api_key, load_key, save_key


class CredentialStoreTests(unittest.TestCase):
    def test_windows_encryption_roundtrip_and_no_plaintext(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / 'key.dpapi'
            key = 'test-only-dummy-key-not-a-real-credential'
            save_key(key, target)
            self.assertEqual(load_key(target), key)
            self.assertNotIn(key.encode(), target.read_bytes())

    def test_replacing_saved_key_and_missing_file(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / 'key.dpapi'
            self.assertIsNone(load_key(target))
            save_key('test-dummy-first', target)
            save_key('test-dummy-second', target)
            self.assertEqual(load_key(target), 'test-dummy-second')

    def test_corrupt_file_has_safe_error(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / 'key.dpapi'
            target.write_bytes(b'invalid-dummy-data')
            with self.assertRaises(CredentialStoreError):
                load_key(target)

    def test_saved_key_never_prompts_again(self):
        with patch.dict(os.environ, {}, clear=True), patch('credential_store.load_key', return_value='test-dummy-saved'), \
             patch('credential_store.getpass.getpass') as prompt:
            self.assertEqual(get_api_key(), 'test-dummy-saved')
            prompt.assert_not_called()

    def test_first_entry_is_saved_once(self):
        with patch.dict(os.environ, {}, clear=True), patch('credential_store.load_key', return_value=None), \
             patch('credential_store.getpass.getpass', return_value='test-dummy-entered'), \
             patch('credential_store.save_key') as save:
            self.assertEqual(get_api_key(), 'test-dummy-entered')
            save.assert_called_once_with('test-dummy-entered')

    def test_reject_empty_key(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaises(CredentialStoreError):
                save_key('', Path(folder) / 'key.dpapi')

    def test_voice_start_uses_preset_model_without_input(self):
        import voice_chat
        with patch('voice_chat.get_api_key', return_value='test-dummy-key'), \
             patch('voice_chat.load_credentials', return_value=None), \
             patch.object(voice_chat.MiTokenStore, 'load_token', new_callable=AsyncMock, return_value=None), \
             patch('builtins.input') as prompt:
            asyncio.run(voice_chat.run())
            prompt.assert_not_called()


if __name__ == '__main__':
    unittest.main()
