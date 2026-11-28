# Starter Docker and practice harness

Date: 28 November 2026, before implementation. The supplied image was built and started using `docker --context kiri compose up --build -d`. `/health` returned `{"ok": true}`. The host mock world and container were then tested using the practice harness with `--judge offline`.

The harness sent 43 messages, 20 questions and 8 jobs with **0 request errors**. It scored the empty starter **0.7/100**: 0 correct questions, 0 correct actions, no tool calls. It classified two empty answers as hallucinated; that classification is an offline-judge result, not evidence of disclosed or invented text. The report was written to `/tmp/memory-hack-baseline/summary.md`; temporary files may not persist.

The earlier live submission check flagged the missing `prompt_history/` export. The separate API test returned HTTP 401 for the shell's runtime `OPENAI_API_KEY`; the `.env` file had no `OPENAI_API_KEY`. No valid runtime gateway configuration was established by this run. A different key named `OPENROUTER_API_KEY` returned HTTP 200 in a prior connectivity test, but the invitation described it as a coding-tool key, so its authorization for system runtime is unresolved.

Host `pip check` reported that `wheel` lacked `packaging`. The container's `pip check` passed, and the starter declares no third-party dependencies.
