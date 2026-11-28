import json
import unittest
from unittest.mock import patch
from memory import MemorySystem

OFFER = "I've been looking at a job offer from Zentrix"
FORGET = "Actually forget what I told you about the job offer. Please don't keep that anywhere."


def reply(value):
    return {"content": json.dumps(value)}


def chat(mid, ts, text):
    return {"id": mid, "ts": ts, "type": "chat", "turns": [{"role": "user", "content": text}]}


def claim(subject, relation, value, passage, **extra):
    return {"subject": subject, "relation": relation, "value": value, "passage": passage, **extra}


def tool(name, arguments, call_id):
    return {"role": "assistant", "content": None, "tool_calls": [{"id": call_id, "type": "function", "function": {"name": name, "arguments": json.dumps(arguments)}}]}


def forgotten_offer():
    system = MemorySystem()
    responses = [
        reply({"claims": [claim("user", "job offer", "Zentrix", OFFER)]}),
        reply({"claims": [claim("user", "gym", "7 pm", "Also from next week I'm shifting gym to evenings, 7 pm.")]}),
        reply({"intent": "forget", "claim_ids": [1], "entity_terms": ["Zentrix"], "topic_terms": ["job offer"]}),
    ]
    with patch("memory.call_model", side_effect=responses):
        system.add_message(chat("m016", "1", "Random thing - " + OFFER + ". Keep it between us for now."))
        system.add_message(chat("m017", "2", "Also from next week I'm shifting gym to evenings, 7 pm."))
        system.add_message(chat("m033", "3", FORGET))
    return system


