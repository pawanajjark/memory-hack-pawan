# Memory design and prototype status

This is an AI-assisted design and implementation in progress. The participant supplied the system direction, data-model goals, update examples and privacy boundaries; the design was discussed with Codex before implementation. The participant selected GPT 6.1 Terra for coding. Confirm the model identifiers in the exported sessions, including earlier assistance, before submission.

## What is stored

The prototype asks the runtime model to extract claims, qualifiers, status and passages from each chat or app event. Passages are checked against the incoming message and stored with message ID, timestamp and model-supplied attribution. The model is instructed to treat quoted and external text as data. This is not yet a reliable trust-boundary validation: a passage proves origin, not truth or authority. An entity table exists but is not populated.

## Storage and retrieval

SQLite runs in memory within the Python service. Claims, source passages and evidence links share one store; reset clears them and the run clock. Retrieval ranks claims by word overlap and recency, then supplies a bounded selection to the model. Linked revision chains are included together or omitted when they do not fit; unrelated constraints are not yet guaranteed to be retrieved. Answers include evidence when the returned identifiers match retrieved source or claim IDs; unsupported identifiers cause abstention. Retrieval, attribution and the 4,000-input-token answer cap need broader testing.

## Changes and time

The model proposes revision links; application code keeps a link only if its referenced claim has the same subject and relationship, otherwise the new claim is marked disputed. This check cannot establish semantic identity. Existing source passages and claims are retained for historical questions; the model is asked to distinguish current from original information. The latest received message timestamp is the run clock, including when extraction fails. Applicability, ambiguous identities, temporary exceptions and correction validation are not yet reliably enforced in code.

## Forgetting

A direct user chat beginning with an explicit forget/delete/erase command can trigger removal of model-selected claims, revision ancestors and descendants, exact duplicate claims, their evidence links and orphan source passages. Other claims attached to a removed shared source are removed as well. Model-only flags and inbound messages do not authorize deletion. An unresolved target fails rather than guessing. The implementation cannot yet guarantee that it found every duplicate, derivative or forgotten passage, and does not cover every phrasing. This is not complete forgetting.

The participant chose to block uncertain tool reads after forgetting until reset. The prototype cannot reliably determine which app contains forgotten information, so it conservatively blocks all app tool calls after a detected forget; unrelated memory answers remain available. This limits actions and is not a final scoped policy. Forgetting memory does not cancel external events.

## Action agent

The service retrieves memory, loads HTTP tool schemas and asks the model to act. Calendar updates require an earlier event read and a follow-up read to check changed fields. Other safety checks are largely prompt instructions, not enforced guarantees. Partial outcomes and timed-out writes need stronger handling. Full practice actions currently fail after forgetting because of the conservative tool block.

## Cost and limitations

Ingestion and answers currently use one model call each; actions can use up to seven. The application checks a per-call estimate, while the local proxy enforces the kit's request budgets. Large-message handling, cumulative action deadlines and selective schema loading need work. The system uses only the standard library and the fixed runtime model through the configured gateway.

A live practice run with the offline judge improved answer results, but offline scores are approximate. Do not infer hidden-test performance, complete deletion, injection safety or verified action behavior from it. Required session export and final declarations still need completion.
