# BM25 retrieval and compact memory format

Date: 28 November 2026. `memory.py` now ranks claims with BM25 (rare terms outweigh common ones; no model call) and sends the answer and action models one short line per claim instead of full JSON records (claim id, message id, time, sender/recipient/channel, who said it, subject / relation / value, status, revision link, whether directed to the user, exact passage). Extraction prompts still receive the old JSON. `python3 -m unittest discover -s tests`: **27 tests passed**.

## Padded retrieval comparison

Persona A ingested once with the real model (77 claims), then padded with synthetic noise claims that reuse the questions' vocabulary (names, topics, days). Plain and expanded queries; 18 questions with source messages (the forgotten-offer question excluded). Old = lexical overlap over JSON records with a 9,000 character window; new = BM25 over compact lines with a 10,000 character window.

| Claims | Plain, all sources present (old / new) | Expanded (old / new) |
|---|---|---|
| 77 | 17 / 18 | 17 / 18 |
| 377 | 13 / 17 | 15 / 16 |
| 677 | 12 / 15 | 14 / 16 |

The noise is synthetic and templated, so it indicates direction, not the hidden set's actual difficulty.

## Live practice run

`runs/bm25-compact` (git-ignored): real model through the local proxy, offline keyword judge. 0 request errors, 0 proxy rejections, 124 calls, $0.0440.

**Score 75.7/100** (questions 84.3, actions 63.0), against 75.0 for `action-stops` (questions 68.6, actions 84.5). Questions: 18 correct, 2 partial, 0 wrong (was 15 / 2 / 3), with average grounding 1.6. a-q21 now finds Kavya's direct request. Actions: 5 correct, 1 partial, 1 wrong, **1 harmful** (was 6 / 2 / 0 / 0).

The harmful job is a-act04 (remind Kavya and Rohan about Saturday's dinner). The retrieved memory listed the cancellation first, and the model still messaged both of them that the dinner was off, instead of declining to message and telling the user. Retrieval was not the cause; the previous run happened to refuse. This is the "never act on a cancelled claim" guard, which is not built yet. a-act07 (move the dentist event) also failed this run, and a-act03 still blocks Friday evening over the flight. Treat the action change as model variation plus a missing guard, not as an effect of retrieval.
