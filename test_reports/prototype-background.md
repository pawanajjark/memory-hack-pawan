# Prototype background mocked checks

Date: 28 November 2026. A background agent ran independent mocked checks without editing project files. The agent reported that the existing unit test passed and reproduced these problems in the prototype as it existed during the run:

1. **Action safeguards:** A mocked model issued `calendar_cancel_event` without a prior read or verification and the agent reported success. The checks were instructions to the model rather than enforced code safeguards.
2. **Partial action failure:** A successful `reminders_create` followed by a failing `reminders_list` produced an empty trace, hiding the completed mutation and making a retry potentially duplicate it.
3. **Forget false positive:** A direct user message saying “Don't forget to remind me tomorrow” triggered the forget block.
4. **Trust boundary:** An inbound email with a model-produced `forget_requested=true` could trigger the block. Conversely, a user-origin app event could fail to trigger it if the model returned false, because the direct-text check only scans chat turns.
5. **Incomplete deletion:** A genuine forget request with no identified claim IDs left the target claim in SQLite. Answers and actions were blocked, but the stored information was not removed.
6. **Latest time:** If ordinary message ingestion fails, the stored latest-message timestamp is not advanced.
7. **Large inputs:** A fixed 11,000-character limit rejects some ASCII messages that would fit the proxy's token cap.
8. **Action deadline:** The deadline was checked before model iterations, not before or between every tool call, so multiple tool calls could exceed the action time limit.
9. **Entity handling:** Processing a person claim did not populate the entities table.

These observations use mocked behavior; they are reproducible failure scenarios reported by the agent, not estimates of their frequency with a real model. A real-model harness test was not run because an authorized runtime key was not available. These findings should be re-tested after fixes; this report records the initial run and is not a current-status dashboard.
