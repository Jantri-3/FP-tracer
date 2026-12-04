import contextlib
import csv
import io
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from adapter import make_adapter
from analysis import BOUNDARIES,canonical,classify,bounds,load_reference,lookup_pair,profile_rows,analyze_session
from study import schedule,read_sites
import study


class Classification(unittest.TestCase):
    def test_right_closed_and_zero(self):
        self.assertEqual(classify(0),'Zero entropy')
        self.assertEqual(classify(None),'Unknown')
        self.assertEqual(classify(BOUNDARIES[1]),'Negligible1')
        self.assertEqual(classify(BOUNDARIES[1]+1e-8),'Negligible2')
        self.assertEqual(classify(BOUNDARIES[-1]),'very high')
        self.assertEqual(classify(1),'Above original range')
    def test_shift_does_not_estimate_new_entropy(self):
        score=.71
        self.assertEqual(classify(score),'High')
        self.assertEqual(classify(score,.02),'Medium')
        self.assertEqual(score,.71)
        with self.assertRaises(ValueError):bounds(-.5)
    def test_attribute_order_duplicates_and_case(self):
        self.assertEqual(canonical(['B','A','A']),('A','B'))
        self.assertNotEqual(canonical(['API.x']),canonical(['api.x']))
        self.assertEqual(canonical(['API.x'],True),canonical(['api.x'],True))
    def test_missing_lookup_remains_unknown(self):
        index={('Known',):{'joint_H':0.,'joint_H_n':0.}}
        self.assertEqual(lookup_pair({'sources':['Known']},index),(0.,0.))
        self.assertEqual(lookup_pair({'sources':['Missing']},index),(None,None))
    def test_published_reference(self):
        index,rows,audit=load_reference()
        self.assertEqual(len(rows),15239)
        self.assertEqual(len(index),1501)
        self.assertEqual(audit['conflicting_keys'],0)
        self.assertEqual(index[('Navigator.userAgent',)]['joint_H_n'],.58527465)


class ScheduleAndStatus(unittest.TestCase):
    def test_counterbalance_each_market(self):
        sites=read_sites(ROOT/'sites.json');jobs=schedule(sites,3,42)
        self.assertEqual(len(jobs),18)
        for country in ('ES','DE','SE'):
            orders=[tuple(j['order']) for j in jobs if j['country']==country]
            self.assertEqual(len(set(orders)),6)
        for site in sites:
            js=[j for j in jobs if j['site_id']==site['site_id']]
            self.assertEqual([j['urls'] for j in js],[site['urls']]*3)
            for mode in ('acceptAll','rejectAll','doNothing'):
                self.assertEqual(sorted(j['order'].index(mode) for j in js),[0,1,2])
    def test_missing_and_failed_are_not_zero(self):
        job={'job_id':'a','site_id':'x','country':'ES','sector':'electronics','domain':'example.com','repetition':1,'status':'failed'}
        rows=profile_rows(None,job)
        self.assertTrue(all(r['raw_findings'] is None for r in rows))
        job['status']='scan_errors'
        extracted={'profiles':[{'mode':'acceptAll','complete':False,'findings':0,'errors':['failure']}]}
        row=profile_rows(extracted,job)[0]
        self.assertIsNone(row['raw_findings'])
        self.assertEqual(row['partial_raw_findings'],0)
    def test_zero_in_complete_profile_is_zero(self):
        job={'job_id':'a','site_id':'x','country':'ES','sector':'electronics','domain':'example.com','repetition':1,'status':'finished'}
        row=profile_rows({'profiles':[{'mode':'acceptAll','complete':True,'findings':0,'errors':[]}]},job)[0]
        self.assertEqual(row['raw_findings'],0)
        self.assertTrue(row['structurally_complete'])
    def test_adapter_fails_closed(self):
        with self.assertRaises(ValueError):make_adapter('unrelated code')


class OfflineIntegration(unittest.TestCase):
    def test_manual_reviews_survive_reanalysis(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);job={'job_id':'r1-x','site_id':'x','country':'ES','sector':'electronics','domain':'example.com','repetition':1,'status':'finished','directory':'jobs/r1-x'}
            state={'session_id':'fixture','scope':'synthetic test only','sites':[job],'jobs':[job]}
            (p/'session.json').write_text(json.dumps(state));q=p/job['directory'];q.mkdir(parents=True)
            profiles=[]
            for mode,n in [('acceptAll',3),('rejectAll',1),('doNothing',0)]:
                profiles.append({'mode':mode,'complete':True,'findings':n,'networkFindings':n,'storageFindings':0,'unresolvedFindings':0,'pairCount':0,'sourceNames':[],'errors':[],'pages':[{'actualUrl':'https://example.com/'}]})
            (q/'extracted.json').write_text(json.dumps({'profiles':profiles,'pairs':[]}))
            result=analyze_session(p)
            self.assertEqual(result['complete'],3)
            self.assertEqual(result['validated'],0)
            with (p/'analysis'/'site_consent_summary.csv').open() as f:
                self.assertTrue(all(r['validated_median_raw_difference']=='' for r in csv.DictReader(f)))
            review=(p/'validation.csv').read_text().replace('unreviewed,unreviewed','valid,valid')
            (p/'validation.csv').write_text(review)
            result=analyze_session(p,[0,.02])
            self.assertEqual(result['validated'],3)
            self.assertIn('valid,valid',(p/'validation.csv').read_text())
            with (p/'analysis'/'site_consent_summary.csv').open() as f:
                self.assertEqual([float(r['validated_median_raw_difference']) for r in csv.DictReader(f)],[3,1])


