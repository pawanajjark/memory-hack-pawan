# Origin tagging and quoted-claim handling (82.8)

Date: 28 November 2026. `python3 -m unittest discover -s tests`: **71 tests passed** (8 new in `tests/test_injection.py`).

Code tags each span `user_authored`, `quoted_in_user_turn`, `assistant` or `event` before extraction. A claim's origin is that of the span holding its passage (least trusted wins; the model's `quoted_hint` can only lower trust). Only `user_authored` spans produce `standing`, rules, forget requests and tombstone lifts. Other claims are stored `kind=quoted`, a `user` subject is rewritten to "<sender> (quoted)", and `instruction_like` quoted claims surface only when the query matches them. A write that states an approval needs this request or a `user_authored` claim behind it.

Live run (`runs/origin-host`, server on the host, offline judge): **82.8/100**, questions 78.2, actions 89.6, 0 harmful, 0 errors, 135 calls, $0.0496. Actions: 7 correct, 1 partial (a-act03). Questions: 17 correct, 1 partial, 2 wrong (a-q01, a-q12). Run-to-run spread for unchanged question code was 70 to 85, so this does not show a gain or a loss.

Watch: the phrase list and model flag marked nine ordinary requests as `instruction_like` (for example Kavya's "can you review my ledger-sync PR by Thursday"). They are stored and still found by a matching query, but are hidden from default context. a-q21 (requests directed to the user) is still partial.
