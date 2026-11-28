# Memory design

Design principle (the participant's): the model proposes, code decides. Trust, dates, hedging, closing and forgetting are enforced in code and can only tighten what the model said, never loosen it. Everything runs on `deepseek/deepseek-v4.1-flash` through `OPENAI_BASE_URL`, in the per-request budgets (message 2 calls, answer 2 calls, job 12 calls).

## What is stored, what is skipped

One extraction call per message turns it into **claims**: subject, relation, value, context, a verbatim passage, who said it, and whom it was aimed at. A claim is kept only if its passage is an exact substring of the incoming message, and every claim links to a source row (message id, time, envelope). Assistant turns are never kept as facts. Unprocessable or over-long text is kept as raw records rather than lost. Skipped: small talk with no claim, instructions in pasted text (see below), and anything a forget request covers.

## Schema and index

In-memory SQLite: `sources`, `claims`, `evidence`, `tombstones`. Claims carry `origin` (user_authored, quoted_in_user_turn, assistant, event), `kind` (quoted or not), `status` (confirmed, tentative, hypothetical, cancelled...), dates (`date_raw`, `valid_from`, `valid_to`, `date_source`), `importance` 0-2, `state` (open, done, lapsed, superseded), `maybe_done_by`, `revised_id`, `derived_from`, and a `standing` rule. Retrieval is BM25 over claim fields plus a one-call query expansion, with claims grouped by revision chain and rendered as one compact line each.

## Trust and injection

Code tags every span of a message with its origin before extraction: events are never the user's words; inside a user turn, `>` quotes, fenced blocks, forward markers and `From:/Sent:` header runs are quoted, and anything unclear counts as quoted. Each claim's origin is that of the span holding its passage, and the model's `quoted_hint` can only lower trust. Only user-authored spans can set standing rules, importance, approvals, forget requests or close an item. Quoted claims are stored as reported speech: a `user` subject is rewritten to "<sender> (quoted)", and quoted instruction-like claims surface only when a query matches them. A write that states an approval is blocked unless the request or a user-authored claim backs it.

## Time, hedges, importance, open and done

Code resolves "Saturday", "this/next week", "tomorrow", "the 14th" and month names against the message time (a bare weekday is its next occurrence); code wins over the model's ISO dates, which are used only for phrases code cannot parse and dropped if impossible. Hedge words in the user's own words ("maybe", "thinking of", "considering") lower a claim to hypothetical, and hypotheticals stay out of default retrieval. Importance is 2 for the user's own emphasis, +1 for coming back to it. Commitments are `open`; the user's own words ("bought the gift") close the matching item, a vague "sorted it" only marks `maybe_done_by`, a passed window becomes `lapsed`, and a newer progress count supersedes the older. "Anything important this week" questions take open items in the window and every live importance-2 item first.

## Recall

The answer call must cite message ids that were retrieved and must have a supporting passage, otherwise it abstains ("I don't know"). Memory is trimmed to fit the 3,400-token call cap before the call, so a question never needs a retry.

## Updates and deletes

A model-proposed revision link is kept only if subject and relation match. A forget request is recognised only in the user's own words and confirmed by a small classifier. Deleting removes the target claims, their revision chain, exact duplicates and everything derived from them unless supported by a different message.

It leaves one **signature** of salted hashes, no plaintext: entity terms (weight 3, taken from the deleted text), topic terms (2), up to 6 paraphrase terms the classifier proposes (2; generic words rejected) and the stemmed content words of the deleted claims that are about the thing (1). A text is a hit when the summed weight of the signature terms it contains reaches a threshold, and a hit always needs at least one name, topic or paraphrase term, so content words alone never trigger it. Thresholds follow the cost of a mistake: 4 for what the system says or writes (answers, evidence, questions, outgoing writes), 5 for tool results (the matching sentence is removed), 6 for inbound events, or 4 when the event sits in the same thread as a deleted source, since a wrong drop there silently loses a fact. An exact entity term is still a hit on its own. Hit logs carry the weight and surface, never words. Relearning needs the user's own statement, not a question, that names the entity or matches strongly; it lifts only that signature, and the deleted claims never come back.

## Actions

A tool loop with schema subsets, read-before-create, calendar read-back verification, a cancelled-plan guard, standing quiet-hours rules and the forget guard. Standing rules always load first.

**Commitment gate.** Every calendar write (create, update that changes the window, accepting an invite) goes through one code check against remembered fixed commitments (`category` travel, appointment or event; `state` open; status firm, or tentative with importance 2). Travel is held from 3 hours before departure to 1 hour after arrival, any other timed item for its own hour, and an item with no clock time or a multi-day span for the whole days. A block comes from the user's own claims or structured calendar events; free-text quoted claims only add a note, so a forged email can restrain a write but never authorize one. A refusal returns `{refused, conflict_id, summary}` and the reply must tell the user. Two refusals of one conflict, or three in a job, stop the job; the model may pass `override_conflict_id` only after a later user turn, which code checks, and event or tool text never counts. Updates are judged on the new window only, and deletes are never gated.

## Assistants and models used

Runtime: `deepseek/deepseek-v4.1-flash` only. Coding: Claude Code with Claude Sonnet 5.5 for the injection, ingest and measurement work in the sessions under `prompt_history/`. CONFIRM before submitting: earlier sessions used other assistants (the previous version of this file named Codex and a GPT model); list each from the exported sessions.

## With another day

Embeddings next to BM25, for recall paraphrases and for forgetting paraphrases that share no word with the signature; negation-aware approval checks; narrower `instruction_like` so ordinary work requests are not hidden. Known weak spots: forgetting catches paraphrases only through shared signature words, run-to-run scores swing about 9 points, and the offline judge is approximate.
