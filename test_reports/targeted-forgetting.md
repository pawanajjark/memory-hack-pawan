# Targeted forgetting and action-loop runs

Date: 28 November 2026. These tests use the participant's AI-assisted design and Codex implementation; the offline judge is approximate. Earlier run directories were preserved.

## Mocked regressions

`python3 -m unittest discover -s tests -v`: 7 tests passed. Cases include current and original dentist evidence, calendar update and inspection guard, preserving an unrelated claim after a targeted forget, ignoring an inbound model-only deletion flag, the phrase “Don't forget to remind me”, exact duplicate and revision-chain deletion, and advancing the clock when extraction fails. The dentist integration test uses actual HTTP servers and a mock world with scripted model output. The tests do not establish complete forgetting or injection safety.

## Full practice, first targeted version

`runs/devloop-targeted`: real runtime model through the official local gateway, official harness and offline judge. 43 messages, 20 questions, 8 jobs; 0 request errors and 0 proxy rejections. Score 55.4/100: 19 answers correct, 1 partial, 0 actions correct. All action tools were blocked after the forget request because their potential to expose forgotten content could not be ruled out. Cost $0.0418.

## Full practice after loop and duplicate changes

`runs/devloop-revision`: same full practice configuration after removing the action loop's 23,000-character early stop and adding exact duplicate deletion. 43 messages, 20 questions, 8 jobs; 0 request errors and 0 proxy rejections. Score 54.9/100: 19 answers correct, 1 partial, 0 actions correct. The direct forget probe returned “I don't know.” The conservative post-forget tool restriction prevented the eight actions. Cost $0.0433. The baseline `runs/devloop` scored 4.2/100; results may vary with model output and the judge is not the final judge.

## Dentist diagnostic without the unrelated forget request

`runs/dentist-targeted-loop`: modified temporary practice stream with m033 omitted, two dentist questions (one added for the diagnostic) and one calendar job. The previous 23,000-character early stop had been removed; this run preceded the exact-duplicate deletion change. The offline judge marked both answers correct and the action correct; world checks confirmed an update to the existing event without a duplicate. Four tool calls included a pre-update and post-update event read. Score 90.8/100 for this three-item modified subset; cost $0.0183. This is not a full practice or hidden-test score and does not exercise post-forget actions.

## Remaining risks

The deletion classifier uses a bounded candidate set and model-selected IDs. Exact duplicates and explicit revision links are covered in a mocked regression, but semantic duplicates, arbitrary derivatives and all phrasings are not. If no target can be identified, processing fails; information can remain in memory. App access is conservatively over-blocked after forgetting, and safety, tool timeouts, action partial failures, long messages and injection resistance are not comprehensively validated. Do not claim complete forgetting.

## Submission checker

The first live checker attempt immediately after the harness failed with HTTP 500 because the proxy still had the harness's last budget window active and returned 429. After opening a fresh unrestricted local proxy window, the checker successfully received the expected locker answer and handled the intentionally unreachable action world. It reported one remaining failure: no coding-session export in `prompt_history/`. This check resets the service and adds its own sample messages; it does not evaluate full memory behavior.
