# Local Spec Search

After image analysis and before writing or refining a spec, local evidence is a pipeline stage,
not an optional memory lookup, whenever the request needs domain-specific anatomy, PBR, wear,
geometry, runtime, or physics specifications.

The pre-spec command automatically runs BM25, chooses the collection a resolved domain contributes, or `core_3d`,
otherwise, and writes a `localSpecSearch` evidence bundle into the assessment:

```
python3 forge/stage2_spec/new_pre_spec_assessment.py "Name" --image <img> --out assessment.json
```

Add observed terms with repeatable `--spec-query "<term>"`; use `--collection <collection>` only
when the automatic collection choice is insufficient. `new_sculpt_spec.py --assessment` carries
that bundle into the final spec, including snippets, `source_refs`, and `evidence_refs`.

For extra focused retrieval, the direct CLI remains available:

```
python3 forge/stage1_intake/search_specs.py "<query>" --collection <collection> --limit 3 --snippet-chars 250 --json
```

For a domain corpus, include the anatomical and the colloquial name, for example
`--spec-query "safety ring finger ring"`, or query the collection directly with `search_specs.py`. A domain corpus ships with the plugin that serves it.
Expand queries with object names,
component names, material/finish terms, behavior terms, and known aliases; retry focused
alternatives when the first result is incomplete. Build the spec from returned evidence and do
not invent domain specs when local evidence exists. Search caches are local/generated only;
preserve JSONL records and source provenance rather than replacing them with cache output.

## Two searches, one corpus

The assessment bundle and a focused query are different steps and both are recorded. In a standalone
single-image run the checklist row `local-spec-search` comes first: run the focused queries and record
them in the run note before `pre-spec-assessment` assembles the bundle with
`new_pre_spec_assessment.py` ([`procedural_decisions.md`](procedural_decisions.md#retrieval-loop)).

- **Assessment search** runs inside `new_pre_spec_assessment.py`. Its query is the target name plus
  every `--spec-query`, and its hits persist as `localSpecSearch` in `assessment.json` (collection,
  query, index fingerprint, up to three matches with `source_refs`). Use observed terms, not an object
  name that would stand in for evidence.
- **Decision search** is a focused `search_specs.py` call for one concrete choice, by mechanism or
  error, in English or Vietnamese, accented or not. Take at most 3 hits, 2 queries per decision (one
  reformulation) and 12 new queries per run, the assessment search included. Reserve one of the 12
  for the assessment before the first focused query: it always runs (no flag disables it) and
  counts as new even when the index cache hits, so at most 11 focused decision queries remain. Reuse
  a result only while the query, the index fingerprint and the source policy are all unchanged. A
  lookup with exit 2 or 3 is an error to record and fix, not an empty result. At a cap, stop: keep
  the prior or mark the value `unknown`; no retry past a cap.

Method cards in `core_3d` (record ids starting `core.procedural.`) are method knowledge, marked
`inferred`, never `observed`. A card says what to measure, when not to use the method and what to do
instead; it cannot supply a dimension of the photographed object. Open the section its `source_refs`
name, check the prerequisites against your own observed marks, and record `apply`, `estimate`,
`abstain` or `reject` as in [`procedural_decisions.md`](procedural_decisions.md). A high rank is not a
probability, and a wrong neighbour should be rejected on the record, not followed.
