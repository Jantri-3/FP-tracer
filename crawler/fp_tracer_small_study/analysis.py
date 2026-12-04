"""Offline analysis. No browser visits and no estimation from the six VM browsers.

Joint entropies are exact lookups in the released reference population only.
Missing matches remain unknown. Units are network receiver pairs and websites,
not independent log messages. Case folding is a separate sensitivity policy.
"""
import csv
import hashlib
import html
import json
import math
import statistics
from collections import Counter, defaultdict
from pathlib import Path

ROOT=Path(__file__).resolve().parent
MODES=('acceptAll','rejectAll','doNothing')
BOUNDARIES=(0.0,0.154098186,0.442675059,0.596961491,0.705353706,0.832438884,0.988612233)
LEVELS=('Negligible1','Negligible2','Low','Medium','High','very high')
ALL_LEVELS=('Zero entropy',)+LEVELS+('Above original range','Unknown')
EXPECTED_CSV_SHA='dcbb9c57192f30198e2b7d1e1670f52ddeabfbc7f633832d9ecb1f58d707c650'


def canonical(sources,casefold=False):
    return tuple(sorted(set(s.casefold() if casefold else s for s in sources if isinstance(s,str) and s)))


def bounds(shift=0.0,edge=None):
    b=list(BOUNDARIES)
    for i in range(1,len(b)-1):
        if edge is None or edge==i:b[i]+=shift
    if not all(a<c for a,c in zip(b,b[1:])):raise ValueError('Thresholds crossed or left their fixed outer interval')
    return b


def classify(score,shift=0.0,edge=None):
    if score is None:return 'Unknown'
    if not math.isfinite(score) or score<0 or score>1:raise ValueError('Invalid normalized entropy')
    if score==0:return 'Zero entropy'
    b=bounds(shift,edge)
    for i,label in enumerate(LEVELS):
        if b[i]<score<=b[i+1]:return label
    return 'Above original range'


def load_reference(path=None,casefold=False,verify=True):
    path=Path(path or ROOT/'reference'/'Entropy.csv')
    raw=path.read_bytes()
    if verify and hashlib.sha256(raw).hexdigest()!=EXPECTED_CSV_SHA:
        raise ValueError('Reference CSV hash differs from the bundled pinned release')
    index={};conflicts=set();rows=[];repeated=0
    with path.open(encoding='utf-8-sig',newline='') as f:
        for row in csv.DictReader(f):
            names=[s.strip() for s in row['Vectors'].split('|') if s.strip()]
            if len(names)!=len(set(names)):repeated+=1
            key=canonical(names,casefold)
            values={k:float(row[k]) for k in ('joint_H','joint_H_n','anon_set')}
            if not all(math.isfinite(v) for v in values.values()):raise ValueError('Nonfinite reference value')
            if not 0<=values['joint_H_n']<=1:raise ValueError('Normalized reference entropy outside [0,1]')
            rows.append((key,values))
            if key in index and any(abs(index[key][k]-values[k])>1e-6 for k in values):conflicts.add(key)
            else:index.setdefault(key,values)
    # Conflicting equivalence classes are not silently resolved by first match.
    for key in conflicts:index.pop(key,None)
    audit={'source_rows':len(rows),'distinct_keys':len(set(k for k,v in rows)),'usable_keys':len(index),'conflicting_keys':len(conflicts),'rows_with_repeated_attribute':repeated,'casefold':casefold,'sha256':hashlib.sha256(raw).hexdigest()}
    return index,rows,audit


def write_csv(path,rows,fields=None):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    fields=fields or (list(rows[0]) if rows else [])
    with path.open('w',encoding='utf-8',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=fields,extrasaction='raise');writer.writeheader()
        for row in rows:
            writer.writerow({k:json.dumps(v,ensure_ascii=False) if isinstance(v,(list,dict,tuple)) else v for k,v in row.items()})


def settings(shifts=None):
    shifts=shifts if shifts is not None else [i/100 for i in range(-5,6)]
    out=[]
    for shift in shifts:
        bounds(shift);out.append(('all',None,shift))
    for edge in range(1,len(BOUNDARIES)-1):
        for shift in (-.02,-.01,.01,.02):
            bounds(shift,edge);out.append(('one',edge,shift))
    return out


