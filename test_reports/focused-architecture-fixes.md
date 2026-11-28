# Focused architecture fixes

Date: 28 November 2026.

## Mocked tests

`python3 -m unittest discover -s tests -v`: 18 tests passed. New regressions cover canonical answer citations and the observed `source` alias, conflicting and malformed references, claims cited without retrieved evidence, selection of only the supporting passage from a multi-claim message, direct/group/announcement attribution, blocked action reporting without an app read, preservation of a verified read when a later tool call fails, and refusal to claim a write succeeded without a verified result or tool call. A scripted low-salience replay confirmed the coffee passage was stored but fell outside the current lexical top set; a query-expansion response brought the existing passage back into retrieval. The dentist integration remains a mock-model test against the real local HTTP mock world.

These checks do not identify the exact stage of the historical live coffee miss. The stored run artifacts have a truncated prompt preview and no persisted extraction or SQLite snapshots. The focused replay isolates a retrieval failure mode, but it does not prove that retrieval caused that earlier run's answer.

## Live checks

No focused live-model check or official practice harness run was made. `OPENAI_BASE_URL` was not configured in the shell or project `.env` (an API key was present but unused); port 8787 (the local budget proxy) and port 8800 (the mock world) were not listening. The existing running service on port 8000 was not used because it predates these changes. Consequently there is no comparable score or live regression measurement against `runs/revision-retrieval` (52.9 overall, 17 correct answers, 2 partial, 1 wrong, 0 successful actions).

The approximate offline judge is not evidence of complete correctness, complete forgetting, injection safety, or action safety.
