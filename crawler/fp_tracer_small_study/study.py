#!/usr/bin/env python3
"""Small controlled FP-Tracer study. Uses an existing working Docker image."""
import argparse
import datetime as dt
import hashlib
import json
import os
import platform
import random
import re
import subprocess
import sys
import threading
import time
import zipfile
from pathlib import Path

from adapter import make_adapter
from analysis import analyze_session, reference_analysis, ROOT

VERSION='1.0.0'
PATCH_MARKER='tryConsentClick'  # our accept/reject click patch must be present in the crawler used
ORDERS={
 'electronics':(('acceptAll','rejectAll','doNothing'),('rejectAll','doNothing','acceptAll'),('doNothing','acceptAll','rejectAll')),
 'general_retail':(('acceptAll','doNothing','rejectAll'),('doNothing','rejectAll','acceptAll'),('rejectAll','acceptAll','doNothing'))
}
SNAPSHOT_JS=r'''
const fs=require('fs'),path=require('path'),crypto=require('crypto');
const files={};
for(const p of ['crawls/fingerprinting-crawl.js','config.js','common-functions/browser.js','common-functions/profile.js','package.json','package-lock.json','Dockerfile','runWithAutoRestart.sh']){
 const full=path.resolve('/app',p);if(fs.existsSync(full))files[p]=fs.readFileSync(full,'utf8');
}
const hashes={};
for(const p of ['bin/browser-profiles/accept-all-crawl.zip','bin/browser-profiles/reject-all-crawl.zip','bin/browser-profiles/do-nothing-crawl.zip',process.env.CONSENTSCAN_e || 'firefox/firefox']){
 const full=path.resolve('/app',p);if(fs.existsSync(full))hashes[p]=crypto.createHash('sha256').update(fs.readFileSync(full)).digest('hex');
}
console.log(JSON.stringify({files,hashes,node:process.version,platform:process.platform,architecture:process.arch,foxhound:process.env.CONSENTSCAN_e,resolver:fs.readFileSync('/etc/resolv.conf','utf8')}));
'''


def utc():return dt.datetime.now(dt.timezone.utc).isoformat()


def kit_hashes():
    return {name:hashlib.sha256((ROOT/name).read_bytes()).hexdigest() for name in ('study.py','adapter.py','analysis.py','extract.mjs')}


def session_path(value):
    return Path((ROOT/'latest_session.txt').read_text().strip()).resolve() if value=='latest' else Path(value).resolve()


def save_json(path,value):
    path=Path(path);tmp=path.with_suffix(path.suffix+'.tmp')
    tmp.write_text(json.dumps(value,indent=2)+'\n',encoding='utf-8');tmp.replace(path)


def read_sites(path):
    sites=json.loads(Path(path).read_text(encoding='utf-8'))
    ids=set();domains=set()
    for site in sites:
        if not re.fullmatch(r'[A-Za-z0-9_-]+',site['site_id']):raise ValueError('Unsafe site_id')
        if site['site_id'] in ids or site['domain'] in domains:raise ValueError('Duplicate site_id/domain')
        ids.add(site['site_id']);domains.add(site['domain'])
        if site['sector'] not in ORDERS:raise ValueError('Expected electronics or general_retail sector')
        if not site['urls'] or not all(isinstance(u,str) and u.startswith(('https://','http://')) for u in site['urls']):raise ValueError('Plan needs absolute HTTP(S) URLs')
    return sites


def schedule(sites,repetitions,seed):
    jobs=[]
    for repetition in range(1,repetitions+1):
        ordered=list(sites);random.Random(seed+repetition).shuffle(ordered)
        for site in ordered:
            order=list(ORDERS[site['sector']][(repetition-1)%3])
            job={**site,'repetition':repetition,'order':order,'job_id':'r'+str(repetition)+'-'+site['site_id'],'scope':'fixed_url_plan','status':'pending'}
            job['directory']='jobs/'+job['job_id'];jobs.append(job)
    return jobs


def cli(args,command,**kwargs):
    return subprocess.run(args.docker+command,check=True,text=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE,**kwargs)


def mounts(session,jobdir=None):
    result=['-v',str(ROOT)+':/app/fp-study:ro','-v',str(session/'control'/'fingerprinting-crawl.js')+':/app/crawls/fingerprinting-crawl.js:ro']
    if jobdir:result+=['-v',str(jobdir)+':/app/output']
    return result