def reference_analysis(out,shifts=None):
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    index,rows,audit=load_reference()
    folded,_,fold_audit=load_reference(casefold=True)
    audit['casefold_sensitivity']=fold_audit
    (out/'reference_audit.json').write_text(json.dumps(audit,indent=2)+'\n')
    sweep=[]
    for kind,edge,shift in settings(shifts):
        for unit,values in [('CSV rows',[v for k,v in rows]),('Unique sets',list(index.values()))]:
            counts=Counter(classify(v['joint_H_n'],shift,edge) for v in values)
            changed=sum(classify(v['joint_H_n'],shift,edge)!=classify(v['joint_H_n']) for v in values)
            sweep.append({'setting':kind,'edge':edge,'shift':shift,'unit':unit,'n':len(values),'changed':changed,'changed_fraction':changed/len(values),**{level:counts[level] for level in ALL_LEVELS}})
    write_csv(out/'reference_threshold_sensitivity.csv',sweep)
    matched=[];opportunities=Counter();deltas=defaultdict(list)
    for key,v in index.items():
        if len(key)<2:continue
        for removed in key:
            opportunities[removed]+=1
            subset=tuple(x for x in key if x!=removed)
            if subset not in index:continue
            small=index[subset]
            delta=v['joint_H']-small['joint_H']
            entry={'removed_attribute':removed,'full_set':'|'.join(key),'reduced_set':'|'.join(subset),'raw_H_full':v['joint_H'],'raw_H_reduced':small['joint_H'],'delta_bits':delta,'normalized_H_full':v['joint_H_n'],'normalized_H_reduced':small['joint_H_n'],'normalized_delta':v['joint_H_n']-small['joint_H_n']}
            matched.append(entry);deltas[removed].append(delta)
    write_csv(out/'matched_attribute_removals.csv',matched)
    summary=[]
    for source,possible in sorted(opportunities.items()):
        ds=deltas[source]
        summary.append({'attribute':source,'opportunities':possible,'matched_pairs':len(ds),'coverage':len(ds)/possible,'median_delta_bits':statistics.median(ds) if ds else None,'min_delta_bits':min(ds) if ds else None,'max_delta_bits':max(ds) if ds else None})
    write_csv(out/'attribute_removal_summary.csv',summary)
    facts={'matched_pairs':len(matched),'opportunities':sum(opportunities.values()),'negative_raw_deltas':sum(r['delta_bits'] < -1e-6 for r in matched),'normalized_decreases_despite_raw_increase':sum(r['delta_bits']>1e-6 and r['normalized_delta'] < -1e-6 for r in matched)}
    (out/'ablation_audit.json').write_text(json.dumps(facts,indent=2)+'\n')
    return audit,facts


def profile_rows(extracted,job):
    """Missing profiles or failed jobs have no numeric zero measurement."""
    result=[]
    found={p['mode']:p for p in extracted.get('profiles',[])} if extracted else {}
    for mode in MODES:
        p=found.get(mode)
        complete=bool(p and p.get('complete') and job.get('status') in ('finished','scan_errors'))
        result.append({'job_id':job['job_id'],'site_id':job['site_id'],'country':job['country'],'sector':job['sector'],'domain':job['domain'],'repetition':job['repetition'],'mode':mode,'job_status':job.get('status','pending'),'structurally_complete':complete,'raw_findings':p.get('findings') if complete else None,'partial_raw_findings':p.get('findings') if p and not complete else None,'network_findings':p.get('networkFindings') if complete else None,'storage_findings':p.get('storageFindings') if complete else None,'unresolved_findings':p.get('unresolvedFindings') if complete else None,'resolved_pairs':p.get('pairCount') if complete else None,'distinct_sources':len(p.get('sourceNames',[])) if complete else None,'click_events':len(p.get('clickEvents',[])) if p else None,'cmp':p.get('cmp') if p else None,'errors':p.get('errors') if p else job.get('error','not measured'),'warnings':p.get('warnings') if p else [],'actual_urls':[v.get('actualUrl') for v in p.get('pages',[])] if p else [],'page_records':len(p.get('pages',[])) if p else None})
        result[-1]['initial_site_cookies']=len(p.get('initialSiteCookies',[])) if p else None
    return result


def lookup_pair(pair,index,casefold=False):
    value=index.get(canonical(pair['sources'],casefold))
    return (value['joint_H'],value['joint_H_n']) if value is not None else (None,None)


