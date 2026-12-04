// Strict receiver reconstruction. Unresolved receivers never fall back to a
// script URL. Cookie writes are storage events, separate from network flows.
import fs from 'node:fs';
import {pathToFileURL} from 'node:url';

const URL_SINKS=new Set(['fetch.url','iframe.src','img.src','script.src','navigator.sendBeacon(url)','WebSocket','XMLHttpRequest.open(url)','media.src','embed.src','source.src','track.src','object.data']);
const ARG_SINKS=new Set(['fetch.body','XMLHttpRequest.send','XMLHttpRequest.setRequestHeader(value)','WebSocket.send','navigator.sendBeacon(body)']);

export function absoluteHost(value){
  if(typeof value!=='string') return null;
  const input=value.startsWith('//')?'https:'+value:value;
  if(!/^(https?|wss?):\/\//i.test(input)) return null;
  try {return new URL(input).hostname.toLowerCase().replace(/\.$/,'');}catch{return null;}
}

export function destination(finding,registered){
  if(finding.sink==='document.cookie') return {kind:'storage',host:null,registered:null,reason:'cookie_write'};
  let value;
  if(URL_SINKS.has(finding.sink)) value=finding.str;
  else if(ARG_SINKS.has(finding.sink)) value=finding.sinkOperation?.arguments?.[0];
  else return {kind:'unresolved',host:null,registered:null,reason:'unsupported_or_ambiguous_sink'};
  const host=absoluteHost(value);
  if(!host) return {kind:'unresolved',host:null,registered:null,reason:'no_absolute_destination_url'};
  const domain=registered(host);
  if(!domain) return {kind:'unresolved',host,registered:null,reason:'unlisted_or_invalid_suffix'};
  return {kind:'network',host,registered:domain,reason:URL_SINKS.has(finding.sink)?'absolute_tainted_url':'absolute_sink_argument_0'};
}

export function extract(raw,job,registered){
  if(!Array.isArray(raw)||raw.length!==1) throw new Error('Expected one result in this single-site job');
  const root=raw[0];
  if(!root.study || root.study.job_id!==job.job_id)throw new Error('Controlled adapter marker missing or wrong job. This result is not a controlled study run.');
  const output={job,rootErrors:root.errors || [],rootStudy:root.study || null,profiles:[],pairs:[],findings:[]};
  for(const mode of ['acceptAll','rejectAll','doNothing']){
    const scan=root[mode];
    const pages=Array.isArray(scan?.pages)?scan.pages:[];
    const hasFindings=Array.isArray(scan?.findings);
    const errors=Array.isArray(scan?.errors)?scan.errors:[];
    const complete=!!scan && hasFindings && !!scan.end && errors.length===0 && pages.length===job.urls.length && pages.every(p=>!!p.pageLoadEnd&&!!p.actualUrl);
    const profile={mode,complete,missing:!scan,findings:hasFindings?scan.findings.length:null,errors, warnings:scan?.warnings || [],cmp:scan?.cmp || null,consentEvents:scan?.consentEvents || [],clickEvents:scan?.studyClickEvents || [],initialSiteCookies:scan?.studyInitialSiteCookies || [],pages,networkFindings:0,storageFindings:0,unresolvedFindings:0,sourceNames:[],pairCount:0};
    const pairs=new Map(),sourcesAll=new Set();
    for(const [index,f] of (hasFindings?scan.findings:[]).entries()){
      const sources=[...new Set((Array.isArray(f.sources)?f.sources:(f.sourceOperations || []).filter(s=>s.source!==false).map(s=>s.operation)).filter(s=>typeof s==='string'))].sort();
      sources.forEach(s=>sourcesAll.add(s));
      const dest=destination(f,registered);
      if(dest.kind==='network') profile.networkFindings++;
      else if(dest.kind==='storage') profile.storageFindings++;
      else profile.unresolvedFindings++;
      output.findings.push({mode,index,sink:f.sink,page:f.page,sources,...dest});
      if(dest.kind==='network'){
        if(!pairs.has(dest.registered))pairs.set(dest.registered,{mode,destination:dest.registered,hosts:new Set(),sources:new Set(),findings:0});
        const pair=pairs.get(dest.registered);pair.hosts.add(dest.host);sources.forEach(s=>pair.sources.add(s));pair.findings++;
      }
    }
    for(const p of pairs.values()) output.pairs.push({...p,hosts:[...p.hosts].sort(),sources:[...p.sources].sort(),profileComplete:complete,receiverCoverageComplete:profile.unresolvedFindings===0});
    profile.sourceNames=[...sourcesAll].sort();profile.pairCount=pairs.size;
    output.profiles.push(profile);
  }
  return output;
}

async function main(){
  const {parseDomain}=await import('parse-domain');
  const registered=host=>{
    try {const p=parseDomain(host);return p.domain&&Array.isArray(p.topLevelDomains)&&p.topLevelDomains.length?p.domain+'.'+p.topLevelDomains.join('.'):null;}catch{return null;}
  };
  if(process.argv[2]==='--selftest'){
    if(registered('a.b.co.uk')!=='b.co.uk')throw new Error('Public suffix parser failed co.uk test');
    if(destination({sink:'fetch.url',str:'https://a.b.co.uk/x'},registered).registered!=='b.co.uk')throw new Error('Network receiver test failed');
    if(destination({sink:'fetch.body',str:'secret',loc:'https://script.example/',sinkOperation:{arguments:['/collect']}},registered).kind!=='unresolved')throw new Error('Unsafe frame fallback');
    if(destination({sink:'document.cookie',str:'x=1; domain=example.com'},registered).kind!=='storage')throw new Error('Cookie/network distinction failed');
    console.log('Extractor and public suffix parser self-tests passed');return;
  }
  const raw=JSON.parse(fs.readFileSync(process.argv[2],'utf8'));
  const job=JSON.parse(fs.readFileSync(process.argv[3],'utf8'));
  fs.writeFileSync(process.argv[4],JSON.stringify(extract(raw,job,registered),null,2));
}
if(process.argv[1]&&import.meta.url===pathToFileURL(process.argv[1]).href)main().catch(e=>{console.error(e.stack||e);process.exitCode=1;});
