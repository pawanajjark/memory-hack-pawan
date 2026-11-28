import json
import unittest
from unittest.mock import patch
from memory import MemorySystem, schema_url

URL = "http://world/tools"
ALL = ["slack_send_message", "calendar_list_events", "calendar_find_free_slots", "calendar_create_event", "reminders_list",
       "reminders_create", "tasks_search", "tasks_update", "email_send", "contacts_lookup"]
SCHEMAS = {n: {"type": "function", "function": {"name": n}} for n in ALL}
SUBSET = ["slack_send_message", "contacts_lookup", "calendar_list_events", "calendar_create_event"]


def call(name, arguments=None, call_id="a"):
    return {"role": "assistant", "content": None, "tool_calls": [{"id": call_id, "type": "function", "function": {"name": name, "arguments": json.dumps(arguments or {})}}]}


def run(request, responses, subset=SUBSET):
    fetched, posts, seen = [], [], []
    def request_json(url, data=None):
        if data is None:
            fetched.append(url)
            names = subset if "?apps=" in url else ALL
            return {"tools": [SCHEMAS[n] for n in names]}
        posts.append(url.rsplit("/", 1)[1])
        return {"result": {"id": "e1", "status": "confirmed"}}
    def model(messages, *args, **kwargs):
        seen.append(json.dumps(messages))
        return responses.pop(0)
    with patch("memory.request_json", side_effect=request_json), patch("memory.call_model", side_effect=model), patch.object(MemorySystem, "_search_terms", return_value=[]):
        result = MemorySystem().act(request, {"tools_url": URL})
    return result, fetched, posts, seen


class SchemaSubsetTest(unittest.TestCase):
    def test_apps_come_from_the_request_and_fall_back_to_all(self):
        self.assertEqual(schema_url(URL, "Move my 3pm meeting to Friday"), URL + "?apps=slack,contacts,calendar")
        self.assertEqual(schema_url(URL, "Email Priya the doc and remind me"), URL + "?apps=slack,contacts,email,docs,reminders")
        self.assertEqual(schema_url(URL, "Tell Rohan hi"), URL)

    def test_job_fetches_only_its_subset(self):
        _, fetched, _, _ = run("Reschedule my meeting", [{"role": "assistant", "content": "done"}, {"role": "assistant", "content": "ok"}])
        self.assertEqual(fetched, [URL + "?apps=slack,contacts,calendar"])

    def test_tool_outside_the_subset_fetches_the_full_list_once(self):
        responses = [call("email_send", {"to": "x"}, "a"), call("email_send", {"to": "x"}, "b"), {"role": "assistant", "content": "done"}, {"role": "assistant", "content": "ok"}]
        result, fetched, posts, _ = run("Reschedule my meeting", responses)
        self.assertEqual(fetched, [URL + "?apps=slack,contacts,calendar", URL])
        self.assertEqual(posts, ["email_send", "email_send"])

    def test_unknown_tool_is_still_a_tool_error(self):
        responses = [call("nope"), {"role": "assistant", "content": "done"}, {"role": "assistant", "content": "ok"}]
        _, fetched, posts, seen = run("Reschedule my meeting", responses)
        self.assertEqual(posts, [])
        self.assertIn("unknown tool nope", seen[1])
        self.assertEqual(len(fetched), 2)


class SearchBeforeCreateTest(unittest.TestCase):
    def test_first_create_is_refused_then_runs_after_a_read(self):
        responses = [call("calendar_create_event", {"title": "Gym"}, "a"), call("calendar_list_events", {}, "b"),
                     call("calendar_create_event", {"title": "Gym"}, "c"), {"role": "assistant", "content": "done"}, {"role": "assistant", "content": "Booked."}]
        result, _, posts, seen = run("Block gym on the calendar", responses)
        self.assertEqual(posts, ["calendar_list_events", "calendar_create_event"])
        self.assertIn("check for an existing one first", seen[1])
        self.assertEqual([t["tool"] for t in result["trace"]], ["calendar_list_events", "calendar_create_event"])
        self.assertFalse(any(t.get("blocked") for t in result["trace"]))

    def test_refusal_is_not_a_forget_block_and_lets_through_after_two(self):
        responses = [call("calendar_create_event", {"title": "Gym"}, i) for i in "abc"] + [{"role": "assistant", "content": "done"}, {"role": "assistant", "content": "ok"}]
        result, _, posts, _ = run("Block gym on the calendar", responses)
        self.assertEqual(posts, ["calendar_create_event"])  # the third attempt went through
        self.assertEqual(len(result["trace"]), 1)
        self.assertTrue(result["trace"][0]["write"])

    def test_free_slot_search_counts_as_a_read_and_other_tools_are_unguarded(self):
        responses = [call("calendar_find_free_slots", {}, "a"), call("calendar_create_event", {"title": "Gym"}, "b"), call("slack_send_message", {"to": "@a", "text": "hi"}, "c"),
                     {"role": "assistant", "content": "done"}, {"role": "assistant", "content": "ok"}]
        _, _, posts, _ = run("Block gym on the calendar", responses)
        self.assertEqual(posts, ["calendar_find_free_slots", "calendar_create_event", "slack_send_message"])

    def test_reminder_needs_its_own_read_and_task_updates_are_not_guarded(self):
        responses = [call("reminders_create", {"text": "x"}, "a"), call("tasks_update", {"key": "T-1"}, "b"), call("reminders_list", {}, "c"),
                     call("reminders_create", {"text": "x"}, "d"), {"role": "assistant", "content": "done"}, {"role": "assistant", "content": "ok"}]
        _, _, posts, _ = run("Remind me about the ticket", responses, subset=ALL)
        self.assertEqual(posts, ["tasks_update", "reminders_list", "reminders_create"])


if __name__ == "__main__":
    unittest.main()
