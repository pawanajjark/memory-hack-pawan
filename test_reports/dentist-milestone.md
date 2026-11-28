# Dentist appointment milestone

Date: 28 November 2026. Command: `python3 -m unittest discover -s tests -v`.

Result: **3 tests passed**. The new milestone tests use the actual starter HTTP server and the organizer's mock-world HTTP server with the practice persona, but script the model responses. They check that:

- Ingested original and rescheduled claims can be returned with their respective source passages for current and original-slot questions.
- A scripted model reads the existing dentist event, updates it to Monday at 6 pm, and the application reads it again to verify changed fields. The world-state check confirms the existing event changed and the event count did not increase.
- A direct calendar update without a preceding event read is blocked.
- The pre-existing mocked forget/reset test still passes.

The model output is mocked, including extraction, answer selection and tool choice. Therefore the test verifies HTTP wiring, evidence mapping, calendar guards and mock-world state; it does not prove the real model will choose correct answers or identify the correct event. A successful event read is not sufficient by itself to prove semantic identity or prevent every ambiguous-target failure.

A live-model harness run remains unavailable because the configured runtime key previously returned HTTP 401. Forgetting, broader action safeguards, handling unverified writes and trust boundaries remain unresolved.
