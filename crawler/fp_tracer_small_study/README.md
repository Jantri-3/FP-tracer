# FP-Tracer: small consent study and offline entropy analysis

Use the existing working image `fingerprint-consent-docker`. No rebuild or new browser installation is needed. The runner and CSV/HTML analysis use Python's standard library. Optional figures and original-notebook verification use the separate requirements file.

## What this package does

- Six commerce websites: electronics and broad retail in Spain, Germany and Sweden.
- Three repetitions, each with accept-all, reject-all and do-nothing: 18 domain jobs and 54 profile scans.
- The supplied plan measures **one homepage per website**, with the working image's original first-page dwell setting. This scope is smaller than the original five-page crawl. It does not support a claim about fingerprinting that only executes on deeper pages.
- Fixed URL plans, randomized site order (seed 42), and counterbalanced consent order. Each country sees all six mode permutations over its two sites and three repetitions.
- Every profile uses the existing crawler's fresh copy of its prepared browser profile. Prepared profiles are not assumed to be completely blank: initial site-cookie names are saved in the raw scan and must be reviewed.
- Raw findings, errors, click audits, screenshots, selected consent-cookie evidence, source/version records, per-profile tables and an HTML report.
- Offline threshold sensitivity, unknown-lookup coverage, case-normalization sensitivity and a matched attribute-removal analysis of the released entropy data.

The existing El Corte Inglés result of 215 / 96 / 105 findings is a reported pilot example, not data contained in this package. Its full-page counts are not directly comparable to this homepage-only protocol.

## Start on the working machine

Copy `FP_Tracer_Small_Study.zip` into the `FP-tracer/crawler` directory. Finish existing crawls first. Run each command as one line:

```bash
python3 -m zipfile -e FP_Tracer_Small_Study.zip .
```

Get the first complete round (six websites, three profiles each), then inspect it:

```bash
python3 fp_tracer_small_study/study.py run --image fingerprint-consent-docker --max-jobs 6
```

The default schedule already contains three repetitions. `--max-jobs 6` only stops after the first six jobs. The script asks for sudo normally, checks compatibility, prints progress and creates an upload ZIP automatically. It prints the exact ZIP path at the end.

Continue the remaining two repetitions:

```bash
python3 fp_tracer_small_study/study.py run --resume latest
```

Alternatively, run all 18 jobs without a pause:

```bash
python3 fp_tracer_small_study/study.py run --image fingerprint-consent-docker
```

Use one of the two start workflows, not both on the same intended dataset. Each new `run` creates a separate timestamped session. `latest` refers to the last successfully prepared session on that machine.

At the reported original speed of 5–10 minutes per domain job, six jobs would take about 30–60 minutes and 18 jobs about 90–180 minutes, plus failures. Homepage-only measurement may be faster. There is no measured runtime guarantee for this colleague's image. A per-job timeout of 12 minutes prevents indefinite hanging and is recorded as a failed attempt. Adjust `--timeout-minutes` before creating the session if needed.

The default retains the working machine's DNS. On Erjon's VM, where explicit public resolvers were needed, add `--dns 1.1.1.1 --dns 1.0.0.1` to the initial run command. Resume retains the session's DNS and timeout settings. Rootless Docker users can add `--no-sudo`.

## What changes in the working code

The image and repository are not modified. A copy of `/app/crawls/fingerprinting-crawl.js` is obtained from the actual image, saved and adapted. It is mounted over that path for study containers only. The original scan implementation and its existing Consent-O-Matic/browser fixes above the orchestration tail remain in the copy. The orchestration tail is replaced to pass fixed page lists, rotate profile order and retain later profiles when an earlier profile fails. Click auditing and end-of-visit evidence are added to the page-scan helper.

If the colleague's fixes are in the replaced orchestration tail itself, they need review. Both the complete original source and adapted source are saved. Missing expected functions/anchors fail before any live measurement, and an extractor marker detects whether the controlled adapter actually ran. If compatibility fails, send the session's `image-source-snapshot.json` and error message for adaptation. The original working image is still intact.

The outer auto-restart wrapper is bypassed. Internal crawler retry behavior is retained. No failed domain is automatically replaced or rerun because of its findings. An interrupted job is retained as interrupted; resume runs pending jobs only. If a previous container is still running, resume stops with its name rather than creating overlapping measurements.

## Inspect and validate before drawing conclusions

