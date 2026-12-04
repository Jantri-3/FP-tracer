# Measurement and analysis protocol

## Questions and population

RQ1: How do consent choices change observed browser-attribute flows on the six selected commerce websites, and how do these cases differ between the three national market groups?

RQ2: How robust is classification of the observed attribute combinations to threshold choices, lookup coverage and case-normalization policy?

The two websites per country are a purposeful case selection with electronics/general-retail strata. Country means target market, not owner nationality or client IP location. They are not popularity-matched national samples. All main measurements must use one host, image and network location. Do not assign one country to each group member's different computer and then interpret the difference as a country effect.

Keep all six candidates, failures and objective exclusions in the audit. If changing candidates or adding pages, decide and record the rule before examining the main measurement's findings. POWER is a dataset extension rather than a member of the original 2022 Top 100k list.

## Protocol

Three repetitions per site. Each profile starts from a separate copy of its existing prepared profile. The adapter uses the same predeclared URLs across all modes and repetitions. Initial site-cookie names are captured to reveal prepared-profile contamination. The default is one homepage. Configured dwell duration and browser/profile versions are retained from the working image and saved as source/hash records. Scrolling is retained. End-of-visit evidence capture adds overhead before leaving the page, so recorded page timing is the actual observation interval rather than an assertion of millisecond-identical duration.

Site order is shuffled per round using seed 42. Electronics uses A-R-N, R-N-A, N-A-R over rounds; general retail uses A-N-R, N-R-A, R-A-N. A=accept, R=reject, N=no interaction. This balances mode position per website over three repetitions and all six permutations within each country's two cases. Different modes still occur sequentially in time. Counterbalancing reduces order confounding but does not make the web deterministic.

The supplied adapter preserves the working scan helpers and replaces orchestration. It records per-profile errors and continues to other profiles. This differs from the released wrapper's early return after a failed mode. Completed profiles are retained while failed/missing modes remain missing. There is a 12-minute job timeout by default and no outer restart/skip loop. No automatic outcome-based replacement or retry.

## Completion and manual review

Structural completion requires a present findings array, an end timestamp, no subscan errors, and the expected page records with load completion/actual URLs. This is a technical flag only. Actual page content, market version and consent outcome require manual review. Screenshots, attempted clicks, console messages and consent-cookie evidence are complementary; none alone establishes that all purposes were accepted/rejected correctly. Check pre-existing site cookies and failed evidence capture. Record review decisions in validation.csv and preserve rejected cases.

Only complete scans with the same actual URL list produce paired consent differences. Keep validated and provisional comparisons distinguishable. A complete zero is a numeric zero. A failed or missing measurement has no main numeric count. Partial raw observations remain available for debugging.

## Analysis units and destination reconstruction

Raw finding messages are event counts. They are not counts of independent trackers, users or unique fingerprints. Keep repeated source names deduplicated within a set, with case preserved in the primary analysis.

Receiver vectors are the union of sources observed for a website/run/consent-mode and resolved registered receiving domain. Public-suffix normalization uses the working image's parse-domain dependency and is checked on co.uk before collection.

Receiver evidence is intentionally conservative. Supported URL sinks require an absolute HTTP(S)/WS(S) URL or a protocol-relative URL. Body/header sinks require an absolute URL in the recorded sink argument zero. Ambiguous and relative destinations remain unresolved. They are never replaced by a script filename. Cookie writes are storage events, not asserted network transmissions. These choices differ from the released postprocessor's broader fallback rules and mean that network results are a documented subset of the paper's all-sink measurements. Unresolved/storage counts must accompany every interpretation. Missing flows may make a resolved receiver's observed vector incomplete.

## Entropy reference and classification

Pinned source: https://github.com/soumboussaha/FP-tracer/tree/5b98f2f03a2706ce51b081eb139210d97192a331

Files: Data-set/Entropy.csv and Postprecessing/Donothing scan analysis.ipynb. Reference hashes are in reference/source_hashes.json. Primary paper: https://petsymposium.org/popets/2024/popets-2024-0092.pdf

The actual browser-fingerprint population for computing joint entropy is not released. Therefore no new population entropy is estimated from the six VM/browser configurations. Only matching combinations receive published joint entropy. No summing individual entropies, substring subset matching or missing=zero substitution is used.

Primary lookup canonicalizes attribute order and duplicates while preserving case. Case folding is a separate sensitivity analysis. Conflicting values for an equivalence class would be excluded rather than silently choosing a first value.

The released notebook's cell 38 uses right-closed intervals with edges 0, 0.154098186, 0.442675059, 0.596961491, 0.705353706, 0.832438884, 0.988612233 and labels Negligible1, Negligible2, Low, Medium, High, very high. The original pd.cut excludes zero. Our tables show zero explicitly as Zero entropy and retain Above original range separately. The optional verifier executes that unchanged cell and checks all reference rows.

Default sensitivity shifts all internal cutpoints by -0.05 to +0.05 in 0.01 increments and each cutpoint individually by +/-0.01 and +/-0.02. The outer endpoints stay fixed. This is a sensitivity range, not a calibrated confidence interval or a claim that shifted thresholds are more correct.

Notebook cell 44 case-folds names and fills unmatched entropy with zero. Our output reports how many observations would be subject to such zero imputation, while keeping unknowns unknown. This documents a released analysis step, not proof that every result in the paper used the same fallback.

The high-category possible/present indicators concern only known and unknown combinations within observed resolved receiver pairs. They do not bound real-world tracking, unresolved receivers, implicit flows or unobserved attributes. If lookup coverage is poor, a defensible conclusion is that severity comparisons are limited by release coverage.

## Reference-only extension

Compare CSV-row and unique-attribute-set weighting to reveal multiplicity effects. Repeated CSV entries are not independent people.

For attribute removal, pair only observed full/reduced sets and use the difference in raw entropy bits. Report how many possible removals have a matching subset, per attribute. Do not rank attributes universally from conditional contexts with unequal coverage. The conditional-entropy interpretation requires a common underlying population/estimator, which cannot be verified from the release. Changes in normalized entropy can differ from changes in raw information.

## Reporting

Aggregate repeated measurements within websites before describing between-website patterns. Show all repetitions and failure counts. With two selected sites per country, report website case differences and sector/operator limitations. Avoid national prevalence estimates, causal explanations based on country, and treating dozens of log messages or repeats as independent websites. A stable null result or a clear artifact-coverage limitation is still useful if demonstrated carefully.