def capture(args,session,image_id):
    snapshot=json.loads(cli(args,['run','--rm','--entrypoint','node',image_id,'-e',SNAPSHOT_JS]).stdout)
    save_json(session/'image-source-snapshot.json',snapshot)
    image_code=snapshot['files'].get('crawls/fingerprinting-crawl.js')
    if not image_code:raise ValueError('Working image does not contain /app/crawls/fingerprinting-crawl.js')
    code=image_code;source='image'
    crawler=getattr(args,'crawler',None)
    if crawler:
        crawler_path=Path(crawler).expanduser().resolve()
        if not crawler_path.is_file():raise ValueError('--crawler file not found: '+str(crawler_path))
        code=crawler_path.read_text(encoding='utf-8');source=str(crawler_path)
    if not getattr(args,'allow_unpatched',False) and PATCH_MARKER not in code:
        raise ValueError('The crawler source ('+source+') lacks our consent-click patch ('+PATCH_MARKER+'). Pass --crawler <path to the patched crawls/fingerprinting-crawl.js> or rebuild the image. No live crawl was started.')
    (session/'crawler-source-used.txt').write_text('source: '+source+'\nsha256: '+hashlib.sha256(code.encode()).hexdigest()+'\nimage copy identical: '+str(code==image_code)+'\nimage copy has patch: '+str(PATCH_MARKER in image_code)+'\n',encoding='utf-8')
    if code!=image_code:print('NOTE: crawler source differs from the copy inside the image; using '+source+'. Other files (config, browser profiles) still come from the image.',flush=True)
    adapted=make_adapter(code)
    (session/'control'/'fingerprinting-crawl.js').write_text(adapted,encoding='utf-8')
    save_json(session/'control'/'adapter-metadata.json',{'version':VERSION,'original_source':source,'original_sha256':hashlib.sha256(code.encode()).hexdigest(),'adapted_sha256':hashlib.sha256(adapted.encode()).hexdigest(),'changes':['fixed URL plans instead of per-run random discovery','counterbalanced consent ordering','record and continue after per-profile errors','click audit and end-of-visit evidence'],'scope':'Original orchestration tail replaced; original scan helpers retained. Inspect image-source-snapshot.json for colleague modifications.'})
    for command,name in [(['run','--rm']+mounts(session)+['--entrypoint','node',image_id,'--check','/app/crawls/fingerprinting-crawl.js'],'adapter-syntax-check.txt'),(['run','--rm','-v',str(ROOT)+':/app/fp-study:ro','--entrypoint','node',image_id,'/app/fp-study/extract.mjs','--selftest'],'extractor-selftest.txt')]:
        (session/name).write_text(cli(args,command).stdout,encoding='utf-8')


def metadata(args,session,image):
    save_json(session/'docker-image.json',image)
    save_json(session/'host.json',{'recorded_at':utc(),'python':sys.version,'platform':platform.platform(),'cpu_count':os.cpu_count(),'vantage_label':args.vantage_label,'image_id':image['Id']})
    repo=Path(args.repo).resolve()
    for command,name in [(['git','rev-parse','HEAD'],'git-commit.txt'),(['git','status','--short'],'git-status.txt'),(['git','diff','HEAD','--binary'],'source.patch')]:
        p=subprocess.run(command,cwd=repo,text=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        (session/name).write_text(p.stdout if p.returncode==0 else 'Unavailable: '+p.stderr,encoding='utf-8')
    (session/'docker-version.txt').write_text(cli(args,['version']).stdout,encoding='utf-8')


def bundle(session):
    archive=session.parent/(session.name+'.zip')
    with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED) as z:
        for p in sorted(session.rglob('*')):
            if p.is_file():z.write(p,session.name+'/'+p.relative_to(session).as_posix())
        for name in ('study.py','adapter.py','analysis.py','extract.mjs','plots.py','README.md','METHODS.md','AI_AND_CONTRIBUTIONS.md','verify_original_baseline.py','sites.json','requirements-analysis.txt'):
            p=ROOT/name
            if p.exists():z.write(p,'reproduction/'+name)
        for p in (ROOT/'reference').glob('*'):
            if p.is_file():z.write(p,'reproduction/reference/'+p.name)
    return archive


