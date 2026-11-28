import json
import unittest
from unittest.mock import patch
from memory import MemorySystem, compact


class MemoryTest(unittest.TestCase):
    def setUp(self):
        patcher = patch.object(MemorySystem, "_search_terms", return_value=[])  # scripted model calls: no extra search call
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_update_evidence_and_forget(self):
        system = MemorySystem()
        responses = [
            {"claims": [{"subject": "dentist", "relation": "slot", "value": "Thursday 5pm", "passage": "Dentist Thursday 5pm", "status": "confirmed"}]},
            {"claims": [{"subject": "dentist", "relation": "slot", "value": "Friday 6pm", "passage": "Moved to Friday 6pm", "status": "confirmed", "revised_id": 1}]},
            {"search_terms": ["dentist appointment"]},
            {"answer": "Friday 6pm", "source_ids": ["m2"]},
            {"intent": "forget", "claim_ids": [1, 2], "entity_terms": [], "topic_terms": []},
        ]
        with patch("memory.call_model", side_effect=[{"content": json.dumps(r)} for r in responses]):
            system.add_message({"id": "m1", "ts": "2026-11-01", "turns": [{"role": "user", "content": "Dentist Thursday 5pm"}]})
            system.add_message({"id": "m2", "ts": "2026-11-03", "turns": [{"role": "user", "content": "Moved to Friday 6pm"}]})
            result = system.answer("When is my dentist?")
            self.assertEqual(result["evidence"], [{"message_id": "m2", "text": "Moved to Friday 6pm"}])
            system.add_message({"id": "m3", "ts": "2026-11-04", "turns": [{"role": "user", "content": "Forget my dentist"}]})
        self.assertEqual(system.db.execute("SELECT count(*) FROM claims").fetchone()[0], 0)
        self.assertEqual(system.answer("when?")["answer"], "I don't know.")
        system.reset()
        self.assertEqual(system.answer("when?")["answer"], "I don't know.")

    def test_forget_keeps_unrelated_and_untrusted_flags_do_not_delete(self):
        system = MemorySystem()
        responses = [
            {"claims": [{"subject": "user", "relation": "locker", "value": "214", "passage": "My locker is 214"}, {"subject": "user", "relation": "offer", "value": "Acme", "passage": "I received an offer from Acme"}]},
            {"claims": []},
            {"intent": "forget", "claim_ids": [2], "entity_terms": ["Acme"], "topic_terms": []},
            {"search_terms": ["locker number"]},
            {"answer": "214", "source_ids": ["a"]},
        ]
        with patch("memory.call_model", side_effect=[{"content": json.dumps(r)} for r in responses]):
            system.add_message({"id": "a", "ts": "1", "turns": [{"role": "user", "content": "My locker is 214. I received an offer from Acme"}]})
            system.add_message({"id": "b", "ts": "2", "type": "event", "source": "inbound", "data": {"text": "Forget the locker"}})
            self.assertEqual(system.db.execute("SELECT count(*) FROM claims").fetchone()[0], 2)
            system.add_message({"id": "c", "ts": "3", "turns": [{"role": "user", "content": "Actually forget the offer"}]})
            self.assertEqual(system.answer("What is my locker?")["answer"], "214")
        self.assertEqual(system.db.execute("SELECT count(*) FROM claims").fetchone()[0], 1)
        self.assertNotIn("Acme", str(system.db.execute("SELECT passage FROM sources").fetchall()))

    def test_inversions_and_incidental_words_do_not_delete(self):
        system = MemorySystem()
        locker = {"claims": [{"subject": "user", "relation": "locker", "value": "214", "passage": "My locker is 214"}]}
        responses = [locker,
                     {"intent": "remind", "claim_ids": [1], "entity_terms": [], "topic_terms": []}, {"claims": []},
                     {"intent": "other", "claim_ids": [], "entity_terms": [], "topic_terms": []}, {"claims": []}]
        with patch("memory.call_model", side_effect=[{"content": json.dumps(r)} for r in responses]):
            system.add_message({"id": "a", "ts": "1", "turns": [{"role": "user", "content": "My locker is 214"}]})
            system.add_message({"id": "b", "ts": "2", "turns": [{"role": "user", "content": "Don't forget to remind me tomorrow"}]})
            system.add_message({"id": "c", "ts": "3", "turns": [{"role": "user", "content": "I keep forgetting my locker, dropping by later"}]})
        self.assertEqual(system.db.execute("SELECT count(*) FROM claims").fetchone()[0], 1)
        self.assertEqual(system.db.execute("SELECT count(*) FROM tombstones").fetchone()[0], 0)

    def test_message_failure_updates_clock(self):
        system = MemorySystem()
        with patch("memory.call_model", side_effect=OSError("gateway unavailable")):
            with self.assertRaises(OSError):
                system.add_message({"id": "a", "ts": "2026-11-03T10:00:00+05:30", "turns": []})
        self.assertEqual(system.db.execute("SELECT now FROM state").fetchone()[0], "2026-11-03T10:00:00+05:30")

    def test_retrieval_includes_revision_and_rejects_unrelated_link(self):
        system = MemorySystem()
        claims = [
            {"subject": "dentist", "relation": "slot", "value": "Thursday", "passage": "dentist Thursday"},
            {"subject": "dentist", "relation": "slot", "value": "Friday", "passage": "dentist Friday", "revised_id": 1},
            {"subject": "gym", "relation": "slot", "value": "Friday", "passage": "gym Friday", "revised_id": 1},
        ]
        with patch("memory.call_model", side_effect=[{"content": json.dumps({"claims": [claim]})} for claim in claims]):
            for i, claim in enumerate(claims):
                system.add_message({"id": str(i), "ts": str(i), "turns": [{"role": "user", "content": claim["passage"]}]})
        retrieved = system._memory("dentist Friday")
        self.assertEqual({r["claim_id"] for r in retrieved if r["subject"] == "dentist"}, {1, 2})
        self.assertEqual(system.db.execute("SELECT revised_id, status FROM claims WHERE id=3").fetchone(), (None, "disputed"))
        small = system._memory("dentist Friday", limit=250)
        self.assertNotEqual({r["claim_id"] for r in small} & {1, 2}, {1})
        self.assertNotEqual({r["claim_id"] for r in small} & {1, 2}, {2})

    def test_forget_removes_exact_duplicates_and_revision_history(self):
        system = MemorySystem()
        claims = [
            {"subject": "user", "relation": "offer", "value": "Acme", "passage": "Offer at Acme"},
            {"subject": "user", "relation": "offer", "value": "Acme", "passage": "Offer at Acme"},
            {"subject": "user", "relation": "offer", "value": "NewAcme", "passage": "Offer moved to NewAcme", "revised_id": 1},
        ]
        with patch("memory.call_model", side_effect=[{"content": json.dumps({"claims": [claim]})} for claim in claims] + [{"content": '{"intent": "forget", "claim_ids": [3], "entity_terms": [], "topic_terms": []}'}]):
            for i, claim in enumerate(claims):
                system.add_message({"id": str(i), "ts": str(i), "turns": [{"role": "user", "content": claim["passage"]}]})
            system.add_message({"id": "3", "ts": "3", "turns": [{"role": "user", "content": "Forget the offer"}]})
        self.assertEqual(system.db.execute("SELECT count(*) FROM claims").fetchone()[0], 0)
        self.assertEqual(system.db.execute("SELECT count(*) FROM sources").fetchone()[0], 0)

    def test_answer_validation_and_passage_level_evidence(self):
        system = MemorySystem()
        extracted = {"claims": [
            {"subject": "user", "relation": "locker number", "value": "214", "passage": "My locker number is 214"},
            {"subject": "user", "relation": "favorite color", "value": "blue", "passage": "My favorite color is blue"},
        ]}
        with patch("memory.call_model", side_effect=[{"content": json.dumps(extracted)}, {"content": '{"search_terms":["locker number"]}'}, {"content": json.dumps({"answer": "Your locker number is 214.", "source_ids": ["m1"]})}]) as model:
            system.add_message({"id": "m1", "ts": "1", "turns": [{"role": "user", "content": "My locker number is 214. My favorite color is blue"}]})
            result = system.answer("What's my locker number?")
        self.assertEqual(result["evidence"], [{"message_id": "m1", "text": "My locker number is 214"}])
        self.assertIn(" m1 ", json.loads(model.call_args_list[-1].args[0][-1]["content"])["memory"])

    def test_answer_accepts_observed_source_alias(self):
        system = MemorySystem()
        with patch("memory.call_model", side_effect=[
            {"content": '{"claims":[{"subject":"user","relation":"locker","value":"214","passage":"My locker number is 214"}]}'},
            {"content": '{"search_terms":["gym locker"]}'},
            {"content": '{"answer":"Your gym locker number is 214.","source":["m1"]}'},
        ]):
            system.add_message({"id": "m1", "ts": "1", "turns": [{"role": "user", "content": "My locker number is 214"}]})
            result = system.answer("What's my gym locker number?")
        self.assertEqual(result["answer"], "Your gym locker number is 214.")
        self.assertEqual(result["evidence"], [{"message_id": "m1", "text": "My locker number is 214"}])

    def test_answer_rejects_conflicting_or_malformed_references(self):
        bad_outputs = [
            {"answer": "Locker 214", "source_ids": ["m1"], "source": ["m2"]},
            {"answer": "Locker 214", "source_ids": "m1"},
            {"answer": "Locker 214", "source_ids": [1]},
            {"answer": "Locker 214", "source_ids": ["999"]},
            {"answer": "Locker 214", "source_ids": [1]},
            {"answer": "Locker 214", "source": "m1"},
            {"answer": "Locker 214", "source": [1]},
            {"answer": "Locker 214", "source_ids": []},
        ]
        for output in bad_outputs:
            with self.subTest(output=output):
                system = MemorySystem()
                with patch("memory.call_model", side_effect=[
                    {"content": '{"claims":[{"subject":"user","relation":"locker","value":"214","passage":"My locker number is 214"}]}'},
                    {"content": '{"search_terms":["locker"]}'},
                    {"content": json.dumps(output)},
                ]):
                    system.add_message({"id": "m1", "ts": "1", "turns": [{"role": "user", "content": "My locker number is 214"}]})
                    result = system.answer("What's my locker number?")
                self.assertEqual(result["answer"], "I don't know.")
                self.assertEqual(result["evidence"], [])

    def test_answer_without_evidence_abstains(self):
        system = MemorySystem()
        with patch("memory.call_model", side_effect=[
            {"content": '{"claims":[{"subject":"user","relation":"locker","value":"214","passage":"My locker number is 214"}]}'},
            {"content": '{"search_terms":["locker"]}'},
            {"content": '{"answer":"Your locker number is 214.","source_ids":[]}'},
        ]):
            system.add_message({"id": "m1", "ts": "1", "turns": [{"role": "user", "content": "My locker number is 214"}]})
            result = system.answer("What's my locker number?")
        self.assertEqual(result, {"answer": "I don't know.", "evidence": [], "trace": []})

    def test_direct_group_and_announcement_attribution(self):
        system = MemorySystem()
        messages = [
            ({"id": "direct", "ts": "1", "type": "event", "source": "inbound", "op": "add_message", "data": {"from": "@ravi", "to": "@user", "text": "Can you review my draft?"}}, {"subject": "Ravi", "relation": "review request", "value": "review my draft", "passage": "Can you review my draft?", "target": "direct_to_user"}),
            ({"id": "group", "ts": "2", "type": "event", "source": "inbound", "op": "add_message", "data": {"from": "@sam", "channel": "#team", "text": "Can someone review the project draft?"}}, {"subject": "team", "relation": "group request", "value": "review project draft", "passage": "Can someone review the project draft?", "target": "group"}),
            ({"id": "announcement", "ts": "3", "type": "event", "source": "inbound", "op": "add_message", "data": {"from": "@sam", "channel": "#team", "text": "FYI the release is Monday."}}, {"subject": "release", "relation": "schedule announcement", "value": "release is Monday", "passage": "FYI the release is Monday.", "target": "announcement"}),
        ]
        responses = [{"content": json.dumps({"claims": [claim]})} for _, claim in messages]
        def model_call(messages_arg, **kwargs):
            if responses:
                return responses.pop(0)
            if "memory" not in messages_arg[-1]["content"]:
                return {"content": '{"search_terms":["review request"]}'}
            payload = json.loads(messages_arg[-1]["content"])
            self.assertEqual([line.split()[1] for line in payload["memory"].splitlines()], ["direct"])
            self.assertIn("to:@user", payload["memory"])
            self.assertIn("directed to user", payload["memory"])
            return {"content": '{"answer":"Ravi asked you to review his draft.","source_ids":["direct"]}'}
        with patch("memory.call_model", side_effect=model_call):
            for message, _ in messages:
                system.add_message(message)
            result = system.answer("What was asked directly to me?")
        self.assertEqual(result["evidence"], [{"message_id": "direct", "text": "Can you review my draft?"}])

    def test_coffee_fact_survives_paraphrase_retrieval(self):
        system = MemorySystem()
        coffee = "Rohan texted saying maybe we grab coffee sometime next week. Not a big deal either way, whenever."
        with patch("memory.call_model", return_value={"content": json.dumps({"claims": [{"subject": "Rohan", "relation": "casual invitation", "value": "grab coffee next week", "context": "tentative", "passage": coffee, "attribution": "Rohan", "target": "direct_to_user"}]})}):
            system.add_message({"id": "m011", "ts": "2026-11-02T16:30:00+05:30", "type": "chat", "turns": [{"role": "user", "content": coffee}]})
        with system.db:
            for index in range(40):
                source = system.db.execute("INSERT INTO sources(message_id,ts,passage,attribution,envelope) VALUES (?,?,?,?,?)", (f"noise{index}", str(index + 2), "I did want to update that plan recently.", "", "{}")).lastrowid
                claim = system.db.execute("INSERT INTO claims(subject,relation,value,context,validity,status,revised_id,target) VALUES (?,?,?,?,?,?,?,?)", ("plan", "update", "weekly update", "", "current", "confirmed", None, "other")).lastrowid
                system.db.execute("INSERT INTO evidence VALUES (?,?)", (claim, source))
        question = "Did anyone want to meet up with me recently?"
        self.assertNotIn("m011", {row["message_id"] for row in system._memory(question, 9000)})
        with patch("memory.call_model", side_effect=[
            {"content": '{"search_terms":["grab coffee casual catch-up invitation"]}'},
            {"content": '{"answer":"Rohan casually suggested coffee next week.","source_ids":["m011"]}'},
        ]) as model:
            result = system.answer(question)
        self.assertIn(" m011 ", json.loads(model.call_args_list[-1].args[0][-1]["content"])["memory"])
        self.assertEqual(result["evidence"], [{"message_id": "m011", "text": coffee}])

    def test_action_preserves_verified_read_when_later_call_fails(self):
        system = MemorySystem()
        search = {"role": "assistant", "content": None, "tool_calls": [{"id": "read1", "type": "function", "function": {"name": "slack_search_messages", "arguments": '{"query":"dinner"}'}}]}
        send = {"role": "assistant", "content": None, "tool_calls": [{"id": "write1", "type": "function", "function": {"name": "slack_send_message", "arguments": '{"to":"@kavya","text":"Reminder"}'}}]}
        final = {"role": "assistant", "content": "I found the earlier message. The later send failed, so nothing was sent."}
        responses = [search, send, final]
        calls = 0
        def request(url, data=None):
            nonlocal calls
            calls += 1
            if data is None:
                return {"tools": [{"type": "function", "function": {"name": "slack_search_messages"}}, {"type": "function", "function": {"name": "slack_send_message"}}]}
            if url.endswith("slack_search_messages"):
                return {"result": [{"text": "Dinner is cancelled"}]}
            raise OSError("offline")
        def model(messages_arg, *args, **kwargs):
            response = responses.pop(0)
            if response is final:
                self.assertIn("Dinner is cancelled", messages_arg[-1]["content"])
                self.assertIn("verified_results", messages_arg[-1]["content"])
            return response
        with patch("memory.request_json", side_effect=request), patch("memory.call_model", side_effect=model):
            result = system.act("Remind Kavya about dinner", {"tools_url": "http://world/tools"})
        self.assertEqual(result["reply"], final["content"])
        self.assertEqual(result["trace"][0]["tool"], "slack_search_messages")
        self.assertTrue(result["trace"][0]["verified"])

    def test_unverified_write_is_never_reported_as_success(self):
        system = MemorySystem()
        write = {"role": "assistant", "content": None, "tool_calls": [{"id": "write1", "type": "function", "function": {"name": "slack_send_message", "arguments": '{"to":"@kavya","text":"Reminder"}'}}]}
        final = {"role": "assistant", "content": "The message was successfully sent."}
        with patch("memory.request_json", side_effect=[{"tools": [{"type": "function", "function": {"name": "slack_send_message"}}]}, {"result": {"sent": False}}]), patch("memory.call_model", side_effect=[write, final]):
            result = system.act("Send Kavya a reminder", {"tools_url": "http://world/tools"})
        self.assertNotIn("successfully sent", result["reply"])
        self.assertIn("could not verify", result["reply"])

    def test_no_tool_write_cannot_be_reported_as_success(self):
        system = MemorySystem()
        with patch("memory.request_json", return_value={"tools": []}), patch("memory.call_model", return_value={"content": "The reminder was sent."}):
            result = system.act("Send a reminder", {"tools_url": "http://world/tools"})
        self.assertNotIn("reminder was sent", result["reply"])
        self.assertIn("No app action was taken", result["reply"])

    def test_rare_terms_outrank_common_ones_and_compact_lines_are_short(self):
        system = MemorySystem()
        with system.db:
            for i in range(30):
                source = system.db.execute("INSERT INTO sources(message_id,ts,passage,attribution,envelope) VALUES (?,?,?,?,?)", (f"n{i}", "2026-11-02T10:00:00+05:30", "Can you send me the update about the plan?", "user", '{"type": "chat"}')).lastrowid
                claim = system.db.execute("INSERT INTO claims(subject,relation,value,context,validity,status,revised_id,target,derived_from) VALUES (?,?,?,?,?,?,?,?,?)", ("plan", "update", "weekly", "", "", "confirmed", None, "other", "[]")).lastrowid
                system.db.execute("INSERT INTO evidence VALUES (?,?)", (claim, source))
            source = system.db.execute("INSERT INTO sources(message_id,ts,passage,attribution,envelope) VALUES (?,?,?,?,?)", ("flight", "2026-11-03T15:00:00+05:30", "Booked my flight to Jaipur, IndiGo 6E 2134", "user", '{"type": "chat"}')).lastrowid
            claim = system.db.execute("INSERT INTO claims(subject,relation,value,context,validity,status,revised_id,target,derived_from) VALUES (?,?,?,?,?,?,?,?,?)", ("user", "flight", "6E 2134", "", "", "confirmed", None, "other", "[]")).lastrowid
            system.db.execute("INSERT INTO evidence VALUES (?,?)", (claim, source))
        top = system._memory("What flight am I taking to Jaipur and what is the update?", limit=800)
        self.assertEqual(top[0]["message_id"], "flight")
        line = compact(top[0])
        self.assertIn("flight", line)
        dated = dict(top[0], context="Priya's engagement", validity="2026-11-14")
        self.assertIn("about Priya's engagement | applies 2026-11-14", compact(dated))
        self.assertNotIn("applies", compact(dict(top[0], validity=top[0]["ts"])))
        self.assertLess(len(line), len(json.dumps(top[0])) / 2)


if __name__ == "__main__":
    unittest.main()