class NodeAdapters(unittest.TestCase):
    node=os.environ.get('CODEX_PRIMARY_RUNTIME_NODE','node')
    def test_actual_upstream_syntax(self):
        code=make_adapter((ROOT/'reference'/'upstream_fingerprinting-crawl.js').read_text())
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'adapted.cjs';p.write_text(code)
            subprocess.run([self.node,'--check',str(p)],check=True,capture_output=True,text=True)
    def test_order_and_error_isolation(self):
        prefix='''
const logging={logAlways(){}};
const calls=[];
let doAcceptAllScan=async(d,urls)=>{calls.push(['acceptAll',urls]);return {errors:[],warnings:[],findings:[1]}};
let doRejectAllScan=async(d,urls)=>{calls.push(['rejectAll',urls]);throw Error('synthetic reject failure')};
let doDoNothingScan=async(d,urls)=>{calls.push(['doNothing',urls]);return {errors:[],warnings:[],findings:[]}};
async function unusedEvidenceHook(){
 const page = await browserContext.newPage()
 let visitPage = async (url, time) => {
  await gotoPage(url)
  await leavePage()
 }
}
doFingerprintingCrawl = async()=>{};
module.exports={};
'''
        source=make_adapter(prefix)
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);job={'job_id':'fixture','urls':['https://example.com/'],'order':['rejectAll','doNothing','acceptAll']}
            (p/'job.json').write_text(json.dumps(job))
            source+='\nmodule.exports.crawlDomain("example.com").then(r=>console.log(JSON.stringify({calls,result:r})));\n'
            (p/'adapter.cjs').write_text(source)
            env=dict(os.environ,FP_STUDY_JOB=str(p/'job.json'))
            output=subprocess.run([self.node,str(p/'adapter.cjs')],check=True,capture_output=True,text=True,env=env)
            data=json.loads(output.stdout)
            self.assertEqual([c[0] for c in data['calls']],job['order'])
            self.assertTrue(all(c[1]==job['urls'] for c in data['calls']))
            self.assertEqual(data['result']['summary']['doNothingFindings'],0)
            self.assertNotIn('rejectAllFindings',data['result']['summary'])
            self.assertEqual(len(data['result']['errors']),1)
    def test_receiver_reconstruction_and_pair_union(self):
        script='''
import assert from 'node:assert/strict';
import {extract,destination} from './extract.mjs';
const reg=h=>h.endsWith('example.com')?'example.com':h.endsWith('receiver.com')?'receiver.com':null;
const job={job_id:'fixture',urls:['https://example.com/']};
const scan={end:'done',errors:[],pages:[{pageLoadEnd:'loaded',actualUrl:'https://example.com/'}],findings:[
 {sink:'fetch.url',str:'https://sub.receiver.com/collect',sources:['Navigator.userAgent','Navigator.userAgent']},
 {sink:'fetch.body',str:'payload',sources:['Screen.width'],sinkOperation:{arguments:['https://receiver.com/collect']}},
 {sink:'document.cookie',str:'x=1; domain=example.com',sources:['Screen.width']},
 {sink:'fetch.url',str:'/relative',loc:'https://script.example.com/',sources:['Screen.width']}
]};
const e=extract([{study:job,acceptAll:scan}],job,reg);
assert.equal(e.profiles[0].networkFindings,2);assert.equal(e.profiles[0].storageFindings,1);assert.equal(e.profiles[0].unresolvedFindings,1);
assert.equal(e.pairs.length,1);assert.deepEqual(e.pairs[0].sources,['Navigator.userAgent','Screen.width']);
assert.equal(e.profiles[1].findings,null);assert.equal(e.profiles[1].complete,false);
assert.equal(destination({sink:'fetch.body',loc:'https://script.example.com/',sinkOperation:{arguments:['/x']}},reg).kind,'unresolved');
assert.throws(()=>extract([{acceptAll:scan}],job,reg));
console.log('Receiver and marker checks passed');
'''
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);(p/'extract.mjs').write_bytes((ROOT/'extract.mjs').read_bytes());(p/'test.mjs').write_text(script)
            subprocess.run([self.node,str(p/'test.mjs')],check=True,capture_output=True,text=True)


