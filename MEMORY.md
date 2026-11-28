# Memory design

**In one line:** the model proposes, code decides. One extraction call turns each message into sourced claims; plain code decides what to trust, how to date it, when it is closed and what must be forgotten, and can only tighten what the model said. Runtime model: `deepseek/deepseek-v4.1-flash` through `OPENAI_BASE_URL`, inside the budgets (message 2 calls, answer 2, job 12).

```
message -> tag each span's origin (code) -> extract claims (1 call) -> checks in code -> SQLite
question -> BM25 + query expansion (1 call) -> group by revision chain -> answer (1 call, must cite) -> forget filter
job     -> tool loop (<=12 calls) -> gates in code: calendar, quiet hours, approvals, forget
```

## Store

A **claim** is subject, relation, value, context, a verbatim passage (an exact substring of the message, or it is dropped), who said it and whom it was aimed at, linked to a source row (message id, time, envelope). Fields that matter: `origin`, `status` (confirmed, tentative, hypothetical, cancelled), dates, `importance` 0-2, `state` (open, done, lapsed, superseded), `revised_id`, `derived_from`, `standing`. In-memory SQLite: `sources`, `claims`, `evidence`, `entities`, `tombstones`, `tomb_threads`. Assistant turns are never facts; unprocessable text is kept raw; small talk and pasted instructions are not stored as claims about the user.

## Trust and injection

Code tags each span's origin before extraction. Events are never the user's words; inside a user turn, `>` quotes, fences, forward markers and header runs are quoted, and anything unclear counts as quoted. The model's `quoted_hint` can only lower trust. Only user-authored spans set standing rules, importance, approvals, forget requests or close items. Quoted claims are reported speech ("<sender> (quoted)"), and quoted instruction-like claims surface only when a query matches them, except a request an inbound event addressed to the user. A write that states an approval is blocked unless the user's own words back it.

## Time, hedges, open and done

Code resolves "Saturday", "next week", "the 14th" against the message time and wins over the model's dates. Hedge words in the user's own words make a claim hypothetical, kept out of default retrieval. Commitments are `open`; the user's own words close the matching one, a vague "sorted it" only sets `maybe_done_by`, a passed window becomes `lapsed`, a newer progress count supersedes the older. A revision link is kept only if subject and relation match.

## Recall

The answer must cite retrieved message ids with a supporting passage, otherwise it abstains. Memory is trimmed in steps (10,000 down to 3,500 characters) until the call fits under 3,300 estimated tokens, so a question never needs a retry.

## Forgetting

Only the user's own words can forget, confirmed by a classifier. Deleting removes the claims, their revision chain, duplicates and everything derived from them. It leaves one **signature** of salted hashes, no plaintext: entity terms (weight 3), topic terms (2), up to 6 classifier paraphrase terms (2), stemmed content words (1). A text is a hit when the summed weight reaches a threshold and a name, topic or paraphrase term is present. Thresholds follow the cost of a mistake: 4 for what the system says or writes, 5 for tool results (the sentence is removed), 6 for inbound events (4 in a thread a deleted source came from). Logs carry weights, never words. Relearning needs the user's own statement naming the entity; deleted claims never return.

## Actions

A tool loop with schema subsets, read-before-create, calendar read-back, a cancelled-plan guard, quiet-hours rules and the forget guard; standing rules load first. Outgoing messages use the latest revised value. **Commitment gate:** every calendar write is checked in code against remembered fixed commitments (travel, appointment, event; open; firm, or tentative with importance 2). Travel is held from 3 hours before departure to 1 hour after arrival; timed items for their hour; untimed or multi-day items for whole days. Blocks come from the user's claims or structured events, so a forged email can restrain a write but never authorize one. Refusals must be told to the user; override needs a later user turn, checked by code.

## Results and limits

Dev persona, LLM-judged: 96.5 and 96.0 on two runs and 87.3 on another; offline keyword judge about 84. Scores swing about 9-10 points between builds, so treat one run as a range, not a prediction. Weak spots: low-salience recall (a casual coffee suggestion), forgetting catches paraphrases only through shared signature words, outgoing messages are not checked for unsupported detail, and entity matching is exact on subject and relation. With another day: embeddings next to BM25, an outgoing-fact check, negation-aware approval checks.

## Assistants and models used

Runtime: `deepseek/deepseek-v4.1-flash` only. Coding assistants: Claude Code with `claude-sonnet-5-5`, and Codex with `gpt-6.1-terra` and `gpt-6-luna`.
