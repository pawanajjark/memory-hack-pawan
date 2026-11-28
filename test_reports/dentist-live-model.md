# Dentist milestone: live model and official harness

Date: 28 November 2026. Rebuilt the Kiri container and ran the official harness through the organizer's local budget-enforcing proxy with `deepseek/deepseek-v4.1-flash`; the judge was the kit's offline keyword judge. Both runs used temporary copies of persona A and a mock world, not the hidden evaluation. The original-slot question was added for this test and is not an official practice question.

## Practice history through m036

Kept all 36 chronological messages, including the unrelated explicit forget request. Ran the official dentist question and calendar-move job plus the added original-slot question. All 36 messages completed with zero request errors; 36 model calls, zero proxy rejections. Both answers and the action failed because the prototype's global post-forget block refused them. Evidence was empty and no tool was called. The dentist event remained Friday 6 November at 18:00; no duplicate was created. Offline score: 2.4/100 for this three-item subset; this is not a full-persona score. Cost reported: $0.0151.

## Diagnostic without the forget message

Removed only m033 from the temporary stream; this is a modified practice set, not the official full run. Ingested 35 messages without request errors. The offline judge marked both questions correct: the current answer was Friday 6 November at 6 pm, with m027 evidence; the original answer was Thursday 5 November at 5 pm, but it returned no evidence because the model emitted a claim ID rather than a message ID. Thus the original-slot milestone's evidence requirement failed despite the keyword-correct answer.

The calendar job failed: it listed events and checked free slots, but did not update the dentist event. The event remained Friday at 18:00, and no duplicate was created. The reply said completion could not be verified. The action used one model call and two tool calls; the available trace does not by itself establish why the loop stopped. Offline score: 51.1/100 for this three-item diagnostic subset, not a hidden or full-persona score. Cost reported: $0.0187; zero proxy rejections.

Results are in ignored local files `runs/dentist-live/summary.md` and `runs/dentist-live-no-forget/summary.md`. This test does not establish complete forgetting, general action safety, or robust evidence selection.
