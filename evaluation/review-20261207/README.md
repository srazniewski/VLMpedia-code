# Review revision, 7 December 2026

## Atomic factuality audit

This is a paired reassessment of the original uniform sample of 50 stored
caption-statement occurrences (seed 20261206, population 75,985), not a newly
selected set of good examples. The exact text and previous decisions remain
in the parent evaluation directory. No image was used to repair sampled text.

The protocol follows the **principle**, not the official implementation, of
[FActScore](https://arxiv.org/abs/2305.14251),
[VeriScore](https://aclanthology.org/2024.findings-emnlp.552/), and
[VeriFact](https://aclanthology.org/2025.emnlp-main.905/): extract complete,
context-preserving, individually checkable claims; consult evidence; label
each claim. These are **Codex analyst annotations**, not human gold labels or
an independently replicated automated benchmark.

`atomic_audit.json` gives the protocol, original sentences, all 113 claims,
labels, source URLs, reasons and excluded fragments. `atomic_audit.csv` is the
flat claim table. Critical qualifiers stay attached; a wrong dated event is
not padded with a second, undated event claim. List items and independently
checkable attributes are separated. Garbled missing relations are not guessed.
Unresolved referents remain insufficient evidence, rather than being dropped.
An undefined search-status fragment contributes no factual claim.

Results: **69 supported (61.1%), 28 contradicted (24.8%), 16 insufficient
evidence (14.2%)**. All 113 claims are in that denominator. The 71.1% supported
fraction among resolved claims is supplementary and must not replace 61.1%.
The macro average over the 49 parent statements with at least one claim is
60.5%. There are still only 50 sampled parent statements: claims within a
sentence are dependent. This is a small precision audit, not a measurement of
recall, entity-level identity correctness, or the whole crawl's atomic size.

The reassessment also corrects overly permissive previous judgments: coined
Mariana-feature identity/material claims remain unresolved, and the precise
Petit Larousse subtitle is checked rather than silently shortened. A correct
off-topic Pyrenean bear or filarial life-cycle claim does not certify the
Corsica or Douve page identity.

## Text versus ordinary depiction

`visual/protocol.json` was written before requests. The deliberately selected
diagnostic cohort has six subjects, two seeds each, and seven caption
properties (two conflicting Scottish-flag claims). The generation prompt
contains the resolved subject identity and generic presentation instructions,
not the tested property or its truth label. The six subjects are flags of
Scotland, Monaco, Switzerland, royal French arms, the Colosseum and a bald
eagle. This is **not a random cross-modal accuracy benchmark**.

Codex inspected the original caption crops and the new depictions directly;
no paid model judged them, and inspection was not blind. All seven tested
caption properties are visibly present in their source PNGs. The 14 paired
property/image comparisons yield **6 agreements and 8 contradictions**.
Two Scottish caption claims share pictures, so comparisons are not independent.
Observations and exact source statements are in `visual/results.csv` and JSON.
The Monaco depictions repeat the false vertical-band claim; Swiss depictions
contradict the false red-on-white claim. Scottish depictions vary by seed.
France reverses the claimed charge/field colors but reproduces nine charges.
Agreement is therefore neither guaranteed nor proof of truth.

This tests the served endpoint's behavior. It cannot localize knowledge to
the diffusion backbone versus text encoder or other pipeline components, and
does not prove a single shared store of textual and visual beliefs. Historical
dates, authorship and institutional relations also need not be assessable from
an ordinary unlabelled depiction, although visual training material could
still have taught them.

All 12 calls succeeded: **$0.132 reported**, $0.60 conservative reservations,
against a $10 authorization. No additional reader/judge calls were made.
Original PNGs remain in the local experiment folder; this release supplies
1400-pixel WebP previews, a contact sheet, original SHA-256 hashes, prompts,
seeds and request/usage receipts. Matching seeds do not guarantee future
endpoint reproducibility. `review_visual_probe.py` reads a credential from
stdin and never persists it. The archived scripts retain their original
workspace layout; adjust ROOT/input paths when running elsewhere.

## Crawl and image diagnostics

`crawl_analysis.json` provides depth counts and a purely lexical count of
10,669 captions containing a number in 1000–2099 (14.0%). It is not a count
of verified historical facts; examples are included. UNKNOWN proportions by
completed depth are not monotonic, and later depths are only partly elicited.
`source_caption_comparison.png` compares original PNG text and website
previews at the same display scale. Current previews use maximum side 800
pixels, WebP quality 55; original PNGs are usually 1760×1328. Archived earlier
previews may retain a larger profile. Small type visibly loses detail in the
website previews. Some source captions already contain malformed pseudo-text.

`provenance_fix.json` describes the export bug affecting 53 canonical pages:
773 outgoing edges came from other, edit-distance-merged source posters.
Africa q0321 inherited Roman names from Arrica q0359. Those words really
appear in q0359; they are not hallucinated by the reader in Africa. The duplicate posters and their outgoing mentions are now discarded, rather
than displayed as merged content. The crawl already blocks new labels within
edit distance one (with protected numbers and Roman numerals), redirecting
those names to the existing entity. The retrospective cleanup drops 773
mentions from duplicate posters. There is no merged-poster UI.
