"""Interactive credential entry for the existing, confirmed Xiaomi login flow."""
import asyncio
import logging
from pathlib import Path
import aiohttp
from miservice import MiNAService
from xiaomi_credentials import load_credentials, configure_credentials, StoredXiaomiAccount
from credential_store import CredentialStoreError


async def run():
    print('仅在小米登录失效或更换账号时使用；请先关闭语音助手窗口。')
    credentials = load_credentials() or configure_credentials()
    if not credentials:
        return
    logging.getLogger('miservice').disabled = True
    async with aiohttp.ClientSession() as session:
        account = StoredXiaomiAccount(session, *credentials, str(Path.home() / '.mi.token'))
        # This explicit repair entry starts with the configured account/password.
        if not await account.login('micoapi'):
            print('LOGIN_FAILED：小米登录未完成；如遇短信限制，请停止连续重试。')
            return
        devices = await MiNAService(account).device_list()
        print('LOGIN_OK')
        for device in devices or []:
            print('设备：' + str(device.get('name', '')) + '，型号：' + str(device.get('hardware', '')))


if __name__ == '__main__':
    try:
        asyncio.run(run())
    except (KeyboardInterrupt, EOFError):
        print('\n已取消。')
    except CredentialStoreError as error:
        print(str(error))
    except Exception as error:
        print('重新登录未完成，错误类型：' + type(error).__name__)
