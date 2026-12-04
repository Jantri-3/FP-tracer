#!/usr/bin/env python3
"""Fix the cdon.se reject step: use the panel's global "Neka allt" (then "Spara")."""
import shutil
import subprocess
import sys
from pathlib import Path

OLD_LIST = """        const panelReject = [
            'button:has-text("Avvisa alla")', 'button:has-text("Neka alla")', 'button:has-text("Neka")',
            'button:has-text("Endast nödvändiga")', 'button:has-text("Spara och stäng")', 'button:has-text("Spara")',
        ]"""
NEW_LIST = """        const panelReject = [
            'button:has-text("Avvisa alla")', 'button:has-text("Neka alla")', 'button:has-text("Neka allt")',
            'button:has-text("Endast nödvändiga")', 'button:has-text("Spara och stäng")',
        ]"""
OLD_LOOP = """                        try { if (await clickConsentIn(frame, sel)) { return 'panel > ' + sel } }
                        catch (e) { logging.logVerbose('- panel selector error (' + sel + '): ' + String(e).split('\\n')[0], worker) }"""
NEW_LOOP = """                        try {
                            if (await clickConsentIn(frame, sel)) {
                                if (sel.includes('Neka allt')) {
                                    await new Promise(resolve => setTimeout(resolve, 800))
                                    for (const f2 of page.frames()) {
                                        try { if (await clickConsentIn(f2, 'button:has-text("Spara")')) { return 'panel > ' + sel + ' + Spara' } } catch (e2) { }
                                    }
                                }
                                return 'panel > ' + sel
                            }
                        } catch (e) { logging.logVerbose('- panel selector error (' + sel + '): ' + String(e).split('\\n')[0], worker) }"""


def main():
    here = Path(__file__).resolve().parent
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else here.parent / 'crawls' / 'fingerprinting-crawl.js'
    path = path.expanduser().resolve()
    src = path.read_text(encoding='utf-8')
    if 'Neka allt' in src:
        print('Already patched:', path)
        return 0
    if src.count(OLD_LIST) != 1 or src.count(OLD_LOOP) != 1:
        print('Cannot patch: expected text not found exactly once (%d, %d).' % (src.count(OLD_LIST), src.count(OLD_LOOP)))
        return 1
    out = src.replace(OLD_LIST, NEW_LIST).replace(OLD_LOOP, NEW_LOOP)
    shutil.copy2(path, str(path) + '.bak3')
    path.write_text(out, encoding='utf-8')
    try:
        check = subprocess.run(['node', '--check', str(path)], capture_output=True, text=True)
    except FileNotFoundError:
        print('Patched', path, '(node not found, syntax not checked).')
        return 0
    if check.returncode != 0:
        shutil.copy2(str(path) + '.bak3', path)
        print('Syntax check failed, restored the original:\n' + check.stderr)
        return 1
    print('Patched', path, '(backup: ' + str(path) + '.bak3). Syntax OK.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
