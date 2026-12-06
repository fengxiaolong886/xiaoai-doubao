import unittest
from query_routing import route_query


class RoutingTests(unittest.TestCase):
    def assert_native(self, questions):
        for question in questions:
            with self.subTest(question=question):
                self.assertEqual(route_query(question), 'xiaoai')

    def test_date_paraphrases(self):
        self.assert_native([
            '今天多少号', '今天是几号啊', '今天是几月几日', '今天几月多少号',
            '现在是几月几号了', '今天的日期是多少', '今天日期是啥', '报一下今天的日期',
            '你能告诉我今天多少号吗', '请问一下今天是星期几呀',
            '今天周几来着', '明天礼拜几', '昨天是几号', '后天是多少号',
            '今天农历几号', '今天阴历多少号', '农历今天是多少号',
            '现在是哪一年', '今年是几几年', '今天是几月份', '现在是哪个月',
        ])

    def test_clock_paraphrases(self):
        self.assert_native([
            '现在多少点', '现在几点钟了啊', '现在的时间是多少', '现在时间是啥',
            '报个时', '报一下时间', '报时', '你知道现在几点了吗',
            '麻烦告诉我一下现在几点', '能不能告诉我现在几点了', '现在是上午还是下午',
        ])

    def test_weather_paraphrases(self):
        self.assert_native([
            '今天天气咋样', '北京明天的天气如何', '帮我查查上海今天天气',
            '今天多少度', '明天北京最高温度是多少', '今天冷不冷', '外面热吗',
            '明天会不会下雨', '今天有雨吗', '今天出门需要带伞吗',
            '现在空气质量怎么样', '今天紫外线强不强',
        ])

    def test_alarm_and_playback_paraphrases(self):
        self.assert_native([
            '明早七点叫我起床', '明天早上八点叫醒我', '给我定个七点的闹钟',
            '我有哪些闹钟', '取消所有闹钟', '计时三分钟', '倒计时十分钟',
            '五分钟后提醒我喝水', '我想听音乐', '来首歌', '给我放首歌',
            '换一首', '这是什么歌', '正在播放什么歌', '现在音量是多少',
            '调大一点', '小声一点', '音量大一些', '音量百分之五十',
            '把空调调到26度', '客厅的灯打开一下',
        ])

    def test_native_utilities(self):
        questions = [
            '现在几点了', '几点了？', '告诉我现在几点', '现在是什么时间',
            '北京时间是多少', '今天几月几号', '今天星期几', '明天周几',
            '今天天气怎么样', '北京明天天气怎么样', '今天会下雨吗',
            '帮我设置明天早上七点的闹钟', '十分钟倒计时', '提醒我下午三点喝水',
            '播放音乐', '放一首周杰伦的歌', '下一首', '把音量调到30',
            '声音大一点', '打开客厅的灯', '把客厅灯关掉', '开灯', '暂停',
        ]
        for question in questions:
            with self.subTest(question=question):
                self.assertEqual(route_query(question), 'xiaoai')

    def test_exploration_stays_with_doubao(self):
        questions = [
            '时间是什么', '为什么一天有24小时', '为什么一年有365天',
            '为什么天空是蓝色的', '那夕阳为什么是红色的', '天气预报是怎么做出来的',
            '为什么会下雨', '闹钟是怎么工作的', '声音为什么能传播',
            '灯为什么会发光', '音乐为什么能让人开心', '北京是哪个朝代建都的',
            '日期变更线是什么', '农历和公历有什么区别', '现在是什么朝代',
            '这个月为什么有31天', '一年有多少天', '一个月有多少天',
            '温度是什么', '多少度的水会结冰', '天空多少度会变红',
            '怎么设置一个闹钟', '怎么查今天的日期', '播放音乐的原理是什么',
            '我想知道时间是什么', '告诉我天气预报的原理',
        ]
        for question in questions:
            with self.subTest(question=question):
                self.assertEqual(route_query(question), 'doubao')


if __name__ == '__main__':
    unittest.main()
