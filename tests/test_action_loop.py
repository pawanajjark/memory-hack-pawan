import io
import json
import unittest
import urllib.error
from unittest.mock import patch
from memory import MemorySystem, estimate

TOOLS = {"tools": [{"type": "function", "function": {"name": n, "description": "x" * 200}} for n in ("email_list", "slack_send_message")]}


def tool(name, arguments, call_id):
    return {"role": "assistant", "content": None, "tool_calls": [{"id": call_id, "type": "function", "function": {"name": name, "arguments": arguments if isinstance(arguments, str) else json.dumps(arguments)}}]}


class ActionLoopTest(unittest.TestCase):
    def setUp(self):
        patcher = patch.object(MemorySystem, "_search_terms", return_value=[])  # scripted model calls: no extra search call
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_large_tool_results_are_clipped_to_fit_the_call_cap(self):
        sizes = []
        responses = [tool("email_list", {}, "a"), tool("email_list", {}, "b"), tool("email_list", {}, "c"), {"role": "assistant", "content": "done"}, {"role": "assistant", "content": "Checked email."}]
        def model(messages, schemas=None, **kwargs):
            sizes.append(estimate({"messages": messages, "tools": schemas}))
            return responses.pop(0)
        request = lambda url, data=None: TOOLS if data is None else {"result": [{"body": "word " * 4000}]}
        with patch("memory.request_json", side_effect=request), patch("memory.call_model", side_effect=model):
            result = MemorySystem().act("Summarise my email", {"tools_url": "http://world/tools"})
        self.assertLess(max(sizes[:-1]), 7600)  # planning calls
        self.assertLess(sizes[-1], 4000)  # the final report call keeps its own 4,000 limit
        self.assertEqual(len(result["trace"]), 3)  # the trace keeps the full results
        self.assertNotIn("execution stopped", result["reply"])

    def test_tool_http_error_and_bad_arguments_go_back_to_the_model(self):
        seen = []
        def request(url, data=None):
            if data is None:
                return TOOLS
            raise urllib.error.HTTPError(url, 400, "bad", {}, io.BytesIO(b'{"error":"missing field to"}'))
        responses = [tool("slack_send_message", "{not json", "a"), tool("slack_send_message", {"text": "hi"}, "b"), {"role": "assistant", "content": "I could not send it."}]
        def model(messages, schemas=None, **kwargs):
            seen.append(json.dumps(messages))
            return responses.pop(0)
        with patch("memory.request_json", side_effect=request), patch("memory.call_model", side_effect=model):
            result = MemorySystem().act("Say hi to Rohan", {"tools_url": "http://world/tools"})
        self.assertIn("missing field to", seen[-1])
        self.assertIn("Expecting property name", seen[1])
        self.assertNotIn("execution stopped", result["reply"])


if __name__ == "__main__":
    unittest.main()
