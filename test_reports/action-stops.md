# Action loop: large results, tool errors and report size

Date: 28 November 2026. Changes in `memory.py`: halve the largest tool result until each planning call fits under about 7,500 estimated tokens, clip each result passed to the model at 6,000 characters (the trace keeps the full result), return tool HTTP errors, bad arguments and unknown tool names to the model instead of ending the job, clip verified results in the final report, and print the exception when a job stops. `python3 -m unittest discover -s tests`: **26 tests passed** (`tests/test_action_loop.py` is new).

## Live practice run

`runs/action-stops` (git-ignored): full persona A, real `deepseek/deepseek-v4.1-flash` through the local proxy, offline keyword judge. 0 request errors, 0 proxy rejections, 0 harmful actions, 131 calls, $0.0589. No job stopped on an exception.

**Score 75.0/100** (questions 68.6, actions 84.5), against 66.5 for `forget-guard`. Actions: 6 correct, 2 partial, 0 wrong (was 4 / 0 / 4). Questions: 15 correct, 2 partial, 3 wrong. Question code did not change between these two runs, so the 77.4 to 68.6 swing is run-to-run variation (the last three runs scored 70.0, 77.4 and 68.6, against 85 to 88 before the focused fixes). a-q16 (multi-hop) and a-q19 (pending to-do) were wrong this time.

Remaining action misses:
- a-act03 blocked Friday 13th evening, which clashes with the flight that only memory knows about (partial).
- a-act08 ran out of its seven planning steps after a lot of searching, scheduled a message, and did not say why it did not send immediately (partial).
