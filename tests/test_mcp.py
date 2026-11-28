import json
import unittest
from unittest.mock import patch
from memory import MemorySystem, call_tool, schema_url, tool_list

BASE = "http://world/mcp"
TOOLS = [{"name": "slack_send_message", "description": "Send.", "inputSchema": {"type": "object", "properties": {"to": {"type": "string"}}}}]


def rpc(url, data=None):
    method = data["method"]
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": 1, "result": {"tools": TOOLS, "apps": data["params"].get("apps")}}
    name = data["params"]["name"]
    if name == "boom":
        return {"jsonrpc": "2.0", "id": 1, "error": {"code": -32602, "message": "unknown tool"}}
    if name == "bad":
        return {"jsonrpc": "2.0", "id": 1, "result": {"content": [{"type": "text", "text": "Error: no such event"}], "isError": True}}
    return {"jsonrpc": "2.0", "id": 1, "result": {"content": [{"type": "text", "text": json.dumps({"sent": True})}], "isError": False}}


class McpTest(unittest.TestCase):
    def test_tools_and_results_take_the_http_shapes(self):
        with patch("memory.request_json", side_effect=rpc):
            url = schema_url("mcp:" + BASE, "message Nikhil and block my calendar")
            self.assertIn("#apps=slack,contacts,calendar", url)
            tools = tool_list(url)
            self.assertEqual(tools[0]["function"]["name"], "slack_send_message")
            self.assertIn("properties", tools[0]["function"]["parameters"])  # inputSchema became parameters
            self.assertEqual(call_tool("mcp:" + BASE + "/slack_send_message", {"to": "@x"}), {"result": {"sent": True}})
            self.assertEqual(call_tool("mcp:" + BASE + "/bad", {}), {"error": "Error: no such event"})
            self.assertIn("unknown tool", call_tool("mcp:" + BASE + "/boom", {})["error"])

    def test_a_job_with_only_an_mcp_address_runs_through_it(self):
        calls = []
        def request(url, data=None):
            calls.append(data and data["method"])
            return rpc(url, data)
        steps = [{"role": "assistant", "content": None, "tool_calls": [{"id": "a", "type": "function", "function": {"name": "slack_send_message", "arguments": json.dumps({"to": "@kavya"})}}]},
                 {"role": "assistant", "content": "done"}, {"role": "assistant", "content": "Sent."}]
        with patch("memory.request_json", side_effect=request), patch("memory.call_model", side_effect=steps), patch.object(MemorySystem, "_search_terms", return_value=[]):
            result = MemorySystem().act("Message Kavya", {"mcp_url": BASE, "tools_url": None})
        self.assertEqual(calls, ["tools/list", "tools/call"])
        self.assertTrue(result["trace"][0]["verified"])


if __name__ == "__main__":
    unittest.main()
