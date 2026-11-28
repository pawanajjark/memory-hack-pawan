import io
import json
import unittest
from unittest.mock import patch
import memory
from memory import MemorySystem, budget, call_model


def reply(value):
    return {"content": json.dumps(value)}


def gateway(*args, **kwargs):
    return io.BytesIO(b'{"choices":[{"message":{"content":"{}"}}]}')


class BudgetTest(unittest.TestCase):
    def test_request_budget_counts_calls_tokens_and_time_then_resets(self):
        with patch.object(memory, "BASE_URL", "http://gw"), patch.object(memory, "API_KEY", "k"), patch("urllib.request.urlopen", side_effect=gateway):
            with budget(1, 10000, 30):
                call_model([{"role": "user", "content": "hi"}])
                with self.assertRaisesRegex(ValueError, "call budget"):
                    call_model([{"role": "user", "content": "hi"}])
            with budget(5, 50, 30):
                with self.assertRaisesRegex(ValueError, "exceeds budget"):
                    call_model([{"role": "user", "content": "word " * 400}])
            with budget(5, 10000, -1):
                with self.assertRaises(TimeoutError):
                    call_model([{"role": "user", "content": "hi"}])
            call_model([{"role": "user", "content": "word " * 400}])  # limits do not leak into the next request

    def test_message_retries_with_less_prior_context_when_budget_is_short(self):
        system = MemorySystem()
        with system.db:
            for i in range(60):
                s = system.db.execute("INSERT INTO sources(message_id,ts,passage,attribution,envelope) VALUES (?,?,?,?,?)", (f"n{i}", "1", "plan update for the week", "user", '{"type": "chat"}')).lastrowid
                c = system.db.execute("INSERT INTO claims(subject,relation,value,context,validity,status,revised_id,target,derived_from) VALUES (?,?,?,?,?,?,?,?,?)", ("plan", "update", "weekly", "", "", "confirmed", None, "other", "[]")).lastrowid
                system.db.execute("INSERT INTO evidence VALUES (?,?)", (c, s))
        sizes = []
        def model(messages, *args, **kwargs):
            sizes.append(len(messages[-1]["content"]))
            if sizes[-1] > 3000:
                raise ValueError("model input exceeds budget")
            return reply({"claims": [{"subject": "user", "relation": "plan", "value": "gym", "passage": "gym at 7 pm"}]})
        with patch("memory.call_model", side_effect=model):
            system.add_message({"id": "m1", "ts": "2", "type": "chat", "turns": [{"role": "user", "content": "plan update: gym at 7 pm"}]})
        self.assertGreater(len(sizes), 1)
        self.assertEqual(system.db.execute("SELECT count(*) FROM claims WHERE value='gym'").fetchone()[0], 1)

    def test_long_message_with_a_forget_word_sends_the_classifier_only_the_stretch_around_it(self):
        text = "filler sentence. " * 600 + "please remove that old locker note " + "more filler. " * 600
        seen = []
        def model(messages, *args, **kwargs):
            seen.append(messages[-1]["content"])
            return reply({"intent": "other", "claim_ids": [], "entity_terms": [], "topic_terms": []} if len(seen) == 1 else {"claims": []})
        with patch("memory.call_model", side_effect=model):
            MemorySystem().add_message({"id": "m1", "ts": "1", "type": "chat", "turns": [{"role": "user", "content": text}]})
        self.assertLess(len(seen[0]), 3500)
        self.assertIn("remove that old locker note", seen[0])

    def test_action_stops_between_tool_calls_when_time_is_up(self):
        clock = [1000.0]
        def request(url, data=None):
            if data is None:
                return {"tools": [{"type": "function", "function": {"name": "slack_search_messages"}}]}
            clock[0] += 100  # the first tool call takes too long
            return {"result": []}
        two = {"role": "assistant", "content": None, "tool_calls": [
            {"id": str(i), "type": "function", "function": {"name": "slack_search_messages", "arguments": '{"query":"x"}'}} for i in (1, 2)]}
        with patch("memory.time.monotonic", side_effect=lambda: clock[0]), patch("memory.request_json", side_effect=request), patch("memory.call_model", return_value=two):
            result = MemorySystem().act("Find x", {"tools_url": "http://world/tools"})
        self.assertIn("ran out of time", result["reply"])
        self.assertEqual(len(result["trace"]), 1)

    def test_classifier_timeout_does_not_lose_an_ordinary_message(self):
        system = MemorySystem()
        responses = [OSError("timed out"), reply({"claims": [{"subject": "user", "relation": "locker", "value": "214", "passage": "my locker is 214, I keep forgetting it"}]})]
        with patch("memory.call_model", side_effect=responses):
            system.add_message({"id": "m1", "ts": "1", "type": "chat", "turns": [{"role": "user", "content": "my locker is 214, I keep forgetting it"}]})
        self.assertEqual(system.db.execute("SELECT value FROM claims").fetchall(), [("214",)])

    def test_explicit_forget_command_retries_the_classifier_and_then_fails_loudly(self):
        system = MemorySystem()
        with patch("memory.call_model", side_effect=[reply({"claims": [{"subject": "user", "relation": "offer", "value": "Acme", "passage": "I got an offer from Acme"}]})]):
            system.add_message({"id": "m1", "ts": "1", "type": "chat", "turns": [{"role": "user", "content": "I got an offer from Acme"}]})
        forget = {"id": "m2", "ts": "2", "type": "chat", "turns": [{"role": "user", "content": "Forget the Acme offer"}]}
        with patch("memory.call_model", side_effect=[OSError("timed out"), reply({"intent": "forget", "claim_ids": [1], "entity_terms": ["Acme"], "topic_terms": []})]):
            system.add_message(forget)
        self.assertEqual(system.db.execute("SELECT count(*) FROM claims").fetchone()[0], 0)
        with patch("memory.call_model", side_effect=[OSError("timed out"), OSError("timed out")]):
            with self.assertRaisesRegex(ValueError, "could not be classified"):
                system.add_message(forget)


if __name__ == "__main__":
    unittest.main()