def stream_job(args,command,log_path,container_name,minutes):
    started=time.monotonic()
    with log_path.open('w',encoding='utf-8') as log:
        log.write('COMMAND '+json.dumps(args.docker+command)+'\n');log.flush()
        p=subprocess.Popen(args.docker+command,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,errors='replace',bufsize=1)
        def pump():
            for line in p.stdout:
                log.write(line);log.flush()
                if any(word in line for word in ('Doing ','Error','error','Finished','Write successful','Starting worker','study scan')):
                    print('  '+line.rstrip()[:260],flush=True)
        thread=threading.Thread(target=pump,daemon=True);thread.start()
        try:
            rc=p.wait(timeout=minutes*60);thread.join(timeout=5)
            return rc,time.monotonic()-started
        except (subprocess.TimeoutExpired,KeyboardInterrupt):
            try:subprocess.run(args.docker+['stop','--time','5',container_name],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=15)
            except subprocess.TimeoutExpired:pass
            if p.poll() is None:p.kill()
            p.wait();thread.join(timeout=5)
            raise


def run(args):
    if not args.no_sudo:subprocess.run(['sudo','-v'],check=True)
    if args.repetitions<1:raise ValueError('At least one repetition is required')
    if args.resume:
        session=session_path(args.resume);state=json.loads((session/'session.json').read_text())
        image_id=state['image_id'];cli(args,['image','inspect',image_id])
        if state['kit_version']!=VERSION:raise ValueError('Resume requires the same runner version')
        if kit_hashes()!=state['kit_hashes']:raise ValueError('Runner files changed since session creation. Use a separate study session.')
        if args.dns and args.dns!=state['dns']:raise ValueError('DNS changes require a separate study session')
        args.dns=state['dns'];args.timeout_minutes=state['timeout_minutes']
        for job in state['jobs']:
            if job['status']=='running':
                name='fpts-'+state['session_id'].replace('study-','').lower()+'-'+job['job_id'].lower()
                if cli(args,['ps','-q','--filter','name=^/'+name+'$']).stdout.strip():raise ValueError('Previous job still running in container '+name)
                job['status']='interrupted';job['error']='Previous runner ended before job finalization. Retained without automatic retry.'
        save_json(session/'session.json',state)
        if not (session/'extractor-selftest.txt').exists():raise ValueError('Preflight did not finish for this session. Inspect saved source and start a new session after adaptation.')
        print('Resuming pending jobs only. Finished and failed attempts are retained.',flush=True)
    else:
        sites=read_sites(args.sites)
        image=json.loads(cli(args,['image','inspect',args.image or 'fingerprint-consent-docker']).stdout)[0]
        image_id=image['Id']
        stamp=dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
        session=(ROOT/'results'/('study-'+stamp)).resolve();session.mkdir(parents=True,exist_ok=False);(session/'control').mkdir()
        state={'session_id':session.name,'kit_version':VERSION,'kit_hashes':kit_hashes(),'created_at':utc(),'image_id':image_id,'dns':args.dns,'timeout_minutes':args.timeout_minutes,'scope':'fixed page plans; homepages only in supplied plan','seed':args.seed,'sites':sites,'repetitions':args.repetitions,'jobs':schedule(sites,args.repetitions,args.seed)}
        save_json(session/'session.json',state)
        print('Session and compatibility records: '+str(session),flush=True)
        metadata(args,session,image)
        print('Checking a copy of the working image crawler. The image and repository are not edited.',flush=True)
        capture(args,session,image_id)
        (ROOT/'latest_session.txt').write_text(str(session)+'\n')
    print('Results: '+str(session),flush=True)
    print(str(len(state['sites']))+' websites; '+str(state['repetitions'])+' repetitions; '+str(len(state['jobs']))+' domain jobs; 3 profiles per job.',flush=True)
    started=0;interrupted=False
    for position,job in enumerate(state['jobs'],1):
        if job['status']!='pending':continue
        if args.max_jobs is not None and started>=args.max_jobs:break
        started+=1;jobdir=session/job['directory'];jobdir.mkdir(parents=True,exist_ok=False)
        name='fpts-'+state['session_id'].replace('study-','').lower()+'-'+job['job_id'].lower()
        command=['run','--rm','--name',name,'--init','--shm-size=1g']
        for server in args.dns:command+=['--dns',server]
        command+=mounts(session,jobdir)+['-e','FP_STUDY_JOB=/app/output/job.json','-e','FP_STUDY_EVIDENCE=/app/output/evidence','--entrypoint','npm',image_id,'run','consentscan','--','-m','fingerprinting','-u',job['domain'],'-c','1','-o','output/results.json','-v']
        job['started_at']=utc();job['status']='running';save_json(jobdir/'job.json',job);save_json(session/'session.json',state)
        print('\n['+str(position)+'/'+str(len(state['jobs']))+'] '+job['job_id']+' '+job['domain']+' order='+','.join(job['order']),flush=True)
        try:
            rc,elapsed=stream_job(args,command,jobdir/'crawl.log',name,args.timeout_minutes)
            job['returncode']=rc;job['elapsed_seconds']=round(elapsed,2)
            if rc!=0:raise RuntimeError('Crawler process exit code '+str(rc))
            if not (jobdir/'results.json').exists():raise RuntimeError('Crawler produced no results.json')
            extract_cmd=['run','--rm','-v',str(ROOT)+':/app/fp-study:ro','-v',str(jobdir)+':/app/output','--entrypoint','node',image_id,'/app/fp-study/extract.mjs','/app/output/results.json','/app/output/job.json','/app/output/extracted.json']
            p=cli(args,extract_cmd);(jobdir/'extraction.log').write_text(p.stdout+p.stderr,encoding='utf-8')
            ex=json.loads((jobdir/'extracted.json').read_text())
            job['status']='finished' if all(p['complete'] for p in ex['profiles']) else 'scan_errors'
            print('  Completed profiles: '+str(sum(p['complete'] for p in ex['profiles']))+'/3',flush=True)
        except subprocess.TimeoutExpired:
            job['status']='timeout';job['error']='Exceeded per-job timeout. No automatic retry.'
        except KeyboardInterrupt:
            job['status']='interrupted';job['error']='Interrupted by user. No automatic retry.';interrupted=True
        except Exception as e:
            job['status']='failed';job['error']=str(e);print('  Failed: '+str(e),flush=True)
        finally:
            job['ended_at']=utc();save_json(session/'session.json',state)
        if interrupted:break
        # Produce usable partial reports and archives after every round.
        if position%len(state['sites'])==0:
            print('Round report: '+str(analyze_session(session)),flush=True)
            print('Partial archive: '+str(bundle(session)),flush=True)
    print('\nAnalysis: '+str(analyze_session(session)),flush=True)
    print('UPLOAD THIS FILE: '+str(bundle(session)),flush=True)
    print('Review screenshots, click audits and consent-state evidence before marking validation.csv entries valid.',flush=True)
    return 130 if interrupted else 0


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest='command',required=True)
    p=sub.add_parser('run',help='Collect all three consent profiles using the working image')
    default_crawler=ROOT.parent/'crawls'/'fingerprinting-crawl.js'
    p.add_argument('--crawler',default=str(default_crawler) if default_crawler.is_file() else None,help='Patched crawls/fingerprinting-crawl.js to adapt (default: ../crawls/ next to this folder, else the copy inside the image)')
    p.add_argument('--allow-unpatched',action='store_true',help='Skip the check that the consent-click patch is present')
    p.add_argument('--image',default=None);p.add_argument('--sites',default=str(ROOT/'sites.json'))
    p.add_argument('--repetitions',type=int,default=3);p.add_argument('--seed',type=int,default=42)
    p.add_argument('--resume');p.add_argument('--max-jobs',type=int)
    p.add_argument('--timeout-minutes',type=float,default=12)
    p.add_argument('--dns',action='append',default=[],help='Optional explicit resolver. Default retains the working network settings.')
    p.add_argument('--no-sudo',action='store_true');p.add_argument('--repo',default='.')
    p.add_argument('--vantage-label',default='Not supplied. Same host used for all supplied site groups.')
    for name in ('analyze','reference'):
        p=sub.add_parser(name)
        p.add_argument('--shifts',default=None,help='Comma-separated shifts, e.g. --shifts=-0.02,0,0.02')
        if name=='analyze':p.add_argument('--session',required=True)
        else:p.add_argument('--out',default=str(ROOT/'reference_analysis'))
    p=sub.add_parser('plot');p.add_argument('--analysis',required=True)
    args=parser.parse_args()
    try:
        if args.command=='run':args.docker=['docker'] if args.no_sudo else ['sudo','docker'];return run(args)
        if args.command=='plot':
            from plots import plot_all
            plot_all(session_path('latest')/'analysis' if args.analysis=='latest' else Path(args.analysis));return 0
        shifts=[float(x) for x in args.shifts.split(',')] if args.shifts else None
        if args.command=='reference':print(reference_analysis(args.out,shifts))
        else:print(analyze_session(session_path(args.session),shifts))
        return 0
    except subprocess.CalledProcessError as e:
        print('Command failed: '+str(e.cmd)+'\n'+(e.stderr or ''),file=sys.stderr);return 1
    except Exception as e:
        print('ERROR: '+str(e),file=sys.stderr);return 1


if __name__=='__main__':sys.exit(main())
