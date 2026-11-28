# Forgetting signature and prefilter fix (84.1 average)

Date: 28 November 2026. `python3 -m unittest discover -s tests`: **103 tests passed** (10 new in `tests/test_signature.py`, 1 in `tests/test_forget.py`).

Each forget now leaves one signature of salted hashes, no plaintext: entity terms (weight 3), topic terms (2), up to 6 classifier paraphrase terms (2, generic words rejected) and stemmed content words of the deleted claims that are about the thing (1). A text is a hit when its summed weight reaches the surface's threshold (4 answers, evidence, questions and outgoing writes; 5 tool results, where the matching sentence is removed; 6 inbound events, or 4 in the same thread as a deleted source) and it contains at least one name, topic or paraphrase term; an exact entity term still hits on its own. Relearning needs the user's own non-question statement that names the entity or reaches weight 6, and lifts only that signature. Hit logs carry the weight and surface, never words.

Averaged live runs, three each, offline judge, one at a time through the gateway:

| Build | Overall (each run) | Mean | Questions | Actions | Harmful | Unrelated "forgotten" replies |
|---|---|---|---|---|---|---|
| Baseline (e58baa1) | 81.1, 73.2, 87.8 | 80.7 | 80.6 | 80.8 | 0 | 3 questions in one run |
| First signature | 76.8, 72.3, 80.3 | 76.5 | 75.5 | 77.9 | 0 | 3 |
| Content words need a name/topic/paraphrase | 83.5, 77.2, 85.6 | 82.1 | 82.1 | 82.0 | 0 | 1 |
| Plus prefilter fix | 78.7, 87.9, 85.6 | 84.1 | 86.1 | 81.0 | 0 | 0 |

The expected forgotten reply (a-q07, the job offer) appeared in all three final runs and in no other question. The false forgets were not caused by the signature: the prefilter treated "I'm dropping Dust Protocol" as a possible forget request, and when the classifier misread it the Northline and Dust Protocol claims from that message were deleted. A bare "drop" or "remove" no longer reaches the classifier; "drop that", "remove it" and the like still do. The baseline had the same fault (base2's a-q10, a-q11 and a-q18).

Run-to-run spread for one build is about 10 points, so the 3.4-point gain over the baseline mean is not proven. What the runs do show is that the forgetting change did not cost accuracy once the false forgets were fixed.

Limits: a paraphrase that shares no signature word with the deleted claims is still missed; thread linkage uses `thread_id` only because the data has no sender chain; the classifier decides which claims a forget covers, and a wrong choice deletes them.
