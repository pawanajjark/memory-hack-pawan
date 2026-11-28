# Prototype unit and Docker checks

Date: 28 November 2026, after the initial `memory.py` implementation.

`python3 -m unittest discover -s tests -v` passed **1 test** using mocked model responses. The test exercises a dentist reschedule, source evidence, a targeted forget, post-forget answer/action blocking and reset. It does not validate live model extraction or actual tool behavior.

The Kiri Docker image rebuilt and the container started; `/health` returned `{"ok": true}`. The live submission checker reported two failures: missing `prompt_history/` session export and HTTP 500 during the live check. The configured runtime key had previously returned HTTP 401; no successful end-to-end model call was established, so the HTTP 500 should not be treated as fully diagnosed by this report.

No real-model practice harness score was obtained for the prototype. The focused test is not evidence that forgetting is complete or that action safeguards are reliable.
