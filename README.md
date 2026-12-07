# T2Ipedia generation pipeline

One generic T2I model infographic per entity; literal caption/name extraction;
FIFO recursion; local OCR for clickable names; naive Wikipedia/Wikidata
geolocation; static export for https://srazniewski.github.io/T2Ipedia/.

This repository contains code, not API credentials, generated images, or the
private working dataset. The website source and published data live separately
at https://github.com/srazniewski/T2Ipedia.

## Run

Python 3.12. Install `pip install -r requirements.txt`. Set
`OPENROUTER_API_KEY` in your process environment. Never put it in a command file
or commit it. The crawler uses the OpenRouter image endpoint with
`black-forest-labs/flux-3-image-klein` (BFL pinned; no provider fallback), and
`openai/gpt-4.1-mini` to transcribe visible captions and names. The reader also
copies literal assertion sentences. It does not verify facts. The complete
prompts are in `crawl.py`.

```
python deduplicate.py --data /path/to/data --apply
python crawl.py --data /path/to/data --run-id unique-allocation-name --budget 130 --target 10000 --workers 32
```

Omit the first command for a new dataset. `--target` counts canonical entities
with an infographic, including UNKNOWN posters. It does not count unexpanded
frontier labels or archived duplicate posters. Each run ID fixes one additional
budget allocation. Resuming the same ID does not grant another budget. The
crawler reserves $0.014 per generation and $0.010 per reader before dispatch,
retains unresolved reservations, never retries uncertain paid requests, and
stops on price increases or repeated request failures. These reservations
reflect the observed endpoint prices, not a guarantee of future prices.

## Name canonicalization

Accent/case/punctuation/whitespace normalization precedes Levenshtein distance
one (one insertion, deletion, or substitution; transpositions count as two).
Digit sequences and valid Roman-numeral tokens must match exactly. Thus
`baixas` and `baixo` can link to `Baixa`, while `Louis XIV` and `Louis XV`, or
`Boeing 747` and `Boeing 737`, remain distinct. The same rule is used for
migration and new discoveries. No semantic knowledge is consulted.

Representatives are greedy and deterministic: migration prefers entities with
existing images, then the earliest discovery ID. Future names match an existing
representative, choosing the earliest indexed representative on ties. Exact
aliases remain resolvable but are not fuzzy representatives, preventing
transitive chains beyond distance one. This deliberately syntactic heuristic
can merge distinct entities (e.g. Mont-Saint-Michel / Pont Saint-Michel).

Migration archives the complete pre-migration graph, removed node records,
and a per-label report under `DATA/deduplication/`. It redirects mention edges,
preserves original source IDs for archived posters, removes duplicate queue
entries, preserves old URL redirects, and never deletes raw PNG/API records.

## OCR, geolocation, website

Clone the website repository next to this repository, or set `VLMPEDIA_SITE`
to its absolute path. With the data path below, run:

```
python scripts/ocr.py /path/to/data
python scripts/geocode.py /path/to/data/state.json
python scripts/prepare.py /path/to/data
python scripts/check.py
```

OCR is local RapidOCR/ONNX, using its bundled PP-OCRv4 detection and recognition
models and mobile v2 orientation classifier. It caches recognized text, then matches original
literal name mentions to canonical target IDs to place approximate red frames.
Geolocation matches Wikipedia titles/redirects and Wikidata Earth coordinates,
then associated places, then explicitly marked discovery-context positions.
Non-Earth coordinates are excluded. Both stages are cached and free of paid
model calls. Only elicited entities appear on the map; frontier pages and links
remain available. The website uses WebP previews while original PNGs stay in
the raw dataset. Large exports adapt preview compression to the Pages size
limit; originals are not altered.

`pipeline.py` runs the full sequence with incremental OCR overlapping
elicitation, final export/checks, and optional GitHub Pages publication:

```
python pipeline.py --data /path/to/data --site /path/to/T2Ipedia --run-id unique-allocation-name --budget 130 --target 10000 --workers 32 --publish
```

`--publish` uploads changes in pushes of at most 16 MiB on a preload branch,
then fast-forwards main and checks the native GitHub Pages build. This avoids
oversized HTTP uploads and repeated Pages builds, and leaves the previous
website usable until the complete collection is present. It requires authenticated `git` and `gh`, with write access
to that repository. Stage logs, budget, timing, and progress remain in
`DATA/runs/RUN_ID`. The website has a practical 1 GB hosting limit. No raw image
archive or OCR model weights are pushed to either repository.

## Tests

`python -m unittest discover -s tests -v`

Tests compare the indexed distance-one search against an exhaustive edit
distance reference, check numeral protection, and check reversible graph
migration, redirect/link integrity, and raw-image preservation.
