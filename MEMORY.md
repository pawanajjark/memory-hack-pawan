# Memory design and prototype status

The participant supplied the system direction, data-model goals, update examples and privacy boundaries; the design was discussed with Codex before implementation. The participant selected GPT 6.1 Terra for coding. The participant directed these focused changes to answer validation, action reporting, attribution and retrieval. Confirm model identifiers in exported sessions, including earlier assistance, before submission.

## Storage and extraction

The Python service keeps claims, exact source passages, source envelopes and evidence links in in-memory SQLite. Each message is processed by the runtime model. Application code accepts a passage only when it is a nonempty substring of the incoming message, stores its message ID and timestamp, and keeps a separate integer `claim_id`. The source envelope retains message type and, for app events, available source, operation, sender, recipient, channel and thread fields; chats retain speaker roles. The model supplies attribution and a request target (`direct_to_user`, `group`, `announcement`, `other` or `unclear`). A direct-to-user label on an app event is downgraded to unclear unless it is an inbound event with an explicit direct recipient. This keeps the recipient evidence visible without treating a missing recipient as known.

The model is instructed to treat quoted and external text as data. Passage matching establishes where text came from, not whether a claim is true or authoritative. Source attribution and target classification still depend partly on model interpretation. An entity table exists but is not populated.

## Retrieval and answers

For each answer, a small model call generates up to eight search terms or paraphrases from the question alone. Those terms expand lexical retrieval; if the expansion is invalid or unavailable, retrieval uses the original question. Retrieval ranks claims by word overlap and claim ID, includes linked revision chains together or omits them when they do not fit, and supplies a bounded set to the answer call. Questions explicitly asking what was directed to the user filter to claims tagged `direct_to_user`; group messages and announcements are excluded from that narrow retrieval. Other constraints are not guaranteed to be retrieved.

The answer call must return `{"answer":"...","source_ids":["message_id"]}`. The application accepts the observed `source` alias only when `source_ids` is absent and the alias has the same list-of-message-IDs shape. Conflicting fields, malformed or unretrieved IDs, and empty evidence cause abstention. Claim IDs are never accepted as message IDs. Returned evidence is limited to the best matching stored passage for each cited message, using lexical overlap with the question and answer; this is a deterministic selection heuristic, not semantic proof of support. A question uses up to two model calls: the search-term request is capped at 600 estimated input tokens and the answer at 3,400, with one smaller retrieval retry if needed, to fit the 4,000-token request budget.

## Changes and forgetting

The model proposes revision links; application code keeps a link only if the referenced claim has the same subject and relationship, otherwise the new claim is marked disputed. This check cannot establish semantic identity. Historical claims and passages are retained for recall unless removed. The latest received message timestamp is the run clock, including when extraction fails. Applicability, ambiguous identities, temporary exceptions and correction validation are not reliably enforced.

A direct user chat beginning with an explicit forget/delete/erase command can trigger removal of model-selected claims, revision ancestors and descendants, exact duplicates, their evidence links and orphan source passages. Other claims attached to a removed shared source are removed as well. Model-only flags and inbound messages do not authorize deletion. An unresolved target fails rather than guessing. The implementation cannot guarantee that it found every duplicate, derivative or forgotten passage, and does not cover every phrasing. This is not complete forgetting.

The participant chose to block uncertain tool reads after forgetting until reset. Deletion and app permissions remain separate responsibilities, but the global app-tool block is still active after a forget request because no replacement suppression policy has been agreed and tested. Do not remove that block yet. Forgetting memory does not cancel external events.

## Actions

The service retrieves memory, loads HTTP tool schemas, plans with the model, checks permission before each app call, and executes permitted calls. Calendar updates require an earlier event read and a follow-up read to confirm changed fields. Tool results are recorded in the trace. Explicit successful write results and verified calendar read-backs are passed to the reporting step; a blocked or failed step preserves earlier verified results. When execution stops before any app read, a deterministic tool-free report uses retained memory and states that no app data was checked. An unverified write is not reported as successful. Other action safeguards still depend largely on model judgment, and timeouts or external partial failures cannot always establish whether a write took effect.

An action can use up to seven planning calls plus one report call, under the 12-call and 60,000-input-token job limits. Calls use the configured `OPENAI_BASE_URL` and `OPENAI_API_KEY` with `deepseek/deepseek-v4.1-flash`; no additional service or runtime provider is used.

## Checks and limitations

The focused mocked suite covers canonical and aliased answer formats, conflicting and malformed citations, passage-level evidence, direct/group/announcement attribution, paraphrase retrieval for a low-salience invitation, blocked-action reporting, verified results after a later failure, and suppression of write-success claims without verified writes. These checks do not establish real-model extraction quality, complete forgetting, injection resistance, or hidden-test performance. The latest full live practice report remains `test_reports/revision-retrieval.md` and predates these changes. A live gateway was not available for a new model run during this update.

The participant's required session export to `prompt_history/` and final assistant/model declarations remain outstanding.