Open the session's `analysis/report.html`. The raw evidence is under `jobs/JOB_ID/evidence/MODE/`. Each profile has a screenshot and metadata including page title/text, click labels, console consent events and selected consent-cookie evidence. A click shows an attempted interaction, not by itself a successfully enforced consent preference. Absence of a banner is not proof of rejection.

Edit the session's `validation.csv` in a CSV editor. For each measured profile, set `content_review` and `consent_review` to `valid` or `invalid` after checking the evidence; the default is `unreviewed`. For do-nothing, check that no consent action was taken and that the intended page loaded. For accept/reject, inspect action labels and the resulting consent state. Record initial pre-existing cookies, block pages, wrong market versions and evidence failures in `notes`. Reanalysis preserves these reviews. Main interpretation should use validated profiles/pairs.

The first reports are explicitly provisional. Structural completion does not establish successful consent, absence of a CAPTCHA, or that all relevant scripts ran. Failed and missing measurements have blank main count fields; partial raw counts are diagnostic only. Actual URLs are exported. Paired consent comparisons are only computed for complete scans with the same actual URL lists.

## Change the boundaries without crawling again

After data collection, run:

```bash
python3 fp_tracer_small_study/study.py analyze --session latest --shifts=-0.03,-0.02,-0.01,0,0.01,0.02,0.03
```

This changes only classification cutpoints on the same saved data. It does not change the entropy values and does not visit any website. The analysis also varies internal boundaries one at a time by 0.01 and 0.02. Outer boundaries remain fixed and crossing thresholds are rejected.

Key outputs in `analysis/`:

- `profiles.csv`: completed/failed/missing profiles, raw findings and network/storage/unresolved counts.
- `receiver_pairs.csv`: union of distinct sources per website run, consent mode and resolved receiving registered domain; joint-entropy lookup and unknown markers.
- `paired_consent_comparisons.csv`, `site_consent_summary.csv`: within-website repeated consent differences, with structural and manual validation flags.
- `site_threshold_sensitivity.csv`: threshold and case-normalization sensitivity, lookup coverage and high-category uncertainty caused by unknown reference combinations.
- `analysis_metadata.json`, `report.html`: settings, provenance and overview.

The CSV reference is already included and hash-checked. It contains no measurements from the group's new crawls.

## Offline analysis of the authors' actual released data

This can run immediately, even before the crawler finishes:

```bash
python3 fp_tracer_small_study/study.py reference
```

It writes reference threshold sensitivity, observed single-attribute-removal pairs, matching coverage and an audit. The package already includes a computed `reference_analysis/` from that exact command. Run it independently to verify the numbers.

The removal analysis uses differences in **raw entropy bits**, and only where both full and reduced attribute sets are present. Missing subsets are not assigned zero. Interpretation as conditional entropy requires comparable reference populations and estimators; the undisclosed underlying browser population prevents verifying that assumption. The normalized-entropy difference is included as a diagnostic and is not a general marginal-information measure.

## Optional figures and unchanged original-cell verification

These steps need Python 3.11+ and a venv. Keep them separate from the working browser image:

```bash
python3 -m venv fp_tracer_small_study/.venv
```

```bash
fp_tracer_small_study/.venv/bin/python -m pip install -r fp_tracer_small_study/requirements-analysis.txt
```

```bash
fp_tracer_small_study/.venv/bin/python fp_tracer_small_study/verify_original_baseline.py
```

```bash
fp_tracer_small_study/.venv/bin/python fp_tracer_small_study/study.py plot --analysis fp_tracer_small_study/reference_analysis
```

For new crawl figures, use `plot --analysis latest` or pass the actual session's `analysis` path printed by the runner. PNG/PDF/SVG files are written under its `figures/` directory. The optional original-cell check executes unchanged notebook cell 38 on the pinned published CSV. This is not a reproduction of the whole paper.

## Tests and submission

```bash
python3 -m unittest discover -s fp_tracer_small_study/tests -v
```

Tests use synthetic cases explicitly inside the tests. They do not create or claim real crawl results. See `VERIFICATION.md`, `METHODS.md` and `AI_AND_CONTRIBUTIONS.md` for tested scope, scientific limitations and disclosure. The collector's actual live browser run must be performed and validated on the group's machine.

Your two core contributions are (1) a controlled, repeated small consent/country case study and (2) a reproducible sensitivity and coverage analysis of the entropy classification. The matched-removal study is an additional offline extension. Six sites do not establish national prevalence or a causal country effect, and no grade is guaranteed by the site count or scripts.
