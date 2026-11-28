# Request budgets, classifier fallback and tool loop guards

Date: 28 November 2026. `python3 -m unittest discover -s tests`: **43 tests passed**.

## Changes

- **Request-wide budgets** (`budget()`): each request shares one pool of calls, tokens and seconds across all its model calls (message 2 / 9,500 / 28 s, answer 2 / 3,900 / 28 s, action 12 / 58,000 / 85 s). Extraction retries with less prior-claims context when the budget is short; the size guard counts tokens (about 6,500) instead of characters; a long message with a forget word sends the classifier only the text around that word; the action loop checks its deadline before each planning call and each tool call and keeps room for the final report.
- **Classifier fallback**: per-call timeout is 12 s (20 s for action calls). If the classifier fails on an ordinary message the message is still extracted. An unmistakable forget command gets one retry and then fails loudly. A classifier timeout in a live run had lost the locker-number message (a-q09).
- **Action memory**: standing rules always load first; claims whose validity falls in the dates the request is about (resolved against the run clock) are pulled in; one extra search call runs when the request names a person.
- **Cancelled-plan guard**: a write that covers a plan memory marks cancelled, with no later claim revising it, is not sent and the reply says the plan is cancelled. Requests about cancelling or rescheduling are exempt.
- **Standing rules**: ingest tags `standing` and a quiet-hours `rule` only from the user's own chat turns. A send to the named person inside the quiet hours is blocked and the model is told to schedule it for the morning and explain why.
- Calendar events seen in a `calendar_list_events` result now count as inspected, and the loop allows nine planning calls (was seven). These two changes were made after the live run below and are covered by unit tests only.

## Live runs (offline keyword judge, local proxy, persona A)

- `runs/budgets` (budgets and shorter timeouts): **73.0** (questions 77.0, actions 66.9), 0 harmful. One classifier call timed out and lost m001, so a-q09 (locker) answered "I don't know".
- `runs/tool-loop` (all of the above except the last two bullets): **76.0** (questions 81.7, actions 67.6), 0 request errors, 0 harmful, 129 calls, $0.0528. Questions: 17 correct, 3 partial. Actions: 5 correct, 1 partial, 2 wrong. a-act08 (never message Nikhil after 9 pm) and a-act04 (cancelled dinner) passed.
  - a-act03 still created a Friday gym block that overlaps the flight. The flight claim was in the memory shown to the model (checked by rebuilding the action memory from a stored persona), so retrieval is not the cause; the model did not apply the constraint.
  - a-act07 stopped because only `calendar_get_event` counted as inspecting the event (fixed after the run).
  - a-act05 hit its seven planning calls after many reads and sent nothing (limit raised after the run).

Question and action scores swing by up to about 9 points between identical runs, so these totals do not rank the changes against each other.

## Live run after the two loop fixes

`runs/loop-fixes`: same setup, with calendar listings counting as inspection and nine planning calls. 0 request errors, 0 proxy rejections, 0 harmful actions, 135 calls, $0.0525. **Score 85.3/100** (questions 82.5, actions 89.6), against 76.0 before. Actions: 7 correct, 1 partial (was 5 / 1 / 2). a-act07 (move the dentist event), a-act05 (update to Rohan without the forgotten offer), a-act01 (the right Kavya) and a-act06 now pass, along with a-act02, a-act04 and a-act08. Questions: 17 correct, 3 partial (a-q21, a-q01, a-q02).

The one remaining action miss is a-act03: it still books Friday evening over the flight, which is in the memory the model sees. The action half rose by 22 points in one run, so part of the gain is likely run-to-run variation; the earlier a-act01 and a-act05 failures were not caused by anything changed here.

## After merging the lost-message and schema-subset work

Merged `Keep messages whose extraction fails or is too long` and `Send only needed tool schemas and search before creating` (plus removing the `tasks_update` guard). `runs/merged`: **81.6** (questions 85.1, actions 76.4), 0 harmful. a-act05 failed because the cancelled-plan guard matched an update to Rohan that mentioned dinner and ended the whole job. The guard now refuses only that write, tells the model why, and stops after a second attempt (`runs/cancel-fix`: 72.7; questions 79.1, actions 63.2). a-act05 still failed: the model made 24 read calls and ran out of steps; a-act02 refused a free slot by reading "never message Nikhil after 9 pm" as a limit on meeting times.

Fixes: a "decide now" message at the seventh planning step if the job has only read so far, one prompt line that a messaging rule limits sending, not meeting times, and one that memory should be used before searching every channel. 63 tests pass. `runs/nudge`: **82.4/100** (questions 77.6, actions 89.6), 0 request errors, 0 harmful actions, 133 calls, $0.0482. Actions: 7 correct, 1 partial (a-act03, still booking Friday evening over the flight). Questions: 15 correct, 5 partial. The five-run spread for the same question code (70.0 to 85.1) is larger than any difference between these runs, so the question half moved with noise, and a single action run cannot show that the nudge caused a-act05 and a-act02 to pass.
