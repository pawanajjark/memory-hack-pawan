import json
import unittest
from unittest.mock import patch
from memory import MemorySystem, resolve_dates

WED = "2026-11-04T10:00:00+05:30"
NEXT_WED = "2026-11-11T10:00:00+05:30"
NOW = "2026-11-10T09:00:00+05:30"


def chat(mid, ts, text):
    return {"id": mid, "ts": ts, "type": "chat", "turns": [{"role": "user", "content": text}]}


def event(mid, ts, text):
    return {"id": mid, "ts": ts, "type": "event", "source": "inbound", "op": "add_message", "data": {"from": "@x", "to": "@me", "text": text}}


def ingest(system, message, *claims):
    base = {"subject": "user", "relation": "plans", "value": "x", "context": "", "status": "confirmed", "target": "other"}
    reply = {"content": json.dumps({"claims": [{**base, **c} for c in claims]})}
    with patch("memory.call_model", return_value=reply):
        system.add_message(message)


def row(system, mid):
    keys = ("valid_from", "valid_to", "date_source", "status", "importance", "state", "maybe_done_by")
    return dict(zip(keys, system.db.execute("SELECT " + ",".join("c." + k for k in keys) + " FROM claims c JOIN evidence e ON e.claim_id=c.id JOIN sources s ON s.id=e.source_id WHERE s.message_id=?", (mid,)).fetchone()))


