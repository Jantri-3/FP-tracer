# Computed results from the released reference data

These files contain actual offline computations from the authors' published Entropy.csv. They contain no new crawls from the group's six-site study. Generated with study.py reference and the optional plot command. The unchanged-cell verification is a separate check.

The pinned reference CSV has 15,239 rows and 1,501 distinct usable case-sensitive attribute sets after sorting/deduplicating names. No conflicting entropy values were found for these canonical sets. Do not interpret repeated CSV rows as independent people or assume that their multiplicities represent population frequencies.

At a +0.02 shift of all internal normalized-entropy cutpoints, 105 of 1,501 unique sets change category (6.995%), compared with 377 of 15,239 CSV rows (2.474%). This is a weighting-dependent classification sensitivity, not a change in the underlying entropy values or a national prevalence estimate. The original and shifted cutpoints are specified in METHODS.md. Both CSV-row and unique-set results are supplied so this difference is visible.

The observed single-attribute-removal extension contains 2,181 matching full/reduced-set pairs among 12,404 possible removals. Matching coverage differs substantially by attribute. Fourteen matches show a normalized-entropy decrease despite a positive raw-bit increase. Raw and normalized differences answer different questions. These matches do not establish a universal attribute ranking, and a conditional-entropy interpretation requires comparable reference populations/estimators that cannot be verified from the release.

Useful files:

- reference_threshold_sensitivity.csv: complete threshold sweep, including each internal cutpoint varied separately.
- matched_attribute_removals.csv: raw pairwise values and deltas, including the actual full/reduced sets.
- attribute_removal_summary.csv: per-attribute median/range and matching coverage.
- reference_audit.json and ablation_audit.json: counts and provenance audit.
- unchanged_cell_38_labels.csv: original notebook labels compared against the package classifier.
- figures/: ready-to-inspect PNG, PDF and SVG figures.

Recompute and inspect a few CSV entries independently before using these numbers in the submitted report. Record each group member's actual verification work.
