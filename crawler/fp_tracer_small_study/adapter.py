"""Guarded orchestration changes to a COPY of the working image's crawler.

Browser/Consent-O-Matic/profile fixes in that image are retained. No repository
or Docker image is edited. An incompatible source fails before measurement.
"""
import re

PAGE_AUDIT = r'''
        result.studyInitialSiteCookies = (await browserContext.cookies()).filter(c => {
            const d=c.domain.replace(/^\./,'');return domain===d || domain.endsWith('.'+d);
        }).map(c=>({name:c.name,domain:c.domain}));
        result.studyClickEvents = [];
        page.on('console', msg => {
            const text = msg.text();
            if (text.startsWith('__FP_STUDY_CLICK__')) {
                try { result.studyClickEvents.push({time:new Date().toISOString(),frame:msg.location().url, ...JSON.parse(text.slice(18))}); }
                catch (e) { result.warnings.push('Study click audit parse error: '+String(e)); }
            }
        });
        await page.addInitScript(() => {
            document.addEventListener('click', e => {
                const t = e.target && e.target.closest ? e.target.closest('button,[role="button"],a,input') : e.target;
                if (t && t.getAttribute) console.log('__FP_STUDY_CLICK__'+JSON.stringify({
                    text:String(t.innerText || t.value || t.getAttribute('aria-label') || '').trim().slice(0,200),
                    tag:t.tagName, id:t.id || '', trusted:e.isTrusted
                }));
            },true);
        });
'''

EVIDENCE = r'''
            if (process.env.FP_STUDY_EVIDENCE) {
                const fsStudy = require('fs');
                const dirStudy = require('path').join(process.env.FP_STUDY_EVIDENCE, scanProfile);
                fsStudy.mkdirSync(dirStudy,{recursive:true});
                const numberStudy = result.pages.length-1;
                try {
                    await page.screenshot({path:require('path').join(dirStudy,'page-'+numberStudy+'.png'),fullPage:false});
                    const cookieStudy = await browserContext.cookies();
                    const infoStudy = {
                        capturedAt:new Date().toISOString(),url:page.url(),title:await page.title(),
                        textSample:(await page.locator('body').innerText({timeout:3000})).slice(0,3000),
                        cookieNames:cookieStudy.map(c=>c.name),
                        consentCookies:cookieStudy.filter(c=>/consent|optanon|didomi|cmplz|euconsent/i.test(c.name)),
                        clickEvents:result.studyClickEvents,consentEvents:result.consentEvents || []
                    };
                    fsStudy.writeFileSync(require('path').join(dirStudy,'page-'+numberStudy+'.json'),JSON.stringify(infoStudy,null,2));
                } catch(e) { result.warnings.push('Study evidence capture failed: '+String(e)); }
            }
'''

WRAPPER = r'''
doFingerprintingCrawl = async (domain, worker = undefined) => {
    const job = JSON.parse(require('fs').readFileSync(process.env.FP_STUDY_JOB,'utf8'));
    const required=['acceptAll','rejectAll','doNothing'];
    if (!Array.isArray(job.urls) || job.urls.length===0 || !Array.isArray(job.order) ||
        [...job.order].sort().join() !== [...required].sort().join()) throw new Error('Invalid study job');
    const scans={acceptAll:doAcceptAllScan,rejectAll:doRejectAllScan,doNothing:doDoNothingScan};
    const result={domain,errors:[],warnings:[],summary:{},study:job};
    for (const mode of job.order) {
        logging.logAlways('Doing '+mode+' fixed-page study scan',worker);
        try {
            const scan=await scans[mode](domain,job.urls,worker);
            result[mode]=scan;
            const errors=Array.isArray(scan.errors)?scan.errors:[];
            result.warnings.push(...(scan.warnings || []));
            if(errors.length) result.errors.push({mode,msg:'Subscan errors',details:errors});
            else if(Array.isArray(scan.findings)) result.summary[mode+'Findings']=scan.findings.length;
        } catch(e) {
            result[mode]={errors:[{msg:String(e)}],warnings:[],studyFailed:true};
            result.errors.push({mode,msg:'Study scan threw',details:String(e)});
        }
    }
    return result;
};
module.exports={crawlDomain:doFingerprintingCrawl};
'''


def make_adapter(source):
    """Retain the complete scan implementation, replacing its orchestration tail."""
    marker = 'doFingerprintingCrawl = async'
    if source.count(marker) != 1:
        raise ValueError('Expected one doFingerprintingCrawl = async anchor. Send this image\'s crawler source for adaptation; no live crawl was started.')
    prefix = source.split(marker)[0]
    for helper in ('doAcceptAllScan','doRejectAllScan','doDoNothingScan'):
        if not re.search(r'(?:let|const|var)\s+'+helper+r'\s*=',prefix):
            raise ValueError('Working image lacks expected scan helper '+helper)
    page_anchor='const page = await browserContext.newPage()'
    if prefix.count(page_anchor)!=1:
        raise ValueError('Cannot safely install page audit in this version')
    prefix=prefix.replace(page_anchor,page_anchor+PAGE_AUDIT,1)
    pattern=r'(let\s+visitPage\s*=\s*async\s*\(url,\s*time\)\s*=>\s*\{.*?)(\s*await\s+leavePage\(\))'
    if len(re.findall(pattern,prefix,re.S))!=1:
        raise ValueError('Cannot safely install evidence capture in this visitPage implementation')
    prefix=re.sub(pattern,lambda m:m.group(1)+EVIDENCE+m.group(2),prefix,count=1,flags=re.S)
    return prefix+WRAPPER
