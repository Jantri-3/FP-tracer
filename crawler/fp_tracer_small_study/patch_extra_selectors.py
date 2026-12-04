#!/usr/bin/env python3
"""Add extra consent-button selectors (power.se, cdon.se) to our patched crawler."""
import re
import shutil
import subprocess
import sys
from pathlib import Path

WRAPPER = r'''
    // --- extra consent selectors (patch_extra_selectors.py) ---
    let consentPanelOpened = new WeakSet()
    let clickConsentIn = async (frame, sel) => {
        const el = await frame.$(sel)
        if (!el) { return false }
        if (!(await el.isVisible())) { return false }
        try {
            await el.click({ timeout: 3000 })
        } catch (clickErr) {
            logging.logVerbose('- normal click failed for ' + sel + ' (' + String(clickErr).split('\n')[0] + ')', worker)
            await el.evaluate(node => node.click())
        }
        logging.logVerbose('- Clicked consent button (' + sel + ')', worker)
        return true
    }
    let tryConsentClick = async (page, mode) => {
        const base = await tryConsentClickBase(page, mode)
        if (base) { return base }
        const extra = {
            acceptAll: [
                'button:has-text("Acceptera alla")', '[role="button"]:has-text("Acceptera alla")', 'a:has-text("Acceptera alla")',
            ],
            rejectAll: [
                'button:has-text("Endast nödvändiga")', '[role="button"]:has-text("Endast nödvändiga")', 'a:has-text("Endast nödvändiga")',
                'button:has-text("Avvisa alla")', 'button:has-text("Neka alla")', 'button:has-text("Avvisa")',
            ],
        }[mode] || []
        const panelReject = [
            'button:has-text("Avvisa alla")', 'button:has-text("Neka alla")', 'button:has-text("Neka")',
            'button:has-text("Endast nödvändiga")', 'button:has-text("Spara och stäng")', 'button:has-text("Spara")',
        ]
        const opener = ['button:has-text("Mer information")', 'a:has-text("Mer information")', 'button:has-text("Anpassa")']
        for (const frame of page.frames()) {
            for (const sel of extra) {
                try { if (await clickConsentIn(frame, sel)) { return sel } }
                catch (e) { logging.logVerbose('- extra selector error (' + sel + '): ' + String(e).split('\n')[0], worker) }
            }
        }
        if (mode === 'rejectAll') {
            if (consentPanelOpened.has(page)) {
                for (const frame of page.frames()) {
                    for (const sel of panelReject) {
                        try { if (await clickConsentIn(frame, sel)) { return 'panel > ' + sel } }
                        catch (e) { logging.logVerbose('- panel selector error (' + sel + '): ' + String(e).split('\n')[0], worker) }
                    }
                }
            } else {
                for (const frame of page.frames()) {
                    for (const sel of opener) {
                        try {
                            if (await clickConsentIn(frame, sel)) {
                                consentPanelOpened.add(page)
                                await new Promise(resolve => setTimeout(resolve, 1500))
                                return undefined
                            }
                        } catch (e) { logging.logVerbose('- opener error (' + sel + '): ' + String(e).split('\n')[0], worker) }
                    }
                }
            }
        }
        return undefined
    }
    // --- end extra consent selectors ---

'''


def main():
    here = Path(__file__).resolve().parent
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else here.parent / 'crawls' / 'fingerprinting-crawl.js'
    path = path.expanduser().resolve()
    src = path.read_text(encoding='utf-8')
    if 'tryConsentClickBase' in src:
        print('Already patched:', path)
        return 0
    defs = list(re.finditer(r'(?:(?:let|const|var)\s+tryConsentClick\s*=\s*async\s*\(|async\s+function\s+tryConsentClick\s*\()', src))
    anchors = list(re.finditer(r'^([ \t]*)(?:let|const|var)\s+registerConsentMonitoring\s*=', src, re.M))
    if len(defs) != 1 or len(anchors) != 1:
        print('Cannot patch safely: found %d tryConsentClick definitions and %d registerConsentMonitoring anchors (need 1 and 1).' % (len(defs), len(anchors)))
        print('Send me the lines around "tryConsentClick" in', path)
        return 1
    d, a = defs[0], anchors[0]
    if d.start() > a.start():
        print('tryConsentClick is defined after registerConsentMonitoring; unexpected layout, not patching.')
        return 1
    line_start = src.rfind('\n', 0, d.start()) + 1
    if src[line_start:d.start()].strip() == '' and len(src[line_start:d.start()]) != len(a.group(1)):
        print('tryConsentClick and registerConsentMonitoring are at different nesting levels, not patching.')
        return 1
    renamed = d.group(0).replace('tryConsentClick', 'tryConsentClickBase')
    out = src[:d.start()] + renamed + src[d.end():a.start()] + WRAPPER.lstrip('\n') + src[a.start():]
    shutil.copy2(path, str(path) + '.bak2')
    path.write_text(out, encoding='utf-8')
    try:
        check = subprocess.run(['node', '--check', str(path)], capture_output=True, text=True)
    except FileNotFoundError:
        print('Patched', path, '(backup: ' + str(path) + '.bak2). node not found on this machine, syntax not checked here.')
        return 0
    if check.returncode != 0:
        shutil.copy2(str(path) + '.bak2', path)
        print('Syntax check failed, restored the original:\n' + check.stderr)
        return 1
    print('Patched', path, '(backup: ' + str(path) + '.bak2). Syntax OK.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
