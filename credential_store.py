"""Current-user Windows DPAPI storage; never put the key in project files."""
import ctypes
import getpass
import os
import tempfile
from pathlib import Path
from ctypes import wintypes


class CredentialStoreError(RuntimeError):
    pass


class DataBlob(ctypes.Structure):
    _fields_ = [('cbData', wintypes.DWORD), ('pbData', ctypes.POINTER(ctypes.c_ubyte))]


def default_key_path():
    base = os.environ.get('LOCALAPPDATA')
    return (Path(base) if base else Path.home() / 'AppData' / 'Local') / 'XiaoAiDoubao' / 'ark-api-key.dpapi'


def _blob(data):
    buffer = ctypes.create_string_buffer(data)
    blob = DataBlob(len(data), ctypes.cast(buffer, ctypes.POINTER(ctypes.c_ubyte)))
    return blob, buffer


def _crypt(data, decrypt=False, purpose=b'XiaoAiDoubao.ARK_API_KEY.v1'):
    if os.name != 'nt':
        raise CredentialStoreError('此加密配置入口仅适用于 Windows。')
    crypt32 = ctypes.WinDLL('crypt32', use_last_error=True)
    kernel32 = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel32.LocalFree.argtypes = [ctypes.c_void_p]
    kernel32.LocalFree.restype = ctypes.c_void_p
    source, source_buffer = _blob(data)
    entropy, entropy_buffer = _blob(purpose)
    output = DataBlob()
    if decrypt:
        function = crypt32.CryptUnprotectData
        function.argtypes = [ctypes.POINTER(DataBlob), ctypes.POINTER(wintypes.LPWSTR),
                            ctypes.POINTER(DataBlob), ctypes.c_void_p, ctypes.c_void_p,
                            wintypes.DWORD, ctypes.POINTER(DataBlob)]
        description = None
    else:
        function = crypt32.CryptProtectData
        function.argtypes = [ctypes.POINTER(DataBlob), wintypes.LPCWSTR,
                            ctypes.POINTER(DataBlob), ctypes.c_void_p, ctypes.c_void_p,
                            wintypes.DWORD, ctypes.POINTER(DataBlob)]
        description = 'XiaoAi Doubao local credentials'
    function.restype = wintypes.BOOL
    # UI_FORBIDDEN; default DPAPI scope is the current Windows user (not machine scope).
    if not function(ctypes.byref(source), description, ctypes.byref(entropy), None,
                    None, 1, ctypes.byref(output)):
        raise CredentialStoreError('Windows 无法处理已保存的密钥，请在当前 Windows 账号下重新配置。')
    try:
        return ctypes.string_at(output.pbData, output.cbData)
    finally:
        kernel32.LocalFree(ctypes.cast(output.pbData, ctypes.c_void_p))


def save_key(key, path=None):
    key = key.strip()
    if not key or any(ord(character) < 32 for character in key):
        raise CredentialStoreError('密钥为空或包含换行，请重新复制完整 API Key。')
    ciphertext = _crypt(key.encode('utf-8'))
    target = Path(path) if path is not None else default_key_path()
    write_encrypted(target, ciphertext)


def write_encrypted(target, ciphertext):
    target = Path(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=target.parent, suffix='.tmp', delete=False) as handle:
            temporary = Path(handle.name)
            handle.write(ciphertext)
        os.replace(temporary, target)
    except OSError:
        raise CredentialStoreError('无法保存加密配置，请检查本机用户目录是否可写。') from None
    finally:
        if temporary is not None and temporary.exists():
            temporary.unlink()


def load_key(path=None):
    target = Path(path) if path is not None else default_key_path()
    if not target.is_file():
        return None
    try:
        return _crypt(target.read_bytes(), decrypt=True).decode('utf-8')
    except (OSError, UnicodeError):
        raise CredentialStoreError('已保存的密钥无法读取，请重新配置。') from None


def get_api_key():
    key = os.environ.get('ARK_API_KEY', '').strip()
    if key:
        return key
    try:
        key = load_key()
    except CredentialStoreError as error:
        print(str(error))
        key = None
    if key:
        print('已读取本机加密保存的 API Key。')
        return key
    print('首次使用请输入一次 Key，随后会用 Windows 加密保存，以后无需重复输入。')
    key = getpass.getpass('粘贴火山方舟 API Key 后回车（输入不可见）：').strip()
    if key:
        save_key(key)
        print('API Key 已加密保存。')
    return key


def configure_key():
    print('设置或更换本机的火山方舟 API Key。输入不可见，不写入代码或归档。')
    key = getpass.getpass('粘贴 API Key，回车保存（直接回车取消）：').strip()
    if not key:
        print('已取消，原有配置保持不变。')
        return
    save_key(key)
    print('已加密保存。现在可以关闭此窗口，双击“启动语音助手.cmd”。')


if __name__ == '__main__':
    try:
        configure_key()
    except (KeyboardInterrupt, EOFError):
        print('\n已取消。')
    except CredentialStoreError as error:
        print(str(error))
