# Development loop: live practice run

Date: 28 November 2026. The mock world ran on port 8800, the official local gateway on 8787, and the rebuilt Kiri container on 8000. The gateway forwarded to the fixed runtime model and enforced request budgets. The kit's `hello_world.py` discovered 29 HTTP tools and successfully looked up contacts; optional MCP SDK was not installed.

The official harness ran all 43 practice messages, 20 questions and 8 jobs with the offline keyword judge. It completed with 0 request errors and 0 gateway rejections. The score was 4.2/100 (1 correct, 1 partial, 16 wrong and 2 labelled hallucinated answers; all 8 actions wrong). The labels are offline-judge classifications, not necessarily proof that information was disclosed. No action tool calls were made because the prototype blocks answers and actions after the practice forget request. Total recorded cost was $0.0223.

The detailed report is `runs/devloop/summary.md` (runs is git-ignored). The offline score is a rough development measure, not a hidden-test result. The test does not validate complete forgetting, safe action execution or robustness.
