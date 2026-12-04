# Verification and limits

Verified in the assistant's Linux workspace on 23 November 2026, using Python 3.12.14 and Node v24.22.3. These checks do not substitute for running the collector on the group's working Docker image.

## Checks actually performed

- All 14 unit/integration tests passed. Coverage includes exact entropy lookup, threshold endpoints, real zero versus missing data, duplicate/case handling, counterbalanced orders, shared page plans, failed-profile handling, consent-mode error isolation, conservative receiver reconstruction, an adapter marker, preserved manual review decisions, validation-filtered summaries, archive creation and resuming pending jobs.
- Adapter JavaScript generated from the pinned, released crawler passed Node's syntax check. Synthetic scan helpers verified the changed orchestration and isolation of a failed consent mode. The page evidence hook itself has not been exercised against a live browser in this workspace.
- The collection-loop/archive/resume test uses an explicitly synthetic Docker backend. It tests runner logic, not Docker, Foxhound, Consent-O-Matic or live site behavior. Test files are temporary and are not included as measurement results.
- The actual published Entropy.csv was hash-checked and analyzed: 15,239 CSV rows, 1,501 distinct usable case-sensitive attribute sets, no conflicting values for these canonical sets. Case folding produces 1,459 usable sets with no conflicts. There are 5,189 rows containing repeated attribute names.
- The unchanged original notebook cell 38 was executed with pandas 2.2.3 on the published CSV. Its category assignments agreed with the package classifier on all 15,239 rows, with the original excluded zero endpoint checked explicitly. This reproduces one classification step, not the whole paper.
- The reference extension found 2,181 observed full/reduced-set matches among 12,404 possible single-attribute removals. None had a negative raw-entropy difference beyond the stated numerical tolerance. Fourteen had a normalized-entropy decrease despite a positive raw-entropy increase. The underlying reference population/estimator cannot be independently verified from these released aggregate values.
- Both reference figures were generated and visually inspected. Numerical CSVs accompany the figures. Optional plotting used Matplotlib 3.10.8, NumPy 2.3.5 and pandas 2.2.3.

## Checks still required on the working machine

The colleague's actual image, source modifications and new crawl data are not available here. The runner extracts the image's actual crawler, saves its original source, builds a guarded adapter and performs syntax/public-suffix checks before starting a live measurement. Compatibility guards recognize expected source anchors; they cannot prove that every possible fork has equivalent behavior. Review the saved original/adapted source, particularly any colleague changes in the orchestration tail that this adapter replaces.

Run the first round, inspect real results, screenshots, page content and consent-state evidence, and complete validation.csv. Confirm the observation scope and prepared-profile behavior. A reported click is evidence of attempted interaction, not proof of effective consent. Failed/missing profiles must not become zero observations. Validated summary fields remain blank until a valid pair is reviewed.

The screenshot's reported pilot counts of 215/96/105 have not been checked against raw JSON. No new website measurements are bundled in this download. Reference-analysis files are actual offline computations from the authors' published data and are labeled separately.

## Reproduce the checks

From the parent of fp_tracer_small_study:

```bash
python3 -m unittest discover -s fp_tracer_small_study/tests -v
```

```bash
python3 fp_tracer_small_study/study.py reference
```

With optional requirements installed, run verify_original_baseline.py and the figure command described in README.md. The upstream files are pinned to commit 5b98f2f03a2706ce51b081eb139210d97192a331, and reference/source_hashes.json records their original byte hashes. Source: https://github.com/soumboussaha/FP-tracer/tree/5b98f2f03a2706ce51b081eb139210d97192a331
