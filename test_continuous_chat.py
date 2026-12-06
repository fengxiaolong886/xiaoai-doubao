import unittest
from unittest.mock import AsyncMock
from continuous_chat import ContinuousChat, control_command


class Clock:
    def __init__(self): self.now = 0
    def __call__(self): return self.now
    async def sleep(self, seconds): self.now += seconds


class ContinuousTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.clock = Clock()
        self.miio = AsyncMock()
        self.miio.miot_action.return_value = 0
        self.chat = ContinuousChat(self.miio, 'test-did', clock=self.clock, sleep=self.clock.sleep)

    async def test_inactive_never_wakes(self):
        self.assertFalse(await self.chat.listen_next())
        self.miio.miot_action.assert_not_called()

    async def test_start_wakes_once_and_silence_exits_without_rewake(self):
        self.chat.start()
        self.assertTrue(await self.chat.listen_next())
        self.miio.miot_action.assert_awaited_once_with('test-did', (5, 3), [])
        self.clock.now += 21
        self.assertTrue(self.chat.expire())
        self.assertFalse(self.chat.active)
        self.assertFalse(await self.chat.listen_next())
        self.assertEqual(self.miio.miot_action.await_count, 1)

    async def test_processing_does_not_count_as_silence(self):
        self.chat.start()
        await self.chat.listen_next()
        self.chat.begin_turn()
        self.clock.now += 200
        self.assertFalse(self.chat.expire())
        self.assertTrue(self.chat.active)

    async def test_waits_for_playing_to_end_before_waking(self):
        self.chat.start()
        self.miio.miot_get_prop.side_effect = [1, 1, 0, 0]
        self.assertTrue(await self.chat.after_reply('测试答案', self.clock()))
        self.assertEqual(self.miio.miot_get_prop.await_count, 4)
        self.miio.miot_action.assert_awaited_once()

    async def test_status_without_playing_uses_estimate_instead_of_immediate_wake(self):
        self.chat.start()
        self.miio.miot_get_prop.return_value = 0
        self.assertTrue(await self.chat.after_reply('这是一段测试回答，需要等待它播完。', self.clock()))
        self.assertGreaterEqual(self.clock(), 5)

    async def test_playback_error_stops_without_waking(self):
        self.chat.start()
        self.miio.miot_get_prop.side_effect = RuntimeError('dummy failure')
        self.assertFalse(await self.chat.after_reply('测试', self.clock()))
        self.assertFalse(self.chat.active)
        self.miio.miot_action.assert_not_called()

    async def test_wakeup_rejected_disables_mode(self):
        self.chat.start()
        self.miio.miot_action.return_value = -1
        self.assertFalse(await self.chat.listen_next())
        self.assertFalse(self.chat.active)

    async def test_stop_never_rearms(self):
        self.chat.start()
        self.chat.stop()
        self.assertFalse(await self.chat.after_reply('测试', self.clock()))
        self.miio.miot_action.assert_not_called()


class ControlTests(unittest.TestCase):
    def test_commands_and_explanatory_questions(self):
        self.assertEqual(control_command('开始连续对话。'), 'start')
        self.assertEqual(control_command('开启连续对话'), 'start')
        self.assertEqual(control_command('结束对话'), 'stop')
        self.assertEqual(control_command('不聊了'), 'stop')
        self.assertIsNone(control_command('连续对话是什么意思'))


if __name__ == '__main__': unittest.main()
