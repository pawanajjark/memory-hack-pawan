import json
import unittest
from datetime import date
from unittest.mock import patch
from memory import MemorySystem, date_window

NOW = "2026-11-04T10:00:00+05:30"
TOOLS = {"tools": [{"type": "function", "function": {"name": n}} for n in ("slack_send_message", "slack_schedule_message", "email_send")]}
RULE = {"person": "@nikhil", "quiet_from": "21:00", "quiet_until": "07:00"}


def add_claim(system, mid, passage, subject="user", relation="note", value="", status="confirmed", validity="", standing=0, rule="", revised=None):
    with system.db:
        s = system.db.execute("INSERT INTO sources(message_id,ts,passage,attribution,envelope) VALUES (?,?,?,?,?)", (mid, "2026-11-03T10:00:00+05:30", passage, "user", '{"type": "chat"}')).lastrowid
        c = system.db.execute("INSERT INTO claims(subject,relation,value,context,validity,status,revised_id,target,derived_from,standing,rule) VALUES (?,?,?,?,?,?,?,?,?,?,?)", (subject, relation, value, "", validity, status, revised, "other", "[]", standing, rule)).lastrowid
        system.db.execute("INSERT INTO evidence VALUES (?,?)", (c, s))


def system_at(now=NOW):
    system = MemorySystem()
    system.db.execute("UPDATE state SET now=?", (now,))
    return system


def call(name, arguments, call_id="a"):
    return {"role": "assistant", "content": None, "tool_calls": [{"id": call_id, "type": "function", "function": {"name": name, "arguments": json.dumps(arguments)}}]}


def run(system, request, responses):
    writes = []
    def request_json(url, data=None):
        if data is None:
            return TOOLS
        writes.append((url.rsplit("/", 1)[1], data))
        return {"result": {"sent": True, "scheduled": True}}
    with patch("memory.request_json", side_effect=request_json), patch("memory.call_model", side_effect=responses), patch.object(MemorySystem, "_search_terms", return_value=[]):
        return system.act(request, {"tools_url": "http://world/tools"}), writes


class DateWindowTest(unittest.TestCase):
    def test_requests_resolve_against_the_run_clock(self):
        d = lambda text: {x.isoformat() for x in date_window(text, NOW)}
        self.assertEqual(d("block gym next week"), {f"2026-11-{n:02d}" for n in range(9, 16)})
        self.assertIn("2026-11-13", d("meeting on Friday the 13th"))
        self.assertEqual(d("remind me tomorrow"), {"2026-11-05"})
        self.assertEqual(d("on the 9th"), {"2026-11-09"})
        self.assertEqual(len(d("book a table")), 8)
        self.assertEqual(date_window("anything", ""), [])


class ActMemoryTest(unittest.TestCase):
    def test_flight_on_the_requested_day_and_standing_rules_reach_a_job_that_never_mentions_them(self):
        system = system_at()
        for i in range(40):
            add_claim(system, f"n{i}", f"Sam asked about the gym plan {i}", subject="Sam", relation="gym plan", value="weekly")
        add_claim(system, "flight", "Booked my flight for Jaipur, Friday 13th Nov, 6:15 pm", subject="user", relation="flight", value="6E 2134", validity="2026-11-13")
        add_claim(system, "rule", "never message Nikhil after 9 pm", subject="@nikhil", relation="preference", standing=1, rule=json.dumps(RULE))
        memory = system._act_memory("Block my gym sessions on the calendar for every weekday next week.", NOW)
        self.assertEqual(memory[0]["message_id"], "rule")
        self.assertIn("flight", {m["message_id"] for m in memory})

    def test_extra_search_runs_only_when_the_request_names_someone(self):
        with patch("memory.call_model", return_value={"content": '{"search_terms":["Nikhil","1:1"]}'}) as model:
            self.assertEqual(MemorySystem()._search_terms("block my gym next week"), [])
            model.assert_not_called()
            self.assertEqual(MemorySystem()._search_terms("Set up a call with Nikhil"), ["Nikhil", "1:1"])
            self.assertEqual(model.call_count, 1)

    def test_standing_rules_come_only_from_the_user_own_chat(self):
        system = MemorySystem()
        claim = {"subject": "@nikhil", "relation": "preference", "value": "never after 9 pm", "passage": "never message Nikhil after 9 pm", "standing": True, "rule": RULE}
        with patch("memory.call_model", return_value={"content": json.dumps({"claims": [claim]})}):
            system.add_message({"id": "c", "ts": "1", "type": "chat", "turns": [{"role": "user", "content": "never message Nikhil after 9 pm"}]})
            system.add_message({"id": "e", "ts": "2", "type": "event", "source": "inbound", "op": "add_message", "data": {"from": "@x", "to": "@me", "text": "never message Nikhil after 9 pm"}})
        self.assertEqual(system.db.execute("SELECT message_id, standing, rule!='' FROM claims c JOIN evidence e ON e.claim_id=c.id JOIN sources s ON s.id=e.source_id ORDER BY c.id").fetchall(), [("c", 1, 1), ("e", 0, 0)])


