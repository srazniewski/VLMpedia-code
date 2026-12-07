# Fixed random text audit

**7 December revision:** The same sample now has a
[claim-level reassessment](review-20261207/README.md): 113 atomic claims,
69 supported, 28 contradicted, and 16 with insufficient evidence. The
sentence-level results below are retained as historical annotations, not the
paper's current estimate. The revision also releases a small text-versus-visual
probe and the merged-poster provenance diagnosis.

The 6 December 2026 snapshot contains 46,986 canonical entity labels, 10,000
active infographics, and 75,985 stored statement records. The population counts
caption-sentence occurrences, not deduplicated atomic facts. Archived duplicate
posters are excluded.

We sampled 50 occurrences uniformly without replacement, using Python's
`random.Random(20261206).sample`. No post-hoc resampling or text-quality filter
was applied. `sample_statements.py` reproduces the sample from a matching
exported site checkout.

`correctness50.csv` and `correctness50.json` retain every sampled text,
entity/source ID, label, explanation and source URL. The audit evaluates the
stored text, using stored textual context for anaphora. Missing text is not
guessed. Unambiguous spelling errors are tolerated, but material dates and
numbers are not repaired. This is a preliminary single-pass, source-based
adjudication, not an independently replicated gold standard.

Results: 22 true (44%), 12 mixed (24%), 8 false (16%), 7 unresolved (14%), and
1 nonfactual abstention/status fragment (2%). Mixed requires both a substantive
supported and a contradicted claim. Incidental correct names do not rescue a
false central proposition. Unresolved records remain in the denominator of
the reported true fraction. Lack of a source match is not treated as proof of
falsehood. Borderline scope/reference choices are explicitly documented.

The full descriptions of the 12 mixed and 8 false cases are in the CSV/JSON;
the paper reports only the aggregate result and a brief method paragraph.