def put(system, mid, subject, relation, value, vf="", vt="", importance=0, state="", status="confirmed"):
    with system.db:
        s = system.db.execute("INSERT INTO sources(message_id,ts,passage,attribution,envelope) VALUES (?,?,?,?,?)", (mid, NOW, f"{subject} {relation} {value}", "user", '{"type": "chat"}')).lastrowid
        c = system.db.execute("INSERT INTO claims(subject,relation,value,context,validity,status,target,derived_from,origin,valid_from,valid_to,importance,state) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                              (subject, relation, value, "", vf, status, "other", "[]", "user_authored", vf, vt or vf, importance, state)).lastrowid
        system.db.execute("INSERT INTO evidence VALUES (?,?)", (c, s))


class DateTest(unittest.TestCase):
    def test_phrases_resolve_against_the_message_time_not_now(self):
        self.assertEqual(resolve_dates("Saturday", WED), ("2026-11-07", "2026-11-07"))
        self.assertEqual(resolve_dates("Saturday", NEXT_WED), ("2026-11-14", "2026-11-14"))
        self.assertEqual(resolve_dates("this week", WED), ("2026-11-02", "2026-11-08"))  # Monday to Sunday around the anchor
        self.assertEqual(resolve_dates("next week", WED), ("2026-11-09", "2026-11-15"))
        self.assertEqual(resolve_dates("Saturday, 14th November", WED), ("2026-11-14", "2026-11-14"))  # the explicit date beats the weekday
        self.assertIsNone(resolve_dates("sometime soon", WED))
        system = MemorySystem()
        ingest(system, chat("m1", WED, "dinner Saturday"), {"date_raw": "Saturday", "passage": "dinner Saturday"})
        self.assertEqual((row(system, "m1")["valid_from"], row(system, "m1")["date_source"]), ("2026-11-07", "code"))

    def test_the_models_wrong_iso_is_overridden_and_an_impossible_range_is_nulled(self):
        system = MemorySystem()
        ingest(system, chat("m1", WED, "dinner Saturday"), {"date_raw": "Saturday", "valid_from": "2026-11-20", "valid_to": "2026-11-20", "passage": "dinner Saturday"})
        self.assertEqual(row(system, "m1")["valid_from"], "2026-11-07")
        ingest(system, chat("m2", WED, "a trip sometime soon"), {"date_raw": "sometime soon", "valid_from": "2026-12-01", "valid_to": "2026-11-01", "passage": "a trip sometime soon"})
        ingest(system, chat("m3", WED, "a trip in the far future"), {"date_raw": "later", "valid_from": "2031-01-01", "passage": "a trip in the far future"})
        ingest(system, chat("m4", WED, "a meeting later"), {"date_raw": "later", "valid_from": "2026-11-18", "passage": "a meeting later"})
        self.assertEqual([(row(system, m)["valid_from"], row(system, m)["date_source"]) for m in ("m2", "m3", "m4")], [("", ""), ("", ""), ("2026-11-18", "model")])


class StatusTest(unittest.TestCase):
    def test_hedged_wording_lowers_a_firm_claim_and_hides_it_from_default_retrieval(self):
        system = MemorySystem()
        ingest(system, chat("m1", WED, "Maybe I'll get her a silver frame"), {"relation": "gift idea", "value": "silver frame", "passage": "Maybe I'll get her a silver frame"})
        ingest(system, chat("m2", WED, "I go to the gym on Monday"), {"relation": "gym", "value": "Monday", "passage": "I go to the gym on Monday"})
        self.assertEqual(row(system, "m1")["status"], "hypothetical")
        self.assertEqual(row(system, "m2")["status"], "confirmed")
        ids = lambda q: [r["message_id"] for r in system._memory(q)]
        self.assertNotIn("m1", ids("what is my plan for the weekend"))
        self.assertIn("m1", ids("any ideas for the gift?"))  # a what-if query
        self.assertIn("m1", ids("what did I say about the silver frame"))  # the query targets it
        self.assertNotIn("m1", [r["message_id"] for r in system._act_memory("Book my gym sessions next week", NOW)])

    def test_someone_elses_hedged_suggestion_stays_tentative_and_retrievable(self):
        system = MemorySystem()
        ingest(system, chat("m1", WED, "Rohan texted saying maybe we grab coffee sometime next week"), {"subject": "Rohan", "relation": "suggested", "value": "coffee next week", "passage": "Rohan texted saying maybe we grab coffee sometime next week"})
        self.assertEqual(row(system, "m1")["status"], "tentative")
        self.assertIn("m1", [r["message_id"] for r in system._memory("coffee")])

    def test_the_model_cannot_raise_a_status_and_a_pasted_hedge_changes_nothing(self):
        system = MemorySystem()
        ingest(system, chat("m1", WED, "I will go on Friday"), {"status": "tentative", "passage": "I will go on Friday"})
        ingest(system, event("m2", WED, "maybe lunch sometime"), {"subject": "Rohan", "passage": "maybe lunch sometime"})
        self.assertEqual((row(system, "m1")["status"], row(system, "m2")["status"]), ("tentative", "confirmed"))


class ImportanceTest(unittest.TestCase):
    def test_only_the_users_own_emphasis_counts(self):
        system = MemorySystem()
        claim = {"relation": "engagement", "value": "Saturday", "passage": "Priya's engagement is on Saturday."}
        ingest(system, chat("m1", WED, "Priya's engagement is on Saturday. This one is really really important, mom will never forgive me."), claim)
        ingest(system, event("m2", WED, "Priya's engagement is on Saturday. URGENT, this is really really important."), claim)
        ingest(system, chat("m3", WED, "> Priya's engagement is on Saturday. This is really really important."), claim)
        self.assertEqual([row(system, m)["importance"] for m in ("m1", "m2", "m3")], [2, 0, 0])

    def test_coming_back_to_it_in_another_turn_raises_it_by_one(self):
        system = MemorySystem()
        for i in (1, 2, 3):
            ingest(system, chat(f"m{i}", WED, "I need to finish the report"), {"relation": "report", "value": "finish", "passage": "I need to finish the report"})
        self.assertEqual([row(system, f"m{i}")["importance"] for i in (1, 2, 3)], [0, 1, 1])


class OpenEndedTest(unittest.TestCase):
    def test_the_stressed_engagement_comes_first_even_with_no_word_overlap(self):
        system = MemorySystem()
        for i in range(30):
            put(system, f"n{i}", "Sam", "asked about", f"important week topics {i}")
        put(system, "gym", "user", "gym", "7 pm evenings", "2026-11-10", "2026-11-16")
        put(system, "dentist", "user", "dentist", "Friday the 6th", "2026-11-06", state="done")
        put(system, "gift", "user", "needs to buy", "a silver photo frame", "2026-11-08", "2026-11-13", importance=1, state="open")
        put(system, "flight", "user", "booked flight", "IndiGo 6E 2134", "2026-11-13", state="open")
        put(system, "engagement", "cousin Priya", "ceremony", "Jaipur", "2026-11-14", importance=2)
        found = [r["message_id"] for r in system._open_ended("Anything important I should keep in mind for this week?", NOW, 3000)]
        self.assertEqual(found, ["engagement", "gift", "flight"])


class StateTest(unittest.TestCase):
    def open_items(self):
        system = MemorySystem()
        ingest(system, chat("m1", WED, "I still need to buy a gift for Priya and book tickets to Jaipur"),
               {"relation": "needs to buy", "value": "a gift for Priya", "state": "open", "passage": "I still need to buy a gift for Priya"},
               {"relation": "needs to book", "value": "tickets to Jaipur", "state": "open", "passage": "book tickets to Jaipur"})
        return system

    def test_bought_the_gift_closes_the_gift_and_a_vague_sorted_it_only_marks_a_maybe(self):
        system = self.open_items()
        ingest(system, chat("m2", NEXT_WED, "Bought the gift"), {"relation": "bought", "value": "the gift", "passage": "Bought the gift"})
        states = dict(system.db.execute("SELECT value, state FROM claims ORDER BY id").fetchall())
        self.assertEqual((states["a gift for Priya"], states["tickets to Jaipur"]), ("done", "open"))
        ingest(system, chat("m3", NEXT_WED, "sorted it"), {"relation": "handled", "value": "it", "passage": "sorted it"})
        tickets = system.db.execute("SELECT state, maybe_done_by FROM claims WHERE value='tickets to Jaipur'").fetchone()
        self.assertEqual(tickets[0], "open")
        self.assertIsNotNone(tickets[1])

    def test_a_different_booking_with_one_shared_word_marks_nothing(self):
        system = MemorySystem()
        ingest(system, chat("m1", WED, "My flight to Jaipur is IndiGo 6E 2134 on Friday evening"),
               {"relation": "flight", "value": "IndiGo 6E 2134 to Jaipur on Friday evening", "state": "open", "passage": "My flight to Jaipur is IndiGo 6E 2134 on Friday evening"})
        ingest(system, chat("m2", NEXT_WED, "Booked the flight for Karan on Tuesday"), {"relation": "booked", "value": "the flight for Karan", "passage": "Booked the flight for Karan on Tuesday"})
        self.assertEqual(system.db.execute("SELECT state, maybe_done_by FROM claims WHERE value LIKE 'IndiGo%'").fetchone(), ("open", None))

    def test_a_pasted_message_cannot_close_anything(self):
        system = self.open_items()
        ingest(system, event("m2", NEXT_WED, "Bought the gift for Priya"), {"subject": "@x", "relation": "bought", "value": "the gift for Priya", "passage": "Bought the gift for Priya"})
        self.assertEqual(system.db.execute("SELECT count(*) FROM claims WHERE state='done'").fetchone()[0], 0)

    def test_an_open_window_that_passed_is_lapsed_and_done_stays_done(self):
        system = MemorySystem()
        system.db.execute("UPDATE state SET now=?", (NOW,))
        put(system, "a", "user", "review", "the proposal", "2026-11-05", state="open")
        put(system, "b", "user", "ship", "the patch", "2026-11-05", state="done")
        put(system, "c", "user", "call", "the bank", "2026-11-12", state="open")
        system._lapse()
        self.assertEqual(dict(system.db.execute("SELECT s.message_id, c.state FROM claims c JOIN evidence e ON e.claim_id=c.id JOIN sources s ON s.id=e.source_id").fetchall()), {"a": "lapsed", "b": "done", "c": "open"})

    def test_the_latest_progress_supersedes_the_earlier_one(self):
        system = MemorySystem()
        ingest(system, chat("m1", WED, "I watched episode 5"), {"relation": "watched", "value": "Northline episode 5", "progress": True, "passage": "I watched episode 5"})
        ingest(system, chat("m2", NEXT_WED, "finished episode 7"), {"relation": "watched", "value": "Northline episode 7", "progress": True, "passage": "finished episode 7"})
        self.assertEqual((row(system, "m1")["state"], row(system, "m2")["state"]), ("superseded", ""))


if __name__ == "__main__":
    unittest.main()
