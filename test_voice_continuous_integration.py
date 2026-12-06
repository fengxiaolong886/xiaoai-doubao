import time
import unittest
from contextlib import ExitStack
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import voice_chat
from continuous_chat import ContinuousChat


class VoiceIntegrationTest(unittest.IsolatedAsyncioTestCase):
    async def test_enter_answer_rewake_exit_and_shutdown(self):
        clock = [0.0]
        def now(): return clock[0]
        async def sleep(seconds): clock[0] += seconds
        session = AsyncMock()
        session.__aenter__.return_value = session
        speaker = SimpleNamespace(
            device_list=AsyncMock(return_value=[{'hardware': 'LX05', 'deviceID': 'dummy-device', 'miotDID': 'dummy-did'}]),
            player_pause=AsyncMock(return_value=True), text_to_speech=AsyncMock(return_value=True))
        miio = SimpleNamespace(miot_action=AsyncMock(return_value=0),
                               miot_get_prop=AsyncMock(side_effect=[1, 0, 0]))
        token = {'deviceId': 'dummy-device', 'userId': 'dummy-user', 'passToken': 'dummy-pass',
                 'micoapi': ('dummy-secret', 'dummy-service')}
        stamp = int(time.time() * 1000) + 1000
        def record(query, offset):
            return [{'query': query, 'time': stamp + offset, 'requestId': str(offset)}]
        records = [[], record('开始连续对话', 1), record('为什么天空是蓝色的', 2),
                   record('结束对话', 3), record('停止豆包', 4)]
        def controller(service, did):
            return ContinuousChat(service, did, clock=now, sleep=sleep)
        with ExitStack() as stack:
            # Exercise the preserved experimental state machine explicitly;
            # real hardware could not enter capture, so production defaults off.
            stack.enter_context(patch('voice_chat.CONTINUOUS_ENABLED', True))
            stack.enter_context(patch('voice_chat.get_api_key', return_value='dummy-key'))
            stack.enter_context(patch('voice_chat.load_credentials', return_value=None))
            stack.enter_context(patch.object(voice_chat.MiTokenStore, 'load_token', new_callable=AsyncMock, return_value=token))
            stack.enter_context(patch('voice_chat.aiohttp.ClientSession', return_value=session))
            stack.enter_context(patch('voice_chat.MiNAService', return_value=speaker))
            stack.enter_context(patch('voice_chat.MiIOService', return_value=miio))
            stack.enter_context(patch('voice_chat.ContinuousChat', side_effect=controller))
            stack.enter_context(patch('voice_chat.read_records', new_callable=AsyncMock, side_effect=records))
            ask = stack.enter_context(patch('voice_chat.ask_doubao', new_callable=AsyncMock, return_value='因为空气散射阳光。'))
            stack.enter_context(patch('voice_chat.time.monotonic', side_effect=now))
            stack.enter_context(patch('voice_chat.asyncio.sleep', side_effect=sleep))
            await voice_chat.run()
        self.assertEqual(miio.miot_action.await_count, 2)
        self.assertEqual(ask.await_count, 1)
        self.assertEqual(speaker.text_to_speech.await_count, 1)

    async def test_disabled_mode_does_not_pause_speak_or_wake(self):
        session = AsyncMock()
        session.__aenter__.return_value = session
        speaker = SimpleNamespace(
            device_list=AsyncMock(return_value=[{'hardware': 'LX05', 'deviceID': 'dummy-device', 'miotDID': 'dummy-did'}]),
            player_pause=AsyncMock(), text_to_speech=AsyncMock())
        miio = AsyncMock()
        stamp = int(time.time() * 1000) + 1000
        records = [[], [{'query': '开始连续对话', 'time': stamp, 'requestId': '1'}],
                   [{'query': '停止豆包', 'time': stamp + 1, 'requestId': '2'}]]
        with ExitStack() as stack:
            stack.enter_context(patch('voice_chat.CONTINUOUS_ENABLED', False))
            stack.enter_context(patch('voice_chat.get_api_key', return_value='dummy-key'))
            stack.enter_context(patch('voice_chat.load_credentials', return_value=None))
            stack.enter_context(patch.object(voice_chat.MiTokenStore, 'load_token', new_callable=AsyncMock,
                                           return_value={'micoapi': ('dummy', 'dummy'), 'userId': 'dummy'}))
            stack.enter_context(patch('voice_chat.aiohttp.ClientSession', return_value=session))
            stack.enter_context(patch('voice_chat.MiNAService', return_value=speaker))
            stack.enter_context(patch('voice_chat.MiIOService', return_value=miio))
            stack.enter_context(patch('voice_chat.read_records', new_callable=AsyncMock, side_effect=records))
            ask = stack.enter_context(patch('voice_chat.ask_doubao', new_callable=AsyncMock))
            stack.enter_context(patch('voice_chat.asyncio.sleep', new_callable=AsyncMock))
            await voice_chat.run()
        speaker.player_pause.assert_not_awaited()
        speaker.text_to_speech.assert_not_awaited()
        miio.miot_action.assert_not_awaited()
        ask.assert_not_awaited()


if __name__ == '__main__': unittest.main()