def report_html(path,title,sections,notices):
    def table(rows,limit=60):
        if not rows:return '<p>No measured records yet.</p>'
        cols=list(rows[0]);head=''.join('<th>'+html.escape(str(k))+'</th>' for k in cols)
        body=''
        for row in rows[:limit]:
            body+='<tr>'+''.join('<td>'+html.escape('' if row.get(k) is None else str(row.get(k)))+'</td>' for k in cols)+'</tr>'
        return '<div class="scroll"><table><thead><tr>'+head+'</tr></thead><tbody>'+body+'</tbody></table></div>'
    text='<!doctype html><meta charset="utf-8"><title>'+html.escape(title)+'</title><style>body{font:16px Arial,sans-serif;max-width:1250px;margin:32px auto;color:#183046;padding:0 20px}table{border-collapse:collapse;font-size:13px}th,td{padding:9px;border-bottom:1px solid #dde3ea;text-align:left;vertical-align:top}th{background:#eaf0f7}.scroll{overflow:auto}h2{margin-top:32px}.notice{padding:12px;background:#fff3d8}</style><h1>'+html.escape(title)+'</h1>'
    text+=''.join('<p class="notice">'+html.escape(n)+'</p>' for n in notices)
    for name,rows in sections:text+='<h2>'+html.escape(name)+'</h2>'+table(rows)
    Path(path).write_text(text,encoding='utf-8')


