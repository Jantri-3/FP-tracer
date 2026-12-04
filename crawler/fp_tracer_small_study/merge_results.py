#!/usr/bin/env python3
"""Merge kit sessions (fixed-URL study) and our legacy discovery crawls into one CSV.

usage:
  python3 merge_results.py combined.csv [--legacy DIR] [--lists DIR] [--sites FILE]
         [--legacy-vantage TEXT] SESSION_DIR [SESSION_DIR ...]

  SESSION_DIR     results/study-<stamp> folders made by study.py (run
                  `python3 study.py analyze --session <dir>` first so that
                  analysis/profiles.csv exists). Folders copied from another
                  machine work the same way; the vantage label comes from host.json.
  --legacy DIR    our own crawler/output folder with <domain>_fp.json files
  --lists DIR     folder with spain.txt / germany.txt / sweden.txt (country lookup)
  --sites FILE    the kit's sites.json or sites_extended.json (country + sector lookup)

Rows keep a `design` column. Legacy rows come from a discovery crawl (several
pages, one run, fixed scan order); kit rows are fixed homepage URLs with
counterbalanced order and repetitions. Do not compare raw counts across
designs without looking at the `pages` column.
"""
import argparse
import csv
import json
import sys
from pathlib import Path

MODES = ('acceptAll', 'rejectAll', 'doNothing')
FIELDS = ['source', 'design', 'vantage', 'domain', 'country', 'sector', 'repetition', 'mode',
          'complete', 'pages', 'raw_findings', 'network_findings', 'storage_findings',
          'consent_click', 'validated']
LIST_COUNTRY = {'spain': 'ES', 'germany': 'DE', 'sweden': 'SE'}
TLD_COUNTRY = {'es': 'ES', 'de': 'DE', 'se': 'SE'}


def to_int(value):
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return None


def kit_rows(session, vantage=None):
    session = Path(session)
    profiles = session / 'analysis' / 'profiles.csv'
    if not profiles.exists():
        sys.exit(str(profiles) + ' is missing. Run: python3 study.py analyze --session ' + str(session))
    host = session / 'host.json'
    label = vantage or ''
    if not label and host.exists():
        label = json.loads(host.read_text(encoding='utf-8')).get('vantage_label') or ''
    with profiles.open(encoding='utf-8', newline='') as f:
        for r in csv.DictReader(f):
            clicked = (to_int(r.get('click_events')) or 0) > 0 or str(r.get('cmp', '')).startswith('click:')
            yield {
                'source': session.name, 'design': 'fixed_url_study', 'vantage': label,
                'domain': r['domain'], 'country': r['country'], 'sector': r['sector'],
                'repetition': r['repetition'], 'mode': r['mode'],
                'complete': r['structurally_complete'] == 'True',
                'pages': to_int(r.get('page_records')),
                'raw_findings': to_int(r.get('raw_findings')),
                'network_findings': to_int(r.get('network_findings')),
                'storage_findings': to_int(r.get('storage_findings')),
                'consent_click': clicked,
                'validated': r.get('validated') == 'True',
            }


def lookup(lists, sites):
    table = {}
    if lists:
        for name, code in LIST_COUNTRY.items():
            path = Path(lists) / (name + '.txt')
            if path.exists():
                for domain in path.read_text(encoding='utf-8').split():
                    table[domain.lower()] = (code, '')
    if sites and Path(sites).exists():
        for s in json.loads(Path(sites).read_text(encoding='utf-8')):
            table[s['domain'].lower()] = (s['country'], s['sector'])
    return table


def legacy_rows(directory, table, vantage):
    for path in sorted(Path(directory).glob('*_fp.json')):
        domain = path.name[:-len('_fp.json')]
        try:
            root = json.loads(path.read_text(encoding='utf-8'))[0]
        except Exception as e:
            print('skip ' + path.name + ': ' + str(e), file=sys.stderr)
            continue
        country, sector = table.get(domain.lower()) or (TLD_COUNTRY.get(domain.rsplit('.', 1)[-1], ''), '')
        for mode in MODES:
            scan = root.get(mode)
            if not isinstance(scan, dict):
                continue
            findings = scan.get('findings')
            events = [e for e in (scan.get('consentEvents') or []) if isinstance(e, dict)]
            clicked = str(scan.get('cmp')).startswith('click:') or any(str(e.get('cmp', '')).startswith('click:') for e in events)
            yield {
                'source': 'legacy:' + path.parent.name, 'design': 'discovery_legacy', 'vantage': vantage,
                'domain': domain, 'country': country, 'sector': sector, 'repetition': 1, 'mode': mode,
                'complete': isinstance(findings, list) and bool(scan.get('end')) and not scan.get('errors'),
                'pages': len(scan.get('pages') or []),
                'raw_findings': len(findings) if isinstance(findings, list) else None,
                'network_findings': None, 'storage_findings': None,
                'consent_click': clicked, 'validated': False,
            }


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('out')
    ap.add_argument('sessions', nargs='*')
    ap.add_argument('--legacy')
    ap.add_argument('--lists')
    ap.add_argument('--sites')
    ap.add_argument('--legacy-vantage', default='this PC (WSL2, Docker)')
    args = ap.parse_args()
    rows = []
    for session in args.sessions:
        rows.extend(kit_rows(session))
    if args.legacy:
        rows.extend(legacy_rows(args.legacy, lookup(args.lists, args.sites), args.legacy_vantage))
    rows.sort(key=lambda r: (r['country'] or 'zz', r['domain'], r['design'], str(r['repetition']), r['mode']))
    with open(args.out, 'w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    by = {}
    for r in rows:
        by.setdefault((r['source'], r['design']), set()).add(r['domain'])
    for (source, design), domains in sorted(by.items()):
        print(f'{source:40} {design:16} {len(domains)} sites')
    print(len(rows), 'profile rows ->', args.out)


if __name__ == '__main__':
    main()
