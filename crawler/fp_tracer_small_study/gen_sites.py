#!/usr/bin/env python3
"""Append our country lists to the kit's sites.json -> sites_extended.json.

usage: python3 gen_sites.py [LISTS_DIR] [BASE_SITES] [OUT]
  LISTS_DIR  folder with spain.txt, germany.txt, sweden.txt (default: .)
  BASE_SITES the kit's sites.json (default: sites.json)
  OUT        output file (default: sites_extended.json)

The kit only knows two sectors (electronics, general_retail), so every extra
site is mapped to one of them. Domains already in BASE_SITES are skipped.
"""
import json
import re
import sys
from pathlib import Path

LISTS = Path(sys.argv[1] if len(sys.argv) > 1 else '.')
BASE = Path(sys.argv[2] if len(sys.argv) > 2 else 'sites.json')
OUT = Path(sys.argv[3] if len(sys.argv) > 3 else 'sites_extended.json')

COUNTRY_CODE = {'spain': 'ES', 'germany': 'DE', 'sweden': 'SE'}
ELECTRONICS = {
    'mediamarkt.es', 'fnac.es', 'worten.es',
    'saturn.de', 'notebooksbilliger.de', 'cyberport.de',
    'elgiganten.se', 'komplett.se', 'webhallen.com', 'inet.se', 'netonnet.se',
}

sites = json.loads(BASE.read_text(encoding='utf-8'))
domains = {s['domain'] for s in sites}
ids = {s['site_id'] for s in sites}

for country, code in COUNTRY_CODE.items():
    path = LISTS / (country + '.txt')
    if not path.exists():
        print('missing list:', path)
        continue
    for domain in path.read_text(encoding='utf-8').split():
        domain = domain.strip().lower()
        if domain in domains:
            print('already in ' + BASE.name + ':', domain)
            continue
        site_id = code + '-' + re.sub(r'[^A-Za-z0-9]+', '_', domain)
        if site_id in ids:
            raise SystemExit('duplicate site_id ' + site_id)
        sites.append({
            'site_id': site_id,
            'country': code,
            'sector': 'electronics' if domain in ELECTRONICS else 'general_retail',
            'domain': domain,
            'urls': ['https://www.' + domain + '/'],
        })
        domains.add(domain)
        ids.add(site_id)

OUT.write_text(json.dumps(sites, indent=1, ensure_ascii=False) + '\n', encoding='utf-8')
print(len(sites), 'sites ->', OUT)
