"""One short Doubao response, then playback on the single LX05 speaker."""
import asyncio
import getpass
import logging
import os
from pathlib import Path

import aiohttp
from miservice import MiAccount, MiNAService
from miservice.miaccount import MiTokenStore

BASE_URL = 'https://ark.cn-beijing.volces.com/api/v3'
DEFAULT_MODEL = 'doubao-seed-2-1-pro-260915'


class SavedSessionAccount(MiAccount):
    async def login(self, sid):
        raise RuntimeError('Saved Xiaomi session needs login.')


def extract_text(response):
    return '\n'.join(
        part['text']
        for item in response.get('output', [])
        if item.get('type') == 'message'
        for part in item.get('content', [])
        if part.get('type') == 'output_text' and isinstance(part.get('text'), str)
    ).strip()


async def run():
    print('测试：向豆包提问一次，然后让家里的 LX05 播报答案。')
    print('API Key 只在本次运行中使用，不显示、不保存。')
    key = os.environ.get('ARK_API_KEY', '').strip()
    if not key:
        key = getpass.getpass('粘贴火山方舟 API Key 后按回车（输入不可见）：').strip()
    if not key:
        print('没有输入 API Key，已停止。')
        return
    model = input(f'模型 ID：直接回车使用 {DEFAULT_MODEL}；或粘贴控制台的模型 ID：').strip() or DEFAULT_MODEL
    body = {
        'model': model,
        'input': '请向11岁的孩子解释：为什么月亮有时白天也能看见？用两三句自然的中文回答，总共不超过100字，不要使用Markdown。',
        'thinking': {'type': 'disabled'},
        'max_output_tokens': 600,
        'store': False,
    }
    print('正在请求豆包……', flush=True)
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=60), trust_env=True) as session:
        async with session.post(BASE_URL + '/responses', json=body,
                                headers={'Authorization': 'Bearer ' + key}) as response:
            try:
                result = await response.json(content_type=None)
            except (ValueError, UnicodeError):
                print(f'接口没有返回有效 JSON，HTTP 状态：{response.status}。')
                return
            if response.status != 200:
                error = result.get('error', {}) if isinstance(result, dict) else {}
                code = error.get('code', '') if isinstance(error, dict) else ''
                # Do not print server error messages, which can reflect supplied credentials.
                print(f'豆包调用失败，HTTP 状态：{response.status}。')
                if isinstance(code, str) and len(code) < 100 and all(c.isalnum() or c in '._-' for c in code):
                    print('错误代码：' + code)
                if response.status == 401:
                    print('请确认使用的是火山方舟 API Key。')
                elif response.status in (403, 404):
                    print('请核对模型是否已开通、API Key 权限和模型 ID。')
                elif response.status == 429:
                    print('请查看方舟控制台的额度、余额或调用限制。')
                return
            answer = extract_text(result)
            if not answer:
                print('接口已响应，但未取得可播报的答案。')
                return
            print('\nDOUBAO_OK\n豆包回答：' + answer)

    token = await MiTokenStore(str(Path.home() / '.mi.token')).load_token()
    if not token or 'micoapi' not in token:
        print('没有找到有效的小米登录凭证；豆包测试成功，音箱播报未执行。')
        return
    logging.getLogger('miservice').disabled = True
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=25)) as session:
        account = SavedSessionAccount(session, '', '', token_store=None)
        account.token = token
        service = MiNAService(account)
        try:
            devices = await service.device_list()
            targets = [device for device in devices or [] if device.get('hardware') == 'LX05']
            if len(targets) != 1:
                print('未找到唯一的一台 LX05，已停止播报，请确认设备。')
                return
            print('\n正在让 LX05 播报，请听一下音箱……', flush=True)
            accepted = await service.text_to_speech(targets[0]['deviceID'], answer)
            print('播报请求已接受，请确认是否听到。' if accepted else '播报请求未被接受。')
        except Exception:
            print('播报接口未确认成功；此前曾出现接口超时但实际已发声，请以是否听到为准。')


if __name__ == '__main__':
    try:
        asyncio.run(run())
    except (KeyboardInterrupt, EOFError):
        print('\n已取消。')
    except (aiohttp.ClientError, asyncio.TimeoutError):
        print('网络连接失败或超时，请检查网络后再试。')
    except Exception as error:
        print('测试停止，错误类型：' + type(error).__name__)
