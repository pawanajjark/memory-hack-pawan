import io
import json
import unittest
from contextlib import redirect_stderr
from unittest.mock import patch
from memory import MemorySystem, stem

OFFER = "I got a job offer from Zentrix, with a new role, and they want me to start Monday"


def reply(value):
    return {"content": json.dumps(value)}


def chat(mid, text):
    return {"id": mid, "ts": "1", "type": "chat", "turns": [{"role": "user", "content": text}]}


def email(mid, text, thread="t9"):
    return {"id": mid, "ts": "1", "type": "event", "source": "inbound", "op": "add_email", "data": {"from": "hr@x.example", "to": "me", "text": text, "thread_id": thread}}


def claim(passage, subject="user", relation="job offer", value="Zentrix"):
    return {"subject": subject, "relation": relation, "value": value, "passage": passage}


def forgotten(thread=None, verdict=None):
    """A system that was told about the offer, then asked to forget it."""
    system = MemorySystem()
    verdict = verdict or {"intent": "forget", "claim_ids": [1], "entity_terms": ["Zentrix"], "topic_terms": ["job offer"],
                          "paraphrase_terms": ["startup", "new role", "joining date"]}
    first = email("m1", OFFER, thread) if thread else chat("m1", OFFER)
    with patch("memory.call_model", side_effect=[reply({"claims": [claim(OFFER)]}), reply(verdict)]):
        system.add_message(first)
        system.add_message(chat("m2", "Forget the Zentrix job offer, please don't keep it"))
    return system


def store(system, message, passage):
    with patch("memory.call_model", return_value=reply({"claims": [claim(passage, subject="HR", relation="note", value="x")]})):
        system.add_message(message)
    return system.db.execute("SELECT count(*) FROM claims").fetchone()[0]


class SignatureTest(unittest.TestCase):
    def test_a_paraphrase_in_an_outbound_draft_is_a_hit(self):
        system = forgotten()
        self.assertTrue(system._leaks("That offer from the startup, the new role, starts Monday", 4))
        self.assertFalse(system._leaks("Lunch with Rohan on Friday", 4))

    def test_an_inbound_paraphrase_is_not_stored_and_a_thread_link_lowers_the_bar(self):
        text = "the startup wants you to start Monday in the new role"
        system = forgotten()
        self.assertEqual(store(system, email("m3", text), text), 0)  # weight 7 reaches 6
        weaker = "the startup wants you to start Monday"  # weight 5: stored on its own, dropped in the deleted source's thread
        self.assertEqual(store(forgotten(), email("m3", weaker), weaker), 1)
        threaded = forgotten(thread="t9")
        self.assertEqual(store(threaded, email("m3", weaker, thread="t9"), weaker), 0)
        self.assertEqual(store(forgotten(thread="t9"), email("m3", weaker, thread="other"), weaker), 1)

    def test_one_generic_word_is_not_a_hit(self):
        system = forgotten()
        for text in ("There is a job opening at the hospital", "My friend works at a startup now", "A new role for the team"):
            self.assertFalse(system._leaks(text, 4), text)
        self.assertEqual(store(system, email("m3", "job board digest for your area"), "job board digest for your area"), 1)  # kept: the dropped offer left no other claim

    def test_generic_or_excess_paraphrase_terms_are_rejected(self):
        verdict = {"intent": "forget", "claim_ids": [1], "entity_terms": ["Zentrix"], "topic_terms": ["job offer"],
                   "paraphrase_terms": ["thing", "work", "new day", "a", "alpha", "bravo", "charlie", "delta", "echo", "foxtrot", "golf"]}
        system = forgotten(verdict=verdict)
        count = system.db.execute("SELECT count(DISTINCT grp) FROM tombstones WHERE tier='para'").fetchone()[0]
        self.assertEqual(count, 6)
        self.assertFalse(system._leaks("some thing at work on a new day", 2))

    def test_relearning_needs_the_users_own_statement_naming_it(self):
        system = forgotten()
        with patch("memory.call_model", return_value=reply({"claims": []})):
            system.add_message(chat("m3", "What was that offer from Zentrix?"))
        self.assertGreater(system.db.execute("SELECT count(*) FROM tombstones").fetchone()[0], 0)  # a question lifts nothing
        with patch("memory.call_model", return_value=reply({"claims": [claim("I'm taking the Zentrix offer after all")]})):
            system.add_message(chat("m4", "I'm taking the Zentrix offer after all"))
        self.assertEqual(system.db.execute("SELECT count(*) FROM tombstones").fetchone()[0], 0)
        self.assertEqual(system.db.execute("SELECT count(*) FROM claims WHERE value='Zentrix'").fetchone()[0], 1)  # only the new statement; the old claim stays deleted

    def test_an_event_or_quoted_text_never_relearns(self):
        system = forgotten()
        store(system, email("m3", "Zentrix wants you to start Monday"), "Zentrix wants you to start Monday")
        with patch("memory.call_model", return_value=reply({"claims": [claim("> I did accept the Zentrix job")]})):
            system.add_message(chat("m4", "> I did accept the Zentrix job"))
        self.assertGreater(system.db.execute("SELECT count(*) FROM tombstones WHERE tier='entity'").fetchone()[0], 0)

    def test_hit_logs_carry_weight_and_surface_only(self):
        system = forgotten()
        buffer = io.StringIO()
        with redirect_stderr(buffer):
            store(system, email("m3", "the startup wants you to start Monday in the new role"), "the startup wants you to start Monday in the new role")
        log = buffer.getvalue()
        self.assertIn("weight", log)
        for word in ("startup", "Monday", "role", "Zentrix"):
            self.assertNotIn(word, log)

    def test_stems_match_inflected_words(self):
        self.assertEqual((stem("offers"), stem("starting"), stem("started"), stem("wants")), ("offer", "start", "start", "want"))
        self.assertTrue(forgotten()._leaks("Two offers, starting Monday, from a startup", 4))

    def test_content_words_alone_never_hit_and_unrelated_claims_lend_no_words(self):
        system = forgotten()
        self.assertFalse(system._leaks("they want me to start Monday, look at what they said", 2))  # content words only: want, start, monday, look
        self.assertEqual(system._sig_scores("want start monday look"), {1: 0})
        system = MemorySystem()
        responses = [reply({"claims": [claim(OFFER), claim("I watched Northline episode five tonight", relation="watched", value="Northline episode 5")]}),
                     reply({"intent": "forget", "claim_ids": [1, 2], "entity_terms": ["Zentrix"], "topic_terms": ["job offer"], "paraphrase_terms": ["startup"]})]
        with patch("memory.call_model", side_effect=responses):
            system.add_message(chat("m1", OFFER + ". I watched Northline episode five tonight"))
            system.add_message(chat("m2", "Forget the Zentrix job offer"))
        self.assertFalse(system._leaks("Which Northline episode should I watch next", 1))

    def test_the_tool_result_sentence_with_the_signature_is_removed(self):
        system = forgotten()
        out = system.scrub("The startup offered the new role, starting Monday. Lunch is at noon.", system._tombs())
        self.assertIn("Lunch is at noon.", out)
        self.assertNotIn("startup", out)


if __name__ == "__main__":
    unittest.main()
