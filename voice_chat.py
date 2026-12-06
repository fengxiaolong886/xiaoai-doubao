"""Interactive voice relay spike: Xiaomi cloud transcript -> Ark -> LX05 TTS."""
import asyncio
import json
import logging
import os
import re
import time
from pathlib import Path

import aiohttp
from miservice import MiNAService, MiIOService
from miservice.miaccount import MiTokenStore
from test_doubao import BASE_URL, DEFAULT_MODEL, SavedSessionAccount, extract_text
from query_routing import route_query
from ark_search import build_request, search_details, spoken_text
from credential_store import get_api_key, CredentialStoreError
from xiaomi_credentials import load_credentials, StoredXiaomiAccount
from continuous_chat import ContinuousChat, control_command

# Hardware verification: this LX05 acknowledges both known wake requests but
# does not reopen microphone capture. Keep the experimental path disabled.
CONTINUOUS_ENABLED = False

SYSTEM = '''你是陪伴11岁孩子探索世界的中文语音助手。用准确、亲切、平等的语言解释，先给核心答案，再给一个具体例子，通常控制在150字以内；不要使用Markdown、表格或长链接。保留孩子的好奇心，可以在适合时给一个简短追问，但不要每次都追问。不知道就明确说不知道，不要编造。涉及危险实验、用药或其他需要成人帮助的操作时，不提供危险操作细节，建议与家长一起探索。'''


def parse_records(payload):
    body = payload.get('data')
    if isinstance(body, str):
        body = json.loads(body)
    return body.get('records', []) if isinstance(body, dict) else []


def record_key(record):
    return str(record.get('requestId') or (str(record.get('time')) + ':' + record.get('query', '')))


async def read_records(session, cookies):
    async with session.get(
        'https://userprofile.mina.mi.com/device_profile/v2/conversation',
        params={'source': 'dialogu', 'hardware': 'LX05', 'timestamp': str(int(time.time()*1000)), 'limit': 2},
        cookies=cookies, timeout=aiohttp.ClientTimeout(total=15),
    ) as response:
        if response.status != 200:
            raise RuntimeError('XIAOMI_HTTP_' + str(response.status))
        payload = await response.json(content_type=None)
        if payload.get('code') != 0:
            raise RuntimeError('XIAOMI_SESSION_REJECTED')
        return parse_records(payload)


async def ask_doubao(session, key, model, history, question):
    body = build_request(model, history, question, SYSTEM)
    async with session.post(BASE_URL + '/responses', json=body,
                            headers={'Authorization': 'Bearer ' + key},
                            timeout=aiohttp.ClientTimeout(total=90)) as response:
        result = await response.json(content_type=None)
        if response.status != 200:
            error = result.get('error', {}) if isinstance(result, dict) else {}
            code = error.get('code', '') if isinstance(error, dict) else ''
            safe_code = code if isinstance(code, str) and re.fullmatch(r'[A-Za-z0-9._-]{1,100}', code) else ''
            hint = '；请检查联网内容插件是否开通及 API Key 的权限' if response.status in (400, 403) else ''
            raise RuntimeError(f'DOUBAO_HTTP_{response.status} {safe_code}{hint}')
        if result.get('status') == 'failed' or result.get('error'):
            raise RuntimeError('豆包返回处理失败；本轮没有取得答案')
        answer = extract_text(result)
        if not answer:
            raise RuntimeError('DOUBAO_EMPTY_ANSWER')
        calls, sources = search_details(result)
        print(f'本轮搜索调用：{calls}；引用来源：{len(sources)}', flush=True)
        for index, (title, url) in enumerate(sources, 1):
            print(f'来源 {index}：{title}\n{url}', flush=True)
        return spoken_text(answer)


