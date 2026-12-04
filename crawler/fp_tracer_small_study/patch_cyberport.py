#!/usr/bin/env python3
"""Add exact-text selectors for cyberport.de ("Einverstanden" / "Nicht einverstanden")."""
import shutil
import subprocess
import sys
from pathlib import Path

ACCEPT_OLD = "            acceptAll: [\n"
ACCEPT_NEW = "            acceptAll: [\n                'text=\"Einverstanden\"', 'button:text-is(\"Einverstanden\")',\n"
REJECT_OLD = "            rejectAll: [\n"
REJECT_NEW = "            rejectAll: [\n                'text=\"Nicht einverstanden\"', 'button:text-is(\"Nicht einverstanden\")',\n"


def main():
    here = Path(__file__).resolve().parent
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else here.parent / 'crawls' / 'fingerprinting-crawl.js'
    path = path.expanduser().resolve()
    src = path.read_text(encoding='utf-8')
    if 'Nicht einverstanden' in src:
        print('Already patched:', path)
        return 0
    if src.count(ACCEPT_OLD) != 1 or src.count(REJECT_OLD) != 1:
        print('Cannot patch: expected extra-selector lists not found exactly once (%d, %d).' % (src.count(ACCEPT_OLD), src.count(REJECT_OLD)))
        return 1
    out = src.replace(ACCEPT_OLD, ACCEPT_NEW).replace(REJECT_OLD, REJECT_NEW)
    shutil.copy2(path, str(path) + '.bak4')
    path.write_text(out, encoding='utf-8')
    try:
        check = subprocess.run(['node', '--check', str(path)], capture_output=True, text=True)
    except FileNotFoundError:
        print('Patched', path, '(node not found, syntax not checked).')
        return 0
    if check.returncode != 0:
        shutil.copy2(str(path) + '.bak4', path)
        print('Syntax check failed, restored the original:\n' + check.stderr)
        return 1
    print('Patched', path, '(backup: ' + str(path) + '.bak4). Syntax OK.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
