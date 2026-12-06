"""Encrypted Xiaomi credentials and session renewal with the verified OTP flow."""
import getpass
import json
from pathlib import Path

from credential_store import CredentialStoreError, _crypt, default_key_path, write_encrypted
from diagnose_login import DiagnosticAccount

PURPOSE = b'XiaoAiDoubao.XIAOMI_CREDENTIALS.v1'
PASS_TOKEN_KEYS = ('deviceId', 'userId', 'passToken')


def default_credentials_path():
    return default_key_path().with_name('xiaomi-account.dpapi')


def save_credentials(username, password, path=None):
    username = username.strip()
    if not username or not password:
        raise CredentialStoreError('小米账号或密码为空，未保存。')
    payload = json.dumps({'username': username, 'password': password}, ensure_ascii=False).encode('utf-8')
    encrypted = _crypt(payload, purpose=PURPOSE)
    write_encrypted(Path(path) if path is not None else default_credentials_path(), encrypted)


def load_credentials(path=None):
    target = Path(path) if path is not None else default_credentials_path()
    if not target.is_file():
        return None
    try:
        result = json.loads(_crypt(target.read_bytes(), decrypt=True, purpose=PURPOSE).decode('utf-8'))
        if not isinstance(result, dict) or not all(isinstance(result.get(k), str) and result[k] for k in ('username', 'password')):
            raise ValueError('Invalid structure')
        return result['username'], result['password']
    except (ValueError, UnicodeError, OSError, CredentialStoreError):
        raise CredentialStoreError('已保存的小米账号配置无法读取，请双击“配置小米账号.cmd”重新设置。') from None


def configure_credentials():
    print('将小米账号和密码用 Windows 加密保存，不写入项目或归档。')
    username = input('输入绑定音箱的小米账号（手机号或小米 ID；回车取消）：').strip()
    if not username:
        print('已取消，保留原配置。')
        return None
    password = getpass.getpass('输入小米账号密码（输入不可见）：')
    if not password:
        print('密码为空，已取消，保留原配置。')
        return None
    save_credentials(username, password)
    print('小米账号和密码已加密保存，以后启动自动读取。')
    print('若换成了另一个小米账号，请先运行“重新登录小米账号.cmd”。')
    return username, password


class StoredXiaomiAccount(DiagnosticAccount):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._pass_token_backup = None

    def _remember_pass_token(self):
        if self.token and all(key in self.token for key in PASS_TOKEN_KEYS):
            self._pass_token_backup = {key: self.token[key] for key in PASS_TOKEN_KEYS}

    async def mi_request(self, sid, url, data, headers, relogin=True):
        if self.token is None and self.token_store is not None:
            self.token = await self.token_store.load_token()
        self._remember_pass_token()
        return await super().mi_request(sid, url, data, headers, relogin)

    async def login(self, sid):
        if not self.token and self._pass_token_backup:
            self.token = dict(self._pass_token_backup)
        self._confirm_followed = False
        result = await super().login(sid)
        if result:
            self._remember_pass_token()
        return result


if __name__ == '__main__':
    try:
        configure_credentials()
    except (KeyboardInterrupt, EOFError):
        print('\n已取消。')
    except CredentialStoreError as error:
        print(str(error))
