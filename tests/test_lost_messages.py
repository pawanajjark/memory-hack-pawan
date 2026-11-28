import json
import unittest
from unittest.mock import patch
import memory
from memory import MemorySystem

CLASSIFY = {"intent": "other", "claim_ids": [], "entity_terms": [], "topic_terms": []}


def reply(value):
    return {"content": json.dumps(value)}


def chat(text, assistant=None, mid="m1"):
    turns = [{"role": "user", "content": text}] + ([{"role": "assistant", "content": assistant}] if assistant else [])
    return {"id": mid, "ts": "1", "type": "chat", "turns": turns}


def event(text, sender="@nikhil", mid="m2"):
    return {"id": mid, "ts": "1", "type": "event", "source": "inbound", "op": "add_message", "data": {"channel": "#ops", "from": sender, "text": text}}


def rows(system):
    return system.db.execute("SELECT c.subject,c.relation,c.status,c.standing,c.rule,s.passage,s.attribution FROM claims c JOIN evidence e ON e.claim_id=c.id JOIN sources s ON s.id=e.source_id ORDER BY c.id").fetchall()


def add(system, message, side_effect):
    with patch("memory.call_model", side_effect=side_effect):
        system.add_message(message)


class LostMessageTest(unittest.TestCase):
    def test_failed_extraction_is_retried_once_then_kept_as_raw_user_text_only(self):
        system, calls = MemorySystem(), []
        def model(*args, **kwargs):
            calls.append(1)
            raise OSError("gateway 429")
        add(system, chat("my locker code is 4821", assistant="Noted, your PIN is 9999"), model)
        self.assertEqual(len(calls), 2)
        self.assertEqual(rows(system), [("message", "unprocessed text", "tentative", 0, "", "my locker code is 4821", "user")])

    def test_invalid_json_and_wrong_shape_degrade_the_same_way(self):
        for bad in ({"content": "not json"}, reply(["a"]), reply({"claims": "x"})):
            system = MemorySystem()
            add(system, chat("book the dentist Thursday"), lambda *a, bad=bad, **k: bad)
            self.assertEqual([r[1:3] for r in rows(system)], [("unprocessed text", "tentative")])

    def test_no_retry_when_the_request_has_no_call_left(self):
        system, calls = MemorySystem(), []
        def model(*args, **kwargs):
            calls.append(1)
            memory.BUDGET["calls"] = 0  # the first attempt used the last call of the request
            raise OSError("slow")
        add(system, chat("remember the blue folder"), model)
        self.assertEqual(len(calls), 1)
        self.assertEqual(len(rows(system)), 1)

    def test_event_text_is_attributed_to_the_sender(self):
        system = MemorySystem()
        add(system, event("Ship the invoice by Friday", sender="@nikhil"), OSError("down"))
        self.assertEqual([(r[5], r[6]) for r in rows(system)], [("Ship the invoice by Friday", "@nikhil")])

    def test_fallback_never_sets_standing_or_acts_on_forget_words(self):
        system = MemorySystem()
        add(system, chat("Always call me after 9 pm. Also please remove that gym note"), [reply(CLASSIFY), OSError("x"), OSError("x")])
        self.assertEqual([(r[3], r[4]) for r in rows(system)], [(0, "")])
        self.assertEqual(system.db.execute("SELECT count(*) FROM tombstones").fetchone()[0], 0)

    def test_fallback_skips_forgotten_entity_from_others_but_keeps_the_users_own_words(self):
        system = MemorySystem()
        system.db.executemany("INSERT INTO tombstones(grp,h,tier) VALUES (?,?,?)", [(1, h, "entity") for h in memory.hashes("Zentrix")])
        add(system, event("Zentrix wants an answer"), OSError("down"))
        self.assertEqual(rows(system), [])
        add(system, chat("Zentrix offer came in"), OSError("down"))
        self.assertEqual(len(rows(system)), 1)

    def test_unclassifiable_forget_command_still_raises(self):
        with self.assertRaises(ValueError):
            add(MemorySystem(), chat("Forget the Zentrix offer"), OSError("down"))

    def test_long_message_sends_the_first_part_and_keeps_the_rest_as_raw_records(self):
        text = " ".join(f"Item {i} is on the shelf." for i in range(1500))
        seen = []
        def model(messages, *args, **kwargs):
            seen.append(json.loads(messages[-1]["content"])["message"]["turns"][0]["content"])
            return reply({"claims": [{"subject": "shelf", "relation": "item", "value": "0", "passage": "Item 0 is on the shelf."}]})
        system = MemorySystem()
        add(system, chat(text), model)
        self.assertEqual(len(seen), 1)
        self.assertTrue(text.startswith(seen[0]) and 10000 < len(seen[0]) <= 12000 and seen[0].endswith("."))
        stored = rows(system)
        self.assertEqual(stored[0][:2], ("shelf", "item"))
        rest = [r[5] for r in stored[1:]]
        self.assertTrue(rest and all(r[1:3] == ("unprocessed text", "tentative") for r in stored[1:]))
        self.assertTrue(all(p in text and len(p) <= 2000 for p in rest))
        self.assertEqual(" ".join(rest), text[len(seen[0]):].strip())

    def test_long_message_whose_extraction_fails_is_fully_kept(self):
        text = "Budget line one. " * 1500
        system = MemorySystem()
        add(system, chat(text), OSError("down"))
        stored = rows(system)
        self.assertEqual(stored[0][5], text[:len(stored[0][5])])
        self.assertTrue(all(r[1] == "unprocessed text" for r in stored))
        self.assertEqual("".join(r[5].replace(" ", "") for r in stored), text.replace(" ", ""))

    def test_long_assistant_text_is_not_stored(self):
        system = MemorySystem()
        add(system, chat("short question", assistant="Answer sentence. " * 2000), lambda *a, **k: reply({"claims": []}))
        self.assertEqual(rows(system), [])


if __name__ == "__main__":
    unittest.main()