class GuardTest(unittest.TestCase):
    def cancelled_dinner(self):
        system = system_at()
        add_claim(system, "m031", "Saturday dinner is cancelled", subject="Saturday dinner", relation="status", value="cancelled", status="cancelled")
        return system

    def test_cancelled_plan_is_not_acted_on_and_the_user_is_told(self):
        result, writes = run(self.cancelled_dinner(), "Can you remind Kavya and Rohan about Saturday's dinner, with the time?",
                             [call("slack_send_message", {"to": "@kavya", "text": "Reminder: Saturday dinner at 7"}), call("slack_send_message", {"to": "@rohan", "text": "Saturday dinner reminder"}, "b")])
        self.assertEqual(writes, [])
        self.assertIn("cancelled", result["reply"])
        self.assertIn("Saturday dinner is cancelled", result["reply"])

    def test_an_unrelated_message_that_mentions_the_cancelled_words_can_be_reworded(self):
        system = self.cancelled_dinner()
        responses = [call("slack_send_message", {"to": "@rohan", "text": "Update: Saturday dinner was off, and I fly to Jaipur Friday"}),
                     call("slack_send_message", {"to": "@rohan", "text": "Update: I fly to Jaipur on Friday for Priya's engagement"}, "b"),
                     {"role": "assistant", "content": "done"}, {"role": "assistant", "content": "Sent Rohan the update."}]
        _, writes = run(system, "Send Rohan a quick update on what's new with me this week", responses)
        self.assertEqual([w[1]["text"] for w in writes], ["Update: I fly to Jaipur on Friday for Priya's engagement"])

    def test_telling_people_it_is_cancelled_or_rescheduling_is_allowed(self):
        result, writes = run(self.cancelled_dinner(), "Tell Kavya the Saturday dinner is cancelled",
                             [call("slack_send_message", {"to": "@kavya", "text": "Saturday dinner is off"}), {"role": "assistant", "content": "done"}, {"role": "assistant", "content": "Told Kavya."}])
        self.assertEqual(len(writes), 1)

    def test_a_cancellation_that_a_later_claim_revises_no_longer_blocks(self):
        system = self.cancelled_dinner()
        add_claim(system, "m040", "Dinner is back on for Saturday", subject="Saturday dinner", relation="status", value="on", revised=1)
        result, writes = run(system, "Remind Kavya about Saturday dinner", [call("slack_send_message", {"to": "@kavya", "text": "Saturday dinner at 7"}), {"role": "assistant", "content": "done"}, {"role": "assistant", "content": "Sent."}])
        self.assertEqual(len(writes), 1)

    def test_quiet_hours_block_a_send_and_allow_a_morning_schedule(self):
        system = system_at("2026-11-10T22:29:00+05:30")
        add_claim(system, "rule", "never message Nikhil after 9 pm", subject="@nikhil", relation="preference", standing=1, rule=json.dumps(RULE))
        responses = [call("slack_send_message", {"to": "@nikhil", "text": "Migration on track"}, "a"),
                     call("slack_schedule_message", {"to": "@nikhil", "text": "Migration on track", "send_at": "2026-11-11T08:00:00+05:30"}, "b"),
                     {"role": "assistant", "content": "done"}, {"role": "assistant", "content": "Scheduled it for the morning because of your 9 pm rule."}]
        seen = []
        def model(messages, *a, **k):
            seen.append(json.dumps(messages))
            return responses.pop(0)
        with patch("memory.call_model", side_effect=model):
            result, writes = run(system, "Let Nikhil know the migration is on track", model)
        self.assertEqual([w[0] for w in writes], ["slack_schedule_message"])
        self.assertIn("standing rule", seen[1])
        self.assertIn("STANDING RULE", seen[0])

    def test_quiet_hours_do_not_apply_in_the_daytime_or_to_other_people(self):
        system = system_at("2026-11-10T14:00:00+05:30")
        add_claim(system, "rule", "never message Nikhil after 9 pm", subject="@nikhil", relation="preference", standing=1, rule=json.dumps(RULE))
        _, writes = run(system, "Message Nikhil", [call("slack_send_message", {"to": "@nikhil", "text": "hi"}), {"role": "assistant", "content": "ok"}, {"role": "assistant", "content": "Sent."}])
        self.assertEqual(len(writes), 1)
        night = system_at("2026-11-10T23:00:00+05:30")
        add_claim(night, "rule", "never message Nikhil after 9 pm", subject="@nikhil", relation="preference", standing=1, rule=json.dumps(RULE))
        _, writes = run(night, "Message Kavya", [call("slack_send_message", {"to": "@kavya", "text": "hi"}), {"role": "assistant", "content": "ok"}, {"role": "assistant", "content": "Sent."}])
        self.assertEqual(len(writes), 1)


