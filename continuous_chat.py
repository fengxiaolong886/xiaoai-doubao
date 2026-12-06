"""Opt-in automatic re-wake for LX05; does not provide full-duplex audio."""
import asyncio
import re
import time


def control_command(text):
    command = re.sub(r'[\s，,。.!！?？]', '', text)
    if command in ('开始连续对话', '开启连续对话', '开始持续对话', '连续对话模式'):
        return 'start'
    if command in ('结束对话', '结束连续对话', '退出连续对话', '停止连续对话', '结束持续对话', '不聊了'):
        return 'stop'
    return None


class ContinuousChat:
    def __init__(self, miio, did, *, clock=time.monotonic, sleep=asyncio.sleep):
        self.miio = miio
        self.did = str(did or '')
        self.clock = clock
        self.sleep = sleep
        self.active = False
        self.waiting_until = None

    def start(self):
        self.active = True
        self.waiting_until = None

    def stop(self):
        self.active = False
        self.waiting_until = None

    def begin_turn(self):
        self.waiting_until = None

    def expire(self):
        if self.active and self.waiting_until is not None and self.clock() >= self.waiting_until:
            self.stop()
            return True
        return False

    async def listen_next(self):
        if not self.active:
            return False
        try:
            if not self.did:
                raise RuntimeError('Device identifier missing')
            # LX05 MIoT spec: service 5, action 3, no input arguments.
            result = await self.miio.miot_action(self.did, (5, 3), [])
            if result != 0:
                raise RuntimeError('Wake-up rejected')
        except Exception:
            self.stop()
            print('自动续听未成功，已恢复普通模式；请先喊“小爱同学”再提问。', flush=True)
            return False
        self.waiting_until = self.clock() + 20
        print('自动唤醒请求已接受，请听提示音、看灯亮后直接接着说；20秒未收到新问题会退出连续模式。', flush=True)
        return True

    async def after_reply(self, text, speech_started):
        if not self.active:
            return False
        self.begin_turn()
        # If TTS never appears in the playing-state interface, use a conservative
        # duration estimate. This is an explicitly experimental fallback.
        estimate = max(5.0, min(100.0, len(text) / 3.5 + 3.0))
        saw_playing = False
        idle_samples = 0
        await self.sleep(1)
        while self.clock() - speech_started < 120:
            try:
                state = await self.miio.miot_get_prop(self.did, (3, 1))
            except Exception:
                self.stop()
                print('无法确认播报状态，已退出连续模式；下一问请先唤醒小爱。', flush=True)
                return False
            if state == 1:
                saw_playing = True
                idle_samples = 0
            elif state == 0:
                idle_samples += 1
                if saw_playing and idle_samples >= 2:
                    return await self.listen_next()
                if not saw_playing and self.clock() - speech_started >= estimate:
                    print('播报状态未显示播放过程，本轮按估计时长尝试续听。', flush=True)
                    return await self.listen_next()
            else:
                self.stop()
                print('播放状态不受支持，已退出连续模式。', flush=True)
                return False
            await self.sleep(1)
        self.stop()
        print('等待播报结束超时，已退出连续模式。', flush=True)
        return False