async def run():
    print('小爱 + 豆包语音助手。API Key 可由 Windows 加密保存，对话只留在本次运行内存中。')
    key = get_api_key()
    if not key:
        print('未输入 Key，已停止。'); return
    model = os.environ.get('ARK_MODEL', '').strip() or DEFAULT_MODEL
    print('使用模型：' + model, flush=True)
    token = await MiTokenStore(str(Path.home() / '.mi.token')).load_token()
    credentials = load_credentials()
    if (not token or 'micoapi' not in token) and not credentials:
        print('请先双击“配置小米账号.cmd”预设账号密码，或完成小米登录。'); return
    logging.getLogger('miservice').disabled = True
    async with aiohttp.ClientSession() as mi_session, aiohttp.ClientSession(trust_env=True) as ark_session, \
            aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=15)) as wake_session:
        if credentials:
            account = StoredXiaomiAccount(mi_session, *credentials, str(Path.home() / '.mi.token'))
            print('已读取加密的小米账号配置；平时复用会话，重登时可能要求短信验证码。')
        else:
            account = SavedSessionAccount(mi_session, '', '', None)
        account.token = token
        speaker = MiNAService(account)
        devices = await speaker.device_list()
        targets = [d for d in devices or [] if d.get('hardware') == 'LX05']
        if len(targets) != 1:
            print('没有找到唯一一台 LX05，请先确认设备。'); return
        device_id = targets[0]['deviceID']
        current_token = account.token
        cookies = {'deviceId': device_id, 'serviceToken': current_token['micoapi'][1], 'userId': current_token['userId']}
        # Separate in-memory auth session: failure to negotiate xiaomiio must not
        # erase the working micoapi token file used for ordinary voice chat.
        wake_account = StoredXiaomiAccount(wake_session, *(credentials or ('', '')), None)
        wake_account.token = dict(current_token)
        continuous = ContinuousChat(MiIOService(wake_account), targets[0].get('miotDID'))
        baseline = await read_records(mi_session, cookies)
        seen = {record_key(record) for record in baseline}
        started_ms = int(time.time() * 1000)
        history = []
        last_turn = time.monotonic()
        errors = 0
        print('\n已开始监听。请说：小爱同学，为什么天空是蓝色的？', flush=True)
        if CONTINUOUS_ENABLED:
            print('实验续听模式开启：说“小爱同学，开始连续对话”后等待提示音和灯亮。')
        else:
            print('普通模式：每次提问先喊“小爱同学”。当前 LX05 的已测接口未能打开收音，已停用实验续听。')
        print('时间、天气、闹钟、音乐、音量和常见家居指令交给小爱，不打断、不调用豆包。')
        print('提问记录检查间隔已缩短为1秒；云端接力仍可能让小爱先说出几个字。')
        print('说“清空对话”可清除上下文；Ctrl+C 或“停止豆包”结束测试。')
        print('已接入联网搜索工具；账号须先开通“联网内容插件”。')
        print('普通问题按需搜索；说“联网查一下……”可要求搜索，来源显示在本窗口。')
        print('退出后不保存对话；下次启动自动读取本机加密配置。\n', flush=True)
        while True:
            if continuous.expire():
                print('未收到后续问题，已退出连续模式；下次请先唤醒小爱。', flush=True)
            try:
                records = await read_records(mi_session, cookies)
                errors = 0
            except (aiohttp.ClientError, asyncio.TimeoutError, RuntimeError, ValueError):
                errors += 1
                if errors == 1: print('读取提问暂时失败，稍后自动重试。', flush=True)
                if errors >= 3:
                    print('连续三次读取失败，已停止。请把这条提示告诉我。'); return
                await asyncio.sleep(5)
                continue
            for record in sorted(records, key=lambda item: item.get('time', 0)):
                identity = record_key(record)
                if identity in seen:
                    continue
                seen.add(identity)
                if len(seen) > 200:
                    seen = {record_key(item) for item in records}
                if int(record.get('time', 0)) < started_ms:
                    continue
                question = record.get('query', '').strip()
                for prefix in ('小爱同学，', '小爱同学,', '小爱同学'):
                    if question.startswith(prefix):
                        question = question[len(prefix):].strip(); break
                command = question.rstrip('。！？!?，, ')
                mode_command = control_command(question)
                if mode_command == 'stop':
                    continuous.stop()
                    print('已退出连续模式，普通问答仍可使用。', flush=True)
                    try:
                        await asyncio.wait_for(speaker.player_pause(device_id), timeout=2)
                    except Exception:
                        pass
                    continue
                if mode_command == 'start':
                    if not CONTINUOUS_ENABLED:
                        print('这台 LX05 的两条唤醒路径实测都未打开收音，自动续听已停用；请用普通模式提问。', flush=True)
                        continue
                    continuous.start()
                    print('正在启用连续模式……', flush=True)
                    try:
                        await asyncio.wait_for(speaker.player_pause(device_id), timeout=2)
                    except Exception:
                        pass
                    await continuous.listen_next()
                    continue
                if command in ('停止豆包', '退出豆包'):
                    print('已停止豆包对话。'); return
                if command in ('清空对话', '重新开始对话'):
                    history.clear(); print('对话上下文已清空。', flush=True)
                    if continuous.active:
                        await continuous.listen_next()
                    continue
                if not question or command in ('停止', '暂停', '别说了', '闭嘴', '取消'):
                    if question:
                        continuous.stop()
                    continue
                if route_query(question) == 'xiaoai':
                    if continuous.active:
                        continuous.stop()
                        print('已退出连续模式，由小爱执行日常指令。', flush=True)
                    print('交给小爱：' + question, flush=True)
                    continue
                continuous.begin_turn()
                if time.monotonic() - last_turn > 600:
                    history.clear()
                print('你问：' + question, flush=True)
                # Best effort only; a cloud-polling relay cannot guarantee muting XiaoAi.
                try:
                    await asyncio.wait_for(speaker.player_pause(device_id), timeout=2)
                except Exception:
                    pass
                try:
                    answer = await ask_doubao(ark_session, key, model, history, question)
                except RuntimeError as error:
                    print(str(error) + '；已停止，避免重复调用。'); return
                except (aiohttp.ClientError, asyncio.TimeoutError, ValueError):
                    continuous.stop()
                    print('豆包请求失败；已退出连续模式，本轮不自动重试，请重新唤醒提问。', flush=True); continue
                print('豆包：' + answer, flush=True)
                history.extend([{'role': 'user', 'content': question}, {'role': 'assistant', 'content': answer}])
                history[:] = history[-12:]
                last_turn = time.monotonic()
                speech_started = time.monotonic()
                try:
                    await asyncio.wait_for(speaker.text_to_speech(device_id, answer), timeout=8)
                except Exception:
                    print('播报接口未确认成功，请以实际是否听到为准。', flush=True)
                if continuous.active:
                    await continuous.after_reply(answer, speech_started)
            await asyncio.sleep(1)


if __name__ == '__main__':
    try:
        asyncio.run(run())
    except (KeyboardInterrupt, EOFError):
        print('\n语音测试已停止。')
    except CredentialStoreError as error:
        print(str(error))
    except Exception as error:
        print('启动失败，错误类型：' + type(error).__name__)
