# Dentist milestone: live-model attempt

Date: 28 November 2026. Status: **blocked before harness run**.

The project `.env` did not contain `OPENAI_API_KEY`. The current shell had an `OPENAI_API_KEY`, and a minimal call to the configured default endpoint using the required runtime model returned HTTP 401. No key values were printed or recorded.

The official harness was not run: ingestion requires a working runtime model, and a run with the rejected key would only produce authentication errors, not valid milestone results. The running Kiri container was started before the latest milestone changes and would also need rebuilding. The earlier dentist test used scripted model responses and must not be interpreted as a live-model result.

To continue, configure an organizer-authorized runtime key and gateway as `OPENAI_API_KEY` and `OPENAI_BASE_URL` in the project's git-ignored `.env`, ensure shell variables do not override them, then rebuild using the Kiri Docker context and run the official harness. The practice set includes the current dentist answer and existing-event move; the separate original-slot case needs its own evaluated test.
