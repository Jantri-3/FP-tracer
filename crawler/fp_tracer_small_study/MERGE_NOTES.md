# Merge notes (our patched crawler + this study kit)

- Unzip next to the crawler: ~/FP-tracer/crawler/fp_tracer_small_study/ (cd crawler first).
- study.py now adapts OUR patched file: by default ../crawls/fingerprinting-crawl.js (next to this folder),
  or --crawler PATH. It refuses to start if the file lacks the consent-click patch (tryConsentClick)
  and records the file used in <session>/crawler-source-used.txt. The adapted copy is mounted over
  /app/crawls/fingerprinting-crawl.js, so no image rebuild is needed for crawler edits (config.js and
  profiles still come from the image).
- Changes vs the original kit: analysis.py report notice now counts sites/markets instead of
  saying "Two websites per market"; added gen_sites.py, merge_results.py, lists/, sites_extended.json.
- sites.json = colleague's 6 sites. sites_extended.json = those + our 30 (sector mapped to the
  kit's two sectors; mediamarkt.de and cdon.se not duplicated).

Run (from ~/FP-tracer/crawler):
  python3 fp_tracer_small_study/study.py run --max-jobs 0 --repetitions 1 --repo ~/FP-tracer     # preflight only
  python3 fp_tracer_small_study/study.py run --repo ~/FP-tracer --max-jobs 6                      # first round, 6 colleague sites
  python3 fp_tracer_small_study/study.py run --repo ~/FP-tracer --sites fp_tracer_small_study/sites_extended.json --vantage-label "my PC, WSL2, Madrid"
Combine with older crawls:
  python3 fp_tracer_small_study/merge_results.py combined.csv --legacy output --lists fp_tracer_small_study/lists \
     --sites fp_tracer_small_study/sites_extended.json fp_tracer_small_study/results/study-<stamp>
