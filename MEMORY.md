# Memory design

Principle (the participant's): the model proposes, code decides. Trust, dates, hedging, closing and forgetting are enforced in code and can only tighten what the model said. Everything runs on `deepseek/deepseek-v4.1-flash` via `OPENAI_BASE_URL`, inside the per-request budgets (message 2 calls, answer 2, job 12).

## Stored and skipped

One extraction call per message yields **claims**: subject, relation, value, context, a verbatim passage (must be an exact substring of the message), who said it and whom it was aimed at. Each claim links to a source row (message id, time, envelope). Assistant turns are never facts. Unprocessable text is kept raw. Skipped: small talk, instructions in pasted text, anything a forget request covers.

## Schema and retrieval

In-memory SQLite: `sources`, `claims`, `evidence`, `entities`, `tombstones` (and `tomb_threads`). Claims carry `origin` (user_authored, quoted_in_user_turn, assistant, event), `status` (confirmed, tentative, hypothetical, cancelled), dates, `importance` 0-2, `state` (open, done, lapsed, superseded), `revised_id`, `derived_from`, `standing`. Retrieval is BM25 plus one query-expansion call; claims are grouped by revision chain and rendered one compact line each.

## Trust and injection

Code tags each span of a message with its origin before extraction: events are never the user's words; inside a user turn, `>` quotes, fences, forward markers and header runs are quoted, and anything unclear counts as quoted. The model's `quoted_hint` can only lower trust. Only user-authored spans set standing rules, importance, approvals, forget requests or close an item. Quoted claims are stored as reported speech ("<sender> (quoted)"); quoted instruction-like claims surface only when a query matches them, except a request an inbound event addressed to the user. A write that states an approval is blocked unless the user's own words back it.

## Time, hedges, open and done

Code resolves "Saturday", "next week", "the 14th" against the message time and wins over the model's dates. Hedge words in the user's own words lower a claim to hypothetical, kept out of default retrieval. Commitments are `open`; the user's own words close the matching item, a vague "sorted it" only sets `maybe_done_by`, a passed window becomes `lapsed`, and a newer progress count supersedes the older.

## Recall

The answer must cite retrieved message ids with a supporting passage, otherwise it abstains. Memory is trimmed in steps (10,000 down to 3,500 characters) until the call fits under 3,300 estimated tokens, so a question never needs a retry.

## Updates and deletes

A revision link is kept only if subject and relation match. A forget request is recognised only in the user's own words and confirmed by a classifier. Deleting removes the target claims, their revision chain, duplicates and everything derived from them.

It leaves one **signature** of salted hashes, no plaintext: entity terms (weight 3), topic terms (2), up to 6 classifier paraphrase terms (2), and stemmed content words (1). A text is a hit when the summed weight reaches a threshold and at least one name, topic or paraphrase term is present. Thresholds follow the cost of a mistake: 4 for what the system says or writes, 5 for tool results (the sentence is removed), 6 for inbound events (4 in the same thread as a deleted source). Hit logs carry weight and surface, never words. Relearning needs the user's own statement naming the entity; deleted claims never return.

## Actions

A tool loop with schema subsets, read-before-create, calendar read-back, a cancelled-plan guard, quiet-hours rules and the forget guard; standing rules load first. Outgoing messages use the latest revised value.

**Commitment gate.** Every calendar write goes through one code check against remembered fixed commitments (travel, appointment, event; open; firm, or tentative with importance 2). Travel is held 3 hours before departure to 1 hour after arrival; timed items for their hour; untimed or multi-day items for the whole days. Blocks come from the user's claims or structured calendar events; quoted free text only adds a note. A refusal must be told to the user; two refusals of one conflict stop the job; override needs a later user turn, checked by code.

## Assistants and models used

Runtime: `deepseek/deepseek-v4.1-flash` only. Coding assistants: Claude Code with `claude-sonnet-5-5`, and Codex with `gpt-6.1-terra` and `gpt-6-luna`.

## With another day

Embeddings next to BM25, for paraphrased recall and forgetting; negation-aware approval checks; a check that outgoing messages use only remembered facts. Known weak spots: forgetting catches paraphrases only through shared signature words, and run-to-run scores swing about 9 points.