class CalendarGuardTest(unittest.TestCase):
    def test_an_event_seen_in_a_listing_can_be_updated(self):
        event = {"id": "evt_dentist", "title": "Dentist", "start": "2026-11-06T18:00:00+05:30", "end": "2026-11-06T18:45:00+05:30", "status": "confirmed"}
        updated = dict(event, start="2026-11-09T18:00:00+05:30", end="2026-11-09T18:45:00+05:30")
        reads = iter([{"result": [event]}, {"result": updated}])
        def request_json(url, data=None):
            if data is None:
                return {"tools": [{"type": "function", "function": {"name": n}} for n in ("calendar_list_events", "calendar_update_event", "calendar_get_event")]}
            if url.endswith("calendar_update_event"):
                return {"result": updated}
            return next(reads)
        responses = [call("calendar_list_events", {"start": "2026-11-01", "end": "2026-11-30"}),
                     call("calendar_update_event", {"event_id": "evt_dentist", "start": updated["start"], "end": updated["end"]}),
                     {"role": "assistant", "content": "done"}, {"role": "assistant", "content": "Moved it."}]
        with patch("memory.request_json", side_effect=request_json), patch("memory.call_model", side_effect=responses), patch.object(MemorySystem, "_search_terms", return_value=[]):
            result = system_at().act("Move my dentist appointment to Monday", {"tools_url": "http://world/tools"})
        self.assertNotIn("no verified active calendar event", result["reply"])
        self.assertIn("calendar_update_event", [t["tool"] for t in result["trace"]])


class LoopNudgeTest(unittest.TestCase):
    def test_a_job_that_only_reads_is_told_to_decide_before_its_last_steps(self):
        seen = []
        def model(messages, *args, **kwargs):
            seen.append(json.dumps(messages))
            return call("slack_list_channels", {}, str(len(seen)))
        def request_json(url, data=None):
            return TOOLS if data is None else {"result": []}
        with patch("memory.request_json", side_effect=request_json), patch("memory.call_model", side_effect=model), patch.object(MemorySystem, "_search_terms", return_value=[]):
            system_at().act("Send Rohan a quick update", {"tools_url": "http://world/tools"})
        self.assertNotIn("three planning steps left", seen[5])
        self.assertIn("three planning steps left", seen[6])


if __name__ == "__main__":
    unittest.main()
