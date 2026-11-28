# Live practice run after focused architecture fixes

Date: 28 November 2026. Full persona A run through the local budget proxy with `deepseek/deepseek-v4.1-flash` and the offline keyword judge (`runs/real-llm-20261128`, git-ignored). It used the code in the focused-architecture-fixes checkpoint. This supersedes the "no live check" statement in `focused-architecture-fixes.md`.

**Score 49.7/100** (questions 70.0, actions 19.2), against 52.9 for `revision-retrieval` and 54.9 for `devloop-revision`. 43 messages, 20 questions, 8 jobs; 0 request errors, 0 proxy rejections; cost $0.0396. Questions: 15 correct, 2 partial, 3 wrong. Actions: 1 correct, 7 wrong. Average grounding 1.25 (earlier runs about 1.6 to 1.75).

Compared with `devloop-revision`: a-q01 (importance recall) and a-q12 (gym skipped Tuesday) went from correct to wrong, a-q21 (work request) from partial to wrong, and a-q06 (allergy) from correct to partial: Kavya's allergy was attributed to the user. a-q02 (coffee) remains partial. Evidence per answer fell from about 5 to 13 passages to 1 to 3.

Seven of eight jobs still fail because the global post-forget tool block (m033) refuses every app call. The one correct job is the cancellation.

The cause of the question drop is not isolated. Candidates are query expansion adding generic terms to lexical ranking, passage-level evidence narrowing, and strict citation validation turning answers into abstentions. This is one run on an approximate judge, with earlier runs varying by about 3 points. Toggle each change separately against the harness before attributing it.
