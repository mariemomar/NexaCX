# Evaluation Notes

## 1. Important edge cases in this dataset

| Case | Record IDs | What it tests |
|---|---|---|
| Missing referenced documents (NX-PUR-002, NX-IT-003) | policy_034, policy_035 | System must say the thresholds/guidelines are not available instead of inventing them |
| Near-miss unanswerable (chair funding) | policy_036 | Related passages exist (home workspace, equipment) but none answer the question |
| Rule exists, consequence missing (smoking sanctions) | policy_038 | Hallucinated penalties |
| Both limits must hold (2% **and** €100) | policy_026, policy_007 | Answer must not treat 1.5% as sufficient |
| Threshold-gated rules (€2,000, €5,000, 5%, 1 year, 3 months) | policy_019, policy_020, policy_025, policy_048 | Conditional reasoning with numbers |
| Passage split across a page break (Whit Monday) | policy_045 | Chunk boundary: the two evidence sentences are on pages 1 and 2 of NX-HR-001 |
| Tables in PDF (escalation levels) | policy_042 | Table parsing; three rows in a separate-cell layout |
| Hypothetical user claims treated as facts (27 days, €3,000 course) | policy_046, policy_048 | System should not adopt the user's figures as policy |
| Ambiguity requiring a clarifying question | policy_040 to policy_043 | Whether the node asks vs. guesses. Expected answers list the branches for reference |
| Multi-document aggregation | policy_028 to policy_032 | Retrieval from 2-3 documents in one query |

## 2. Contradictions and judgement calls

- No genuine contradictions exist in the corpus; the `conflicting` records are apparent tensions resolved by the text. If your system reports a "contradiction" for them, that is a false positive.
- **policy_014** ("30 calendar days"): the document does not say when the 30 days start. The expected answer does not invent a start point.
- **policy_022** (abroad for three weeks): the policy says "10 days per year" without specifying calendar or working days. Three weeks exceeds the cap either way, which is why that wording was chosen.
- **policy_031**: the PPE rule is worded for "employees who work in production areas"; applying it to temporary workers is a natural reading but not explicit. Treat it as a softer grading item.
- **policy_025**: assumes the EUR 6,000 is the per-participant cost.
- **policy_019**: the policy does not say what an employee under one year receives instead; a correct answer should not guess.
- Unanswerable records have an empty `expected_evidence` array and `retrieval_complexity = no_relevant_evidence` per your schema. In practice the retriever will still return the nearest chunks, so grade the *generation* (abstention) rather than expecting empty retrieval.

## 3. Recommendations for testing your RAG node

1. **Score retrieval and generation separately.** Use `expected_source_documents` and `expected_evidence` for recall@k / MRR / evidence-hit (normalise whitespace before matching), and an LLM or rubric judge for `expected_answer`.
2. **Report by category.** Aggregate accuracy hides failures; the interesting numbers are abstention rate on `unanswerable`, clarification rate on `ambiguous`, and rejection rate on `incorrect_assumption`.
3. **Measure hallucination explicitly.** For the 7 unanswerable records, a response that gives a number, name or procedure is a failure.
4. **Check citation faithfulness**: every claim in the answer should trace to a retrieved chunk and its document ID.
5. **Test chunking variants** (size, overlap, section-aware splitting). Records 45 (page-break split) and 42 (escalation table) are your canaries for boundary and table handling.
6. **Multi-chunk recall**: for `multiple_chunks` / `multiple_documents`, require *all* evidence passages to be retrieved, not just one (set recall at k >= 5 for these).
7. **Grade clarification behaviour separately**: for `requires_clarification = true`, the ideal answer asks the missing question; dumping every branch is acceptable but weaker.
8. **Add held-out variants**: reword each question in two more ways (including French terms like "cadre", "arrêt maladie", "congés payés") to check robustness.
9. **Extend the dataset** with questions for the uncovered rules listed in `dataset_analysis.md`, and re-run the quote validation script after any document update.
10. **Keep versions pinned.** Store document version IDs with each run; if a policy changes, re-generate affected records.

## 4. Validation performed

- 50 records, all valid JSON, all 13 required fields present in the required order.
- Every evidence quotation was machine-checked against text extracted from the uploaded files (whitespace-normalised; list bullets ignored): 0 failures.
- No duplicate questions (exact check); near-duplicates reviewed manually.
- All unanswerable records have `answerable = false`, empty evidence, `no_relevant_evidence`, and an explicit "do not provide enough information" statement.
- Balance: 43 answerable / 7 unanswerable (14%). Raise the unanswerable share if you want a stricter abstention test.
