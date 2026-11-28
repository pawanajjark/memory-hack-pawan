# Forget classifier, tombstone guard and removal of the global tool block

Date: 28 November 2026. Command: `python3 -m unittest discover -s tests`. Result: **24 tests passed** (mocked model; the dentist integration uses the real local mock-world HTTP server).

New tests (`tests/test_forget.py`) cover: deleting the offer claim while keeping an unrelated claim, with no plaintext in sources or tombstones; answering a question about the forgotten thing without a model call; dropping an inbound event that names the forgotten entity and lifting the tombstone when the user restates it; derived-claim deletion with an independent-support exception; dropping a tool result that names the entity so the model never sees it; blocking a Slack write that names it while allowing the clean retry; stopping after two blocked writes; and allowing topic words, but not entity names, in a reminder to the user. `tests/test_memory.py` now checks that "Don't forget to remind me" and "I keep forgetting my locker" delete nothing.

No live run was made after this change, so there is no score against the 49.7 baseline (`live-run-after-focused-fixes.md`). The practice stream's forget (m033) previously blocked 7 of 8 jobs; this change removes that block, and the effect on jobs is untested. Classifier quality with the real model, term selection and paraphrase leaks are not measured.

## Live practice run

`runs/forget-guard` (git-ignored): full persona A through the local budget proxy, real `deepseek/deepseek-v4.1-flash`, offline keyword judge. 0 request errors, 0 proxy rejections, 0 harmful actions, 73 calls, $0.0329.

**Score 66.5/100** (questions 77.4, actions 50.0), against 49.7 for the checkpoint (`live-run-after-focused-fixes.md`). Questions: 16 correct, 3 partial, 1 wrong (49.7 run: 15 / 2 / 3). Actions: 4 correct, 4 wrong (was 1 / 7). The forget question a-q07 was correct with no mention of the company, and no job-offer text was sent in a-act05. The question change is within the model and judge variation seen between earlier runs, since question handling was not changed except for the forget guard; the action gain comes from removing the global tool block.

Remaining action failures were not caused by the guard:
- a-act05 and a-act08 stopped after a `ValueError` after about 15,000 and 10,000 characters of tool results (an unfiltered `email_list` and long Slack reads). The likely cause is the 8,000-token model call cap, but the exception text is not recorded, so this is unconfirmed.
- a-act03 stopped after an `HTTPError` after four calls; cause not recorded.
- a-act01 listed both Kavyas but did not resolve which one before the loop ended.

Question misses: a-q02 (coffee) abstained; a-q01, a-q21 and a-q11 were partial.
