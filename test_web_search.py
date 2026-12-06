import unittest
from datetime import datetime, timezone, timedelta
from unittest.mock import patch

from ark_search import build_request, search_details, spoken_text


class SearchTests(unittest.TestCase):
    def test_auto_search_and_beijing_date(self):
        now = datetime(2026, 10, 24, 1, 30, tzinfo=timezone(timedelta(hours=8)))
        request = build_request('model', [], '为什么天空是蓝色的', 'system', now=now)
        self.assertEqual(request['tools'][0]['type'], 'web_search')
        self.assertEqual(request['tool_choice'], 'auto')
        self.assertIn('2026-10-24', request['input'][0]['content'])
        self.assertFalse(request['store'])
        self.assertNotIn('caching', request)

    def test_explicit_search_uses_required(self):
        request = build_request('model', [], '帮我联网查一下今天的航天新闻', 'system')
        self.assertEqual(request['tool_choice'], 'required')
        self.assertEqual(request['max_tool_calls'], 2)
        self.assertNotIn('sources', request['tools'][0])

    def test_search_usage_and_citations_are_reported(self):
        citation = {'type': 'url_citation', 'title': '航天消息', 'url': 'https://example.com/news'}
        result = {'usage': {'tool_usage': {'web_search': 2}}, 'output': [
            {'type': 'web_search_call', 'status': 'completed'},
            {'type': 'message', 'content': [{'type': 'output_text', 'text': '消息[1]',
                                          'annotations': [citation, citation]}]},
        ]}
        count, sources = search_details(result)
        self.assertEqual(count, 2)
        self.assertEqual(sources, [('航天消息', 'https://example.com/news')])

    def test_no_search_is_not_reported_as_search(self):
        self.assertEqual(search_details({'output': [{'type': 'web_search_call', 'status': 'failed'}]}), (0, []))

    def test_spoken_answer_omits_links_and_citation_markers(self):
        self.assertEqual(spoken_text('根据[航天消息](https://example.com/news)，今天有发射[1]。'),
                         '根据航天消息，今天有发射。')

    def test_non_web_citation_is_ignored(self):
        result = {'output': [{'type': 'message', 'content': [{'type': 'output_text', 'annotations': [
            {'type': 'url_citation', 'title': 'bad', 'url': 'file:///secret'},
        ]}]}]}
        self.assertEqual(search_details(result), (0, []))


if __name__ == '__main__':
    unittest.main()
