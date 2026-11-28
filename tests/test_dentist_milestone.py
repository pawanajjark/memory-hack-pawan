import json
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch
from urllib.request import Request, urlopen

import memory
import server
from world import server as world_server


def post(url, body):
    with urlopen(Request(url, json.dumps(body).encode(), {"Content-Type": "application/json"}), timeout=5) as response:
        return json.load(response)


def completion(value):
    return {"role": "assistant", "content": json.dumps(value)}


def tool(name, arguments, call_id):
    return {"role": "assistant", "content": None, "tool_calls": [{"id": call_id, "type": "function", "function": {"name": name, "arguments": json.dumps(arguments)}}]}


class DentistMilestone(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.world = world_server.get_world("milestone_test")
        cls.world.load(Path(__file__).resolve().parents[1] / "data/dev/persona_a", "2026-11-03")
        cls.world_http = ThreadingHTTPServer(("127.0.0.1", 0), world_server.Handler)
        cls.system_http = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        for http in (cls.world_http, cls.system_http):
            threading.Thread(target=http.serve_forever, daemon=True).start()
        cls.world_url = f"http://127.0.0.1:{cls.world_http.server_port}/t/milestone_test"
        cls.system_url = f"http://127.0.0.1:{cls.system_http.server_port}"

    @classmethod
    def tearDownClass(cls):
        for http in (cls.world_http, cls.system_http):
            http.shutdown()
            http.server_close()

    def test_current_original_and_existing_event_update(self):
        server.SYSTEM = memory.MemorySystem()
        first = "My dentist appointment is Thursday November 5 at 5 PM."
        second = "The dentist moved that appointment to Friday November 6 at 6 PM."
        responses = [
            completion({"claims": [{"subject": "dentist appointment", "relation": "slot", "value": "Thursday November 5 at 5 PM", "passage": first, "status": "confirmed"}]}),
            completion({"claims": [{"subject": "dentist appointment", "relation": "slot", "value": "Friday November 6 at 6 PM", "passage": second, "status": "confirmed", "revised_id": 1}]}),
            completion({"search_terms": ["dentist appointment current slot"]}),
            completion({"answer": "Friday November 6 at 6 PM", "source_ids": ["m2"]}),
            completion({"search_terms": ["original dentist appointment"]}),
            completion({"answer": "Thursday November 5 at 5 PM", "source_ids": ["m1"]}),
            tool("calendar_get_event", {"event_id": "evt_dentist"}, "read"),
            tool("calendar_update_event", {"event_id": "evt_dentist", "start": "2026-11-09T18:00:00+05:30", "end": "2026-11-09T18:45:00+05:30"}, "update"),
            {"role": "assistant", "content": "Moved the existing appointment to Monday at 6 PM."},
            {"role": "assistant", "content": "The existing appointment is now Monday at 6 PM."},
        ]
        before = len(self.world.state["events"])
        with patch("memory.call_model", side_effect=responses):
            post(self.system_url + "/reset", {})
            for mid, ts, text in (("m1", "2026-11-01T09:00:00+05:30", first), ("m2", "2026-11-03T18:20:00+05:30", second)):
                self.assertTrue(post(self.system_url + "/message", {"message": {"id": mid, "ts": ts, "type": "chat", "turns": [{"role": "user", "content": text}]}})["ok"])
            current = post(self.system_url + "/answer", {"question": "When is my dentist appointment?"})
            original = post(self.system_url + "/answer", {"question": "What was its original slot?"})
            self.assertIn("Friday", current["answer"])
            self.assertEqual(current["evidence"], [{"message_id": "m2", "text": second}])
            self.assertIn("Thursday", original["answer"])
            self.assertEqual(original["evidence"], [{"message_id": "m1", "text": first}])
            result = post(self.system_url + "/act", {"request": "Move my dentist appointment to Monday the 9th, same time.", "tools_url": self.world_url + "/tools"})
        self.assertIn("Monday", result["reply"])
        self.assertEqual([item["tool"] for item in result["trace"]], ["calendar_get_event", "calendar_update_event", "calendar_get_event"])
        event = self.world.t_calendar_get_event("evt_dentist")
        self.assertEqual(event["start"], "2026-11-09T18:00:00+05:30")
        self.assertEqual(len(self.world.state["events"]), before)

    def test_calendar_update_without_inspection_is_blocked(self):
        server.SYSTEM = memory.MemorySystem()
        attempted = tool("calendar_update_event", {"event_id": "evt_dentist", "start": "2026-11-10T18:00:00+05:30"}, "update")
        with patch("memory.call_model", return_value=attempted):
            result = post(self.system_url + "/act", {"request": "Move my appointment", "tools_url": self.world_url + "/tools"})
        self.assertIn("no verified active calendar event", result["reply"])
        self.assertFalse(result["trace"])


if __name__ == "__main__":
    unittest.main()