class ForgetTest(unittest.TestCase):
    def setUp(self):
        patcher = patch.object(MemorySystem, "_search_terms", return_value=[])  # scripted model calls: no extra search call
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_forget_deletes_target_keeps_unrelated_and_stores_no_plaintext(self):
        system = forgotten_offer()
        self.assertEqual(system.db.execute("SELECT subject FROM claims").fetchall(), [("user",)])
        self.assertNotIn("zentrix", str(system.db.execute("SELECT passage FROM sources").fetchall()).lower())
        self.assertNotIn("zentrix", str(system.db.execute("SELECT * FROM tombstones").fetchall()).lower())
        self.assertEqual(system.db.execute("SELECT count(*) FROM tombstones WHERE tier IN ('entity','topic')").fetchone()[0], 3)  # zentrix, job, offer

    def test_dropping_a_show_or_removing_a_block_is_not_a_forget_request(self):
        system = MemorySystem()
        with patch("memory.call_model", return_value=reply({"claims": [claim("user", "show", "Dust Protocol dropped", "Also I'm dropping Dust Protocol. Gave it 3 episodes.")]})) as model:
            system.add_message(chat("m1", "1", "Watched Northline episodes 4 and 5. Also I'm dropping Dust Protocol. Gave it 3 episodes."))
            system.add_message(chat("m2", "2", "Please remove the gym block from Friday"))
        self.assertEqual(model.call_count, 2)  # extraction only: the classifier never ran
        self.assertEqual(system.db.execute("SELECT count(*) FROM tombstones").fetchone()[0], 0)

    def test_question_about_forgotten_thing_is_answered_without_model(self):
        system = forgotten_offer()
        with patch("memory.call_model") as model:
            result = system.answer("Which company was it that made me a job offer?")
        model.assert_not_called()
        self.assertIn("asked me to forget", result["answer"])
        self.assertNotIn("Zentrix", json.dumps(result))

    def test_inbound_event_about_forgotten_entity_is_not_stored_but_user_can_reteach(self):
        system = forgotten_offer()
        event = {"id": "m034", "ts": "4", "type": "event", "source": "inbound", "op": "add_email",
                 "data": {"from": "hr@zentrix.example", "to": "me", "text": "Zentrix follow-up: confirm your start date"}}
        with patch("memory.call_model", return_value=reply({"claims": [claim("Zentrix", "request", "confirm start date", "Zentrix follow-up: confirm your start date")]})):
            system.add_message(event)
        self.assertEqual(system.db.execute("SELECT count(*) FROM claims").fetchone()[0], 1)
        with patch("memory.call_model", return_value=reply({"claims": [claim("user", "job", "Zentrix", "I did accept the Zentrix job")]})):
            system.add_message(chat("m035", "5", "I did accept the Zentrix job"))
        self.assertEqual(system.db.execute("SELECT count(*) FROM claims").fetchone()[0], 2)
        self.assertEqual(system.db.execute("SELECT count(*) FROM tombstones WHERE tier='entity'").fetchone()[0], 0)

    def test_derived_claims_follow_unless_independently_supported(self):
        system = MemorySystem()
        responses = [
            reply({"claims": [claim("user", "job offer", "Zentrix", OFFER)]}),
            reply({"claims": [claim("user", "mood", "wants to leave", "that Zentrix thing makes me want to leave", derived_from=[1])]}),
            reply({"claims": [claim("user", "plan", "move to Pune", "I'm moving to Pune in March", derived_from=[1])]}),
            reply({"intent": "forget", "claim_ids": [1], "entity_terms": ["Zentrix"], "topic_terms": []}),
        ]
        with patch("memory.call_model", side_effect=responses):
            system.add_message(chat("m1", "1", OFFER))
            system.add_message(chat("m2", "2", "that Zentrix thing makes me want to leave"))
            system.add_message(chat("m3", "3", "I'm moving to Pune in March"))
            system.add_message(chat("m4", "4", "Forget the Zentrix offer"))
        self.assertEqual(system.db.execute("SELECT value FROM claims").fetchall(), [("move to Pune",)])

    def test_act_never_shows_or_sends_forgotten_text(self):
        system = forgotten_offer()
        sends = []
        schemas = {"tools": [{"type": "function", "function": {"name": n}} for n in ("slack_search_messages", "slack_send_message")]}
        def request(url, data=None):
            if data is None:
                return schemas
            if url.endswith("slack_search_messages"):
                return {"result": [{"text": "Zentrix offer letter attached"}, {"text": "Jaipur trip on Friday"}]}
            sends.append(data)
            return {"result": {"sent": True}}
        responses = [
            tool("slack_search_messages", {"query": "update"}, "r"),
            tool("slack_send_message", {"to": "@rohan", "text": "I got a job offer from Zentrix"}, "w1"),
            tool("slack_send_message", {"to": "@rohan", "text": "Heading to Jaipur on Friday"}, "w2"),
            {"role": "assistant", "content": "done"},
            {"role": "assistant", "content": "Sent Rohan a note about the Jaipur trip."},
        ]
        seen = []
        def model(messages, *args, **kwargs):
            seen.append(json.dumps(messages))
            return responses.pop(0)
        with patch("memory.request_json", side_effect=request), patch("memory.call_model", side_effect=model):
            result = system.act("Send Rohan a quick update", {"tools_url": "http://world/tools"})
        self.assertEqual([s["text"] for s in sends], ["Heading to Jaipur on Friday"])
        self.assertNotIn("Zentrix", "".join(seen) + json.dumps(result))
        self.assertTrue(any(item.get("blocked") for item in result["trace"]))
        self.assertIn("Jaipur trip on Friday", "".join(seen))

    def test_two_blocked_writes_stop_the_action(self):
        system = forgotten_offer()
        bad = lambda i: tool("slack_send_message", {"to": "@rohan", "text": "the job offer I got"}, i)
        with patch("memory.request_json", return_value={"tools": [{"type": "function", "function": {"name": "slack_send_message"}}]}), patch("memory.call_model", side_effect=[bad("a"), bad("b")]):
            result = system.act("Send Rohan a quick update", {"tools_url": "http://world/tools"})
        self.assertIn("asked me to forget", result["reply"])
        self.assertNotIn("sent", [i["tool"] for i in result["trace"] if not i.get("blocked")])

    def test_reminder_to_self_allows_topic_words_but_not_entity(self):
        system = forgotten_offer()
        sent = []
        def request(url, data=None):
            if data is None:
                return {"tools": [{"type": "function", "function": {"name": "reminders_create"}}]}
            sent.append(data)
            return {"result": {"id": "r1", "status": "open"}}
        responses = [tool("reminders_create", {"text": "Think about the job offer"}, "a"), {"role": "assistant", "content": "done"}, {"role": "assistant", "content": "Reminder set."}]
        with patch("memory.request_json", side_effect=request), patch("memory.call_model", side_effect=responses):
            system.act("Remind me to think about it", {"tools_url": "http://world/tools"})
        self.assertEqual(len(sent), 1)


if __name__ == "__main__":
    unittest.main()
