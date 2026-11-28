# Memory service for a personal assistant

A long-term memory for a personal assistant, built for Tipstat Memory Hack 2026. It ingests a stream of chats and app events, answers questions with cited evidence, forgets on request, and carries out jobs through the mock world's tools. The task is in [PROBLEM.md](PROBLEM.md), the HTTP contract in [SPEC.md](SPEC.md), the rules in [RULES.md](RULES.md), and the memory design in [MEMORY.md](MEMORY.md).

## Run it

```bash
export OPENAI_BASE_URL=<gateway url>/v1      # every model call goes through this
export OPENAI_API_KEY=<key>
docker compose up --build                    # serves http://localhost:8000
curl localhost:8000/health                   # {"ok": true}
```

The container needs only the gateway and the mock world. It downloads nothing at runtime, and there is no `build.sh` because no model files are needed.

Without Docker (development):

```bash
python3 server.py                                         # port 8000, or PORT=8001
python3 -m world.server --port 8800 --persona data/dev/persona_a --date 2026-11-03   # optional mock world
python3 -m harness.run --system http://localhost:8000 --data data/dev/persona_a \
    --world auto --judge offline --out runs/try1
```

To enforce the real request budgets locally, run `python3 -m harness.proxy --port 8787`, point `OPENAI_BASE_URL` at `http://localhost:8787/v1`, and add `--proxy http://localhost:8787` to the harness. Run one harness at a time: the proxy keeps a single budget window.

## Tests

```bash
python3 -m unittest discover -s tests        # 103 tests, no network or model needed
```

Live-run reports, with scores and what changed, are in [test_reports/](test_reports/). Their scores come from the offline keyword judge and swing by about 9 points between runs; they are not hidden-test results.

## What is used

| Kind | What | Why |
|---|---|---|
| Runtime model | `deepseek/deepseek-v4.1-flash`, only through `OPENAI_BASE_URL` / `OPENAI_API_KEY` | Extraction, forget classification, query expansion, answers, the action loop |
| Libraries | Python standard library only (`sqlite3`, `urllib`, `re`, `json`, `http.server`) | `requirements.txt` adds nothing |
| Retrieval | BM25 written in `memory.py` | No embedding or reranker model is downloaded |
| Public APIs | None besides the gateway and the mock world's HTTP tools | |
| Memory products | None | No Mem0, Letta, Zep, Cognee, LangMem or framework memory classes |

Coding assistants are declared in [MEMORY.md](MEMORY.md); sessions are in `prompt_history/`.

## Layout

| Path | Purpose |
|---|---|
| `memory.py` | The memory system: ingest, retrieval, answers, forgetting, the action loop |
| `server.py` | HTTP wrapper for `/health`, `/reset`, `/message`, `/answer`, `/act` |
| `tests/` | Unit tests with a scripted model |
| `test_reports/` | One report per live run or milestone |
| `harness/`, `world/`, `data/` | The practice harness, mock world and persona (supplied) |
| `scripts/` | Smoke and submission checks (supplied) |