class RunnerIntegration(unittest.TestCase):
    def test_collection_loop_archive_and_resume_with_synthetic_backend(self):
        """Test orchestration only. This backend never visits a website."""
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/'kit';root.mkdir();(root/'reference').mkdir()
            for name in ('study.py','adapter.py','analysis.py','extract.mjs','sites.json'):
                (root/name).write_bytes((ROOT/name).read_bytes())
            for name in ('Entropy.csv','upstream_fingerprinting-crawl.js'):
                (root/'reference'/name).write_bytes((ROOT/'reference'/name).read_bytes())
            source=(ROOT/'reference'/'upstream_fingerprinting-crawl.js').read_text()
            def fake_cli(args,cmd,**kwargs):
                if cmd[:2]==['image','inspect']:return SimpleNamespace(stdout=json.dumps([{'Id':'sha256:synthetic-backend'}]),stderr='')
                if cmd==['version']:return SimpleNamespace(stdout='Synthetic Docker backend, not a live runtime',stderr='')
                if '-e' in cmd and study.SNAPSHOT_JS in cmd:return SimpleNamespace(stdout=json.dumps({'files':{'crawls/fingerprinting-crawl.js':source},'hashes':{}}),stderr='')
                if '/app/fp-study/extract.mjs' in cmd and '--selftest' not in cmd:
                    folder=next(x[:-len(':/app/output')] for x in cmd if x.endswith(':/app/output'))
                    job=json.loads((Path(folder)/'job.json').read_text())
                    profiles=[{'mode':m,'complete':True,'findings':0,'networkFindings':0,'storageFindings':0,'unresolvedFindings':0,'pairCount':0,'sourceNames':[],'errors':[],'pages':[{'actualUrl':job['urls'][0]}]} for m in ('acceptAll','rejectAll','doNothing')]
                    (Path(folder)/'extracted.json').write_text(json.dumps({'profiles':profiles,'pairs':[]}))
                return SimpleNamespace(stdout='Synthetic preflight/extraction output',stderr='')
            def fake_stream(args,cmd,log,name,minutes):
                log.write_text('SYNTHETIC TEST ONLY. No network request.');(log.parent/'results.json').write_text('[{}]');return 0,.01
            args=SimpleNamespace(no_sudo=True,docker=['docker'],resume=None,image='working-image',sites=str(root/'sites.json'),repetitions=3,seed=42,repo=str(root),vantage_label='synthetic',dns=[],timeout_minutes=12,max_jobs=1,crawler=None,allow_unpatched=True)
            with patch.object(study,'ROOT',root),patch.object(study,'cli',fake_cli),patch.object(study,'stream_job',fake_stream),contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(study.run(args),0)
                session=Path((root/'latest_session.txt').read_text().strip())
                state=json.loads((session/'session.json').read_text())
                self.assertEqual(sum(j['status']=='finished' for j in state['jobs']),1)
                self.assertTrue((session.parent/(session.name+'.zip')).exists())
                args.resume='latest';self.assertEqual(study.run(args),0)
                state=json.loads((session/'session.json').read_text())
                self.assertEqual(sum(j['status']=='finished' for j in state['jobs']),2)
                self.assertEqual(sum(j['status']=='pending' for j in state['jobs']),16)

class PatchGuard(unittest.TestCase):
    def test_capture_refuses_crawler_without_consent_patch_and_accepts_patched_file(self):
        import tempfile, types
        source=(ROOT/'reference'/'upstream_fingerprinting-crawl.js').read_text()
        def fake(args,cmd,**k):
            if '-e' in cmd:return SimpleNamespace(stdout=json.dumps({'files':{'crawls/fingerprinting-crawl.js':source},'hashes':{}}),stderr='')
            return SimpleNamespace(stdout='ok',stderr='')
        old=study.cli;study.cli=fake
        try:
            with tempfile.TemporaryDirectory() as d:
                d=Path(d);(d/'control').mkdir()
                args=SimpleNamespace(crawler=None,allow_unpatched=False,docker=['docker'])
                with self.assertRaises(ValueError):study.capture(args,d,'img')
                patched=d/'patched.js';patched.write_text(source.replace('let registerConsentMonitoring','let tryConsentClick = async () => {}\nlet registerConsentMonitoring',1))
                args.crawler=str(patched);study.capture(args,d,'img')
                self.assertIn(str(patched),(d/'crawler-source-used.txt').read_text())
        finally:study.cli=old


if __name__=='__main__':unittest.main()
