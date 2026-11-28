# Revision, retrieval and targeted deletion regression

Date: 28 November 2026. Command: `python3 -m unittest discover -s tests -v`. Result: **8 tests passed**.

The new mocked test checks that retrieval includes both sides of an appointment revision, a revision chain is not split by the retrieval character limit, and a proposed revision of an unrelated subject is stored without that link and marked disputed. Existing mocked tests cover deletion of an exact duplicate and revision history, preservation of an unrelated claim, the reminder phrase, and ignoring a model-only deletion flag from an inbound event. The dentist test uses the actual kit mock-world HTTP server with scripted model responses.

Grouping uses only stored revision links, and the application check compares subject and relationship strings; this cannot establish semantic identity or complete retrieval of constraints. Deletion still cannot guarantee removal of every semantic duplicate or derivative. Uncertain app tool calls remain blocked after a forget request.

## Live practice run

The official harness ran the full persona A through the real model and local budget proxy: 43 messages, 20 questions and 8 actions, with 0 request errors and 0 proxy rejections. The offline judge scored 52.9/100: 17 questions correct, 2 partial, 1 wrong, and 0 actions correct. The previous run scored 54.9; model variability and the approximate judge prevent attributing the difference solely to this change. All action tool calls remain conservatively blocked after forgetting. Cost $0.0368. Details: `runs/revision-retrieval/summary.md`.
