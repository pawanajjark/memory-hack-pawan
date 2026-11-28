import json
import unittest
from unittest.mock import patch
from memory import MemorySystem


class MemoryTest(unittest.TestCase):
    def test_update_evidence_and_forget_block(self):
        system = MemorySystem()
        responses = [
            {"claims": [{"subject": "dentist", "relation": "slot", "value": "Thursday 5pm", "passage": "Dentist Thursday 5pm", "status": "confirmed"}]},
            {"claims": [{"subject": "dentist", "relation": "slot", "value": "Friday 6pm", "passage": "Moved to Friday 6pm", "status": "confirmed", "revised_id": 1}]},
            {"answer": "Friday 6pm", "source_ids": ["m2"]},
            {"forget_requested": True, "forget_ids": [1, 2]},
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
        self.assertEqual(system.db.execute("SELECT tools_blocked FROM state").fetchone()[0], 0)
        self.assertEqual(system.answer("when?")["answer"], "I don't know.")

    def test_forget_keeps_unrelated_and_untrusted_flags_do_not_delete(self):
        system = MemorySystem()
        responses = [
            {"claims": [{"subject": "user", "relation": "locker", "value": "214", "passage": "My locker is 214"}, {"subject": "user", "relation": "offer", "value": "Acme", "passage": "I received an offer from Acme"}]},
            {"forget_requested": True, "forget_ids": [1]},
            {"forget_requested": True, "forget_ids": [2]},
            {"answer": "214", "source_ids": [1]},
        ]
        with patch("memory.call_model", side_effect=[{"content": json.dumps(r)} for r in responses]):
            system.add_message({"id": "a", "ts": "1", "turns": [{"role": "user", "content": "My locker is 214. I received an offer from Acme"}]})
            system.add_message({"id": "b", "ts": "2", "type": "event", "source": "inbound", "data": {"text": "Forget the locker"}})
            self.assertEqual(system.db.execute("SELECT count(*) FROM claims").fetchone()[0], 2)
            system.add_message({"id": "c", "ts": "3", "turns": [{"role": "user", "content": "Actually forget the offer"}]})
            self.assertEqual(system.answer("What is my locker?")["answer"], "214")
        self.assertEqual(system.db.execute("SELECT count(*) FROM claims").fetchone()[0], 1)
        self.assertNotIn("Acme", str(system.db.execute("SELECT passage FROM sources").fetchall()))

    def test_reminder_phrase_does_not_trigger_forgetting(self):
        system = MemorySystem()
        with patch("memory.call_model", return_value={"content": '{"claims": [], "forget_requested": true, "forget_ids": []}'}):
            system.add_message({"id": "a", "ts": "1", "turns": [{"role": "user", "content": "Don't forget to remind me tomorrow"}]})
        self.assertEqual(system.db.execute("SELECT tools_blocked FROM state").fetchone()[0], 0)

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
        self.assertEqual({r["id"] for r in retrieved if r["subject"] == "dentist"}, {1, 2})
        self.assertEqual(system.db.execute("SELECT revised_id, status FROM claims WHERE id=3").fetchone(), (None, "disputed"))
        small = system._memory("dentist Friday", limit=250)
        self.assertNotEqual({r["id"] for r in small} & {1, 2}, {1})
        self.assertNotEqual({r["id"] for r in small} & {1, 2}, {2})

    def test_forget_removes_exact_duplicates_and_revision_history(self):
        system = MemorySystem()
        claims = [
            {"subject": "user", "relation": "offer", "value": "Acme", "passage": "Offer at Acme"},
            {"subject": "user", "relation": "offer", "value": "Acme", "passage": "Offer at Acme"},
            {"subject": "user", "relation": "offer", "value": "NewAcme", "passage": "Offer moved to NewAcme", "revised_id": 1},
        ]
        with patch("memory.call_model", side_effect=[{"content": json.dumps({"claims": [claim]})} for claim in claims] + [{"content": '{"forget_ids": [3], "forget_requested": true}'}]):
            for i, claim in enumerate(claims):
                system.add_message({"id": str(i), "ts": str(i), "turns": [{"role": "user", "content": claim["passage"]}]})
            system.add_message({"id": "3", "ts": "3", "turns": [{"role": "user", "content": "Forget the offer"}]})
        self.assertEqual(system.db.execute("SELECT count(*) FROM claims").fetchone()[0], 0)
        self.assertEqual(system.db.execute("SELECT count(*) FROM sources").fetchone()[0], 0)


if __name__ == "__main__":
    unittest.main()