def analyze_session(session,shifts=None):
    session=Path(session);state=json.loads((session/'session.json').read_text())
    out=session/'analysis';out.mkdir(exist_ok=True)
    index,_,audit=load_reference();folded,_,fold_audit=load_reference(casefold=True)
    profiles=[];pairs=[];extracts={};inventory=[]
    for job in state['jobs']:
        f=session/job['directory']/'extracted.json'
        extracted=json.loads(f.read_text()) if f.exists() else None
        profiles.extend(profile_rows(extracted,job))
        inventory.append({k:job.get(k) for k in ('job_id','site_id','country','repetition','status','directory','error')})
        if extracted:
            extracts[job['job_id']]=extracted
            for p in extracted['pairs']:
                raw_h,hn=lookup_pair(p,index)
                _,fold_hn=lookup_pair(p,folded,True)
                pairs.append({'job_id':job['job_id'],'site_id':job['site_id'],'country':job['country'],'sector':job['sector'],'repetition':job['repetition'],**p,'reference_match':hn is not None,'raw_H':raw_h,'normalized_H':hn,'level':classify(hn),'casefold_normalized_H':fold_hn})
    validation_file=session/'validation.csv';validation={}
    if validation_file.exists():
        with validation_file.open(encoding='utf-8',newline='') as f:
            for row in csv.DictReader(f):
                key=(row['job_id'],row['mode'])
                if key in validation:raise ValueError('Duplicate manual validation key')
                for field in ('content_review','consent_review'):
                    if row[field] not in ('unreviewed','valid','invalid'):raise ValueError('Review values must be unreviewed, valid or invalid')
                validation[key]=row
    reviews=[]
    for p in profiles:
        key=(p['job_id'],p['mode'])
        review=validation.get(key,{'job_id':key[0],'mode':key[1],'content_review':'unreviewed','consent_review':'unreviewed','notes':''})
        reviews.append(review)
        p['validated']=p['structurally_complete'] and review['content_review']=='valid' and review['consent_review']=='valid'
    write_csv(validation_file,reviews,['job_id','mode','content_review','consent_review','notes'])
    write_csv(out/'profiles.csv',profiles)
    write_csv(out/'receiver_pairs.csv',pairs,fields=list(pairs[0]) if pairs else ['job_id','site_id','mode','destination','sources','normalized_H','level'])
    write_csv(out/'jobs.csv',inventory)
    by_profile={(p['job_id'],p['mode']):p for p in profiles}
    sensitivity=[]
    for (job_id,mode),p in by_profile.items():
        if not p['structurally_complete']:continue
        ps=[q for q in pairs if q['job_id']==job_id and q['mode']==mode]
        for policy in ('exact','casefold'):
            scores=[q['normalized_H'] if policy=='exact' else q['casefold_normalized_H'] for q in ps]
            baseline=[classify(v) for v in scores]
            for kind,edge,shift in settings(shifts):
                labels=[classify(v,shift,edge) for v in scores];counts=Counter(labels)
                high=any(label in ('High','very high','Above original range') for label in labels)
                unknown=sum(label in ('Unknown','Above original range') for label in labels)
                sensitivity.append({'job_id':job_id,'site_id':p['site_id'],'country':p['country'],'sector':p['sector'],'repetition':p['repetition'],'mode':mode,'validated':p['validated'],'policy':policy,'setting':kind,'edge':edge,'shift':shift,'resolved_pairs':len(ps),'known_entropy_pairs':sum(v is not None for v in scores),'unknown_entropy_pairs':sum(v is None for v in scores),'coverage':sum(v is not None for v in scores)/len(ps) if ps else None,'changed_pairs':sum(a!=b for a,b in zip(labels,baseline)),'known_high_or_above_present':high,'high_or_above_possible_with_unknown_pairs':high or unknown>0,'legacy_missing_zero_imputations':sum(v is None for v in scores),**{level:counts[level] for level in ALL_LEVELS}})
    sensitivity_fields=['job_id','site_id','country','sector','repetition','mode','validated','policy','setting','edge','shift','resolved_pairs','known_entropy_pairs','unknown_entropy_pairs','coverage','changed_pairs','known_high_or_above_present','high_or_above_possible_with_unknown_pairs','legacy_missing_zero_imputations']+list(ALL_LEVELS)
    write_csv(out/'site_threshold_sensitivity.csv',sensitivity,sensitivity_fields)
    comparisons=[]
    for job in state['jobs']:
        base=by_profile.get((job['job_id'],'doNothing'))
        for mode in ('acceptAll','rejectAll'):
            p=by_profile.get((job['job_id'],mode))
            complete=bool(base and p and base['structurally_complete'] and p['structurally_complete'])
            same_pages=complete and base['actual_urls']==p['actual_urls']
            usable=complete and same_pages
            n=base['raw_findings'] if usable else None
            m=p['raw_findings'] if usable else None
            comparisons.append({'job_id':job['job_id'],'site_id':job['site_id'],'country':job['country'],'sector':job['sector'],'repetition':job['repetition'],'comparison':mode+' - doNothing','complete_pair':complete,'same_actual_urls':same_pages,'validated_pair':bool(usable and base['validated'] and p['validated']),'raw_findings_difference':m-n if usable else None,'raw_findings_ratio':m/n if usable and n else None,'network_findings_difference':p['network_findings']-base['network_findings'] if usable else None,'receiver_count_difference':p['resolved_pairs']-base['resolved_pairs'] if usable else None})
    write_csv(out/'paired_consent_comparisons.csv',comparisons)
    summaries=[]
    for site in state['sites']:
        for mode in ('acceptAll','rejectAll'):
            rows=[r for r in comparisons if r['site_id']==site['site_id'] and r['comparison']==mode+' - doNothing' and r['complete_pair'] and r['same_actual_urls']]
            ds=[r['raw_findings_difference'] for r in rows]
            validated_ds=[r['raw_findings_difference'] for r in rows if r['validated_pair']]
            summaries.append({'site_id':site['site_id'],'country':site['country'],'sector':site['sector'],'comparison':mode+' - doNothing','complete_same_url_repetitions':len(ds),'validated_repetitions':sum(r['validated_pair'] for r in rows),'median_raw_difference':statistics.median(ds) if ds else None,'min_raw_difference':min(ds) if ds else None,'max_raw_difference':max(ds) if ds else None})
            summaries[-1].update({'validated_median_raw_difference':statistics.median(validated_ds) if validated_ds else None,'validated_min_raw_difference':min(validated_ds) if validated_ds else None,'validated_max_raw_difference':max(validated_ds) if validated_ds else None})
    write_csv(out/'site_consent_summary.csv',summaries)
    baseline=[r for r in sensitivity if r['policy']=='exact' and r['setting']=='all' and abs(r['shift'])<1e-12]
    public_profiles=[{k:p[k] for k in ('site_id','repetition','mode','job_status','structurally_complete','validated','raw_findings','network_findings','storage_findings','unresolved_findings')} for p in profiles]
    notices=['Provisional until content and consent evidence are reviewed in validation.csv. Complete means structural completion, not confirmed consent or correct page content.',str(len(state['sites']))+' websites across '+str(len(set(x['country'] for x in state['sites'])))+' markets ('+', '.join(sorted(set(x['country'] for x in state['sites'])))+') are comparative case studies, not national prevalence estimates. Repetitions are not independent websites.','Entropy is a lookup in the released reference population. Missing combinations remain unknown. Cookie writes and unresolved receivers are excluded from network receiver pairs and reported separately.','Receiver-pair high/unknown bounds concern observed resolved pairs only. They do not bound undetected fingerprinting or unobserved attributes.']
    report_html(out/'report.html','FP-Tracer small study', [('Measurement status and counts',public_profiles),('Paired consent effects by website',summaries),('Original-threshold lookup coverage',baseline)],notices)
    (out/'analysis_metadata.json').write_text(json.dumps({'reference':audit,'casefold':fold_audit,'boundaries':BOUNDARIES,'levels':LEVELS,'settings':settings(shifts),'session':state['session_id'],'complete_profiles':sum(p['structurally_complete'] for p in profiles),'validated_profiles':sum(p['validated'] for p in profiles),'network_pairs':len(pairs),'scope':state['scope']},indent=2)+'\n')
    return {'profiles':len(profiles),'complete':sum(p['structurally_complete'] for p in profiles),'validated':sum(p['validated'] for p in profiles),'pairs':len(pairs),'report':str(out/'report.html')}
