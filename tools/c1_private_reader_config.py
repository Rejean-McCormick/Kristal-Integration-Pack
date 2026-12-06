#!/usr/bin/env python3
"""Compile an opt-in local Konstellation configuration from existing C1 observations.
No new lexical resolution, no writes to the native corpus, no canonical admission.
"""
import argparse, collections, datetime, hashlib, json, os, pathlib, re, sys, uuid
from v11_integration import load_framework, verify_bundle, sha
from types import SimpleNamespace
P=pathlib.Path
LANGS=('fr','en','es','it','fi','de')
SOURCES={'V6_DIRECT','V6_DISPLAY_FALLBACK','R7_INTERNAL_ATTESTED_TERM_NOT_PREFERRED_LABEL'}
def read(p): return json.loads(P(p).read_text(encoding='utf-8-sig'))
def records(p):
    with P(p).open(encoding='utf-8-sig') as f:
        for line in f:
            if line.strip(): yield json.loads(line)
def put(p,v):
    with P(p).open('x',encoding='utf-8') as f: json.dump(v,f,ensure_ascii=False,separators=(',',':'))
def require(v,msg):
    if not v: raise ValueError(msg)
def private(obj): return obj.get('publication_authorized') is False and obj.get('canonical_admission') is False

def select(row):
    require(row.get('scope')=='EXTERNAL_REFERENCE_ONLY' and row.get('publication_authorized') is False,'Observation not private')
    l=row['requested_locale']; s=row['selected_external_observation']
    if s is None:
        require(row['selection_status'] in {'NO_PREFERRED_LABEL','IDENTITY_NOT_FOUND','MULTIPLE_TERMS_NO_AUTOMATIC_PREFERENCE'},'Unknown missing status')
        return {'status':row['selection_status']}
    source=s['source']; term=s['term']; effective=s['locale']
    require(source in SOURCES and isinstance(term,str) and bool(term.strip()),'Invalid external term')
    require((effective==l and source!='V6_DISPLAY_FALLBACK' and s['italic'] is False) or (effective=='en' and effective!=l and source=='V6_DISPLAY_FALLBACK' and s['italic'] is True),'Unexpected observation locale')
    require(row['selection_status']==source+'|'+('EXACT' if effective==l else 'FALLBACK'),'Observation status mismatch')
    return {'status':row['selection_status'],'source':source,'term':term,'locale':effective,'italic':s['italic']}

def dataset_id(topic):
    # Alias only the documentary candidate transport ID, not semantic IDs or paths.
    alias=topic.lower() if re.fullmatch(r'ENR-[0-9a-f]{32}',topic) else topic
    require(re.fullmatch(r'[a-z][a-z0-9_-]{0,63}',alias),'Invalid dataset ID')
    return alias

def dataset_aliases(topics):
    aliases={t:dataset_id(t) for t in topics}
    require(len(set(aliases.values()))==len(topics),'Duplicate dataset alias')
    return aliases

def native_mappings(reg,cw,graph):
    ns=graph['namespace_id']; needed=set(graph['entities'])|set(graph['properties']); kinds={r['id']:r['kind'] for r in reg['identities']}; result={}
    for m in cw['mappings']:
        lr=m['local_ref']; ex=m['external_ref']; kid=lr['id']
        if lr['namespace_id']!=ns or kid not in needed: continue
        if m['status'] not in ('candidate','accepted') or m['relation']!='exactMatch' or ex['system']!='wikidata': continue
        q=ex['id']; require(re.fullmatch(r'[QP][1-9][0-9]*',q) and kinds.get(kid)==('entity' if q[0]=='Q' else 'property'),'Invalid external ref type')
        require(kid not in result,'Multiple eligible mappings: '+kid)
        result[kid]={'external_id':q,'mapping_id':m['mapping_id'],'mapping_status':m['status'],'relation':m['relation']}
    return result

def main():
    base=P.home()/'Documents'/'kOA-Production-Massive'; ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--transmission',type=P,default=base/'C2_TRANSMISSION_20261204_184810_ad043a/C2_TRANSMISSION.json')
    ap.add_argument('--observations',type=P,default=base/'C1_Diagnostics/C1-REF-20261204-191147-0bfc3a')
    ap.add_argument('--framework',type=P,default=P(r'C:\mycode\Kristal\Kristal-Framework'))
    ap.add_argument('--dik',type=P,default=P(r'C:\mycode\diK\diK'))
    ap.add_argument('--large-mesh',action='store_true'); ap.add_argument('--topic',action='append');ap.add_argument('--output-root',type=P,default=base/'C1_Private_Readers')
    ap.add_argument('--principal',default='local-user'); a=ap.parse_args(); a.topic=a.topic or ['agriculture']
    sys.dont_write_bytecode=True;sys.path.insert(0,str(a.dik.resolve()/'src'))
    from dik.operations import load_authoring_project
    hand=read(a.transmission); report=read(a.observations/'C1-REF-SUMMARY.json')
    require(hand.get('format')=='koa.c2.handoff/1' and hand.get('status')=='PRIVATE_PRODUCTION_RECEIPTS_VERIFIED' and private(hand),'Not a private C2 handoff')
    require(report.get('format')=='c1.private-external-observations/1' and private(report) and report.get('local_identity_resolution') is False and report['transmission_sha256']==sha(a.transmission) and report['blocked']==0 and report['r7_receipts_verified'] is True,'C1 report mismatch')
    require(tuple(report['languages'])==LANGS,'Unexpected locale set')
    roots=[P(r['workspace']).resolve() for r in hand['native_workspaces']]+[P(hand['collection']).resolve(),a.observations.resolve(),a.dik.resolve(),a.framework.resolve(),a.transmission.parent.resolve(),P(__file__).resolve().parents[1]]
    outroot=a.output_root.resolve();require(not any(outroot.is_relative_to(x) for x in roots) and not any((p/'.git').exists() for p in (outroot,*outroot.parents)),'Output must be outside Git and sources')
    work={r['topic']:r for r in hand['native_workspaces']}; rows={r['topic']:r for r in report['rows']}; require(len(set(a.topic))==len(a.topic) and len(a.topic)<=20 and all(t in work for t in a.topic),'Invalid topic selection')
    require(not a.large_mesh or a.topic==['mesh-mesh-001'],'Large mode is reserved for MESH alone')
    aliases=dataset_aliases(a.topic)
    modules=load_framework(a.framework); prepared=[]; qids=set()
    for t in a.topic:
        r=work[t]; rr=rows[t]; require(r['status']=='PRIVATE_NATIVE_CHECK_PASS' and P(r['receipt']).is_file() and sha(r['graph'])==r['graph_sha256'] and rr['status']=='READ','Source receipt mismatch')
        proj=load_authoring_project(r['workspace']); paths={k:P(getattr(proj,k)).resolve() for k in ('graph','registry','crosswalk','catalog')}; hashes={k:sha(v) for k,v in paths.items()}
        require(hashes==rr['hashes'] and hashes['graph']==r['graph_sha256'],'Native files changed since observations')
        require(all(v.stat().st_size<=(64_000_000 if a.large_mesh else 16_000_000) for v in paths.values()),'Reader input budget exceeded: '+t)
        reg,graph,cw,cat=verify_bundle(SimpleNamespace(framework=a.framework,**paths),modules)
        require(graph['namespace_id']==rr['namespace_id'],'Namespace mismatch')
        refs=native_mappings(reg,cw,graph); qids.update(x['external_id'] for x in refs.values()); native={x['tag'] for x in cat['languages']}
        require(len(graph['assertions'])<=(120_000 if a.large_mesh else 100_000) and len(graph['entities'])+len(graph['properties'])<=50_000,'Existing reader graph budget exceeded: '+t)
        require('en' in native or 'fr' in native,'No declared FR/EN native locale')
        locs={l:l if l in native else ('en' if 'en' in native else 'fr') for l in LANGS}
        prepared.append((t,paths,hashes,graph,refs,locs))
    obs={}; observation_file=a.observations/'external-observations.jsonl'; before=sha(observation_file)
    for row in records(observation_file):
        q,l=row['external_id'],row['requested_locale']
        if q not in qids: continue
        require(l in LANGS and (q,l) not in obs,'Unexpected or duplicate observation');obs[q,l]=select(row)
    require(len(obs)==len(qids)*len(LANGS) and sha(observation_file)==before,'Incomplete or changed observations')
    out=outroot/('C1-READER-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S')+'-'+uuid.uuid4().hex[:6]);out.mkdir(parents=True)
    datasets=[]; counts={}
    for t,paths,hashes,graph,refs,locs in prepared:
        alias=aliases[t]
        require(hashes=={k:sha(v) for k,v in paths.items()},'Source changed during preparation')
        side={'profile':'c1.private-external-display/1','publication_authorized':False,'canonical_admission':False,'local_identity_resolution':False,'namespace_id':graph['namespace_id'],'graph_id':graph['graph_id'],'hashes':hashes,'locales':list(LANGS),'observation_sha256':before,'transmission_sha256':sha(a.transmission),'r7_generation':report['r7_generation'],'references':refs,'observations':{q:{l:obs[q,l] for l in LANGS} for q in sorted({x['external_id'] for x in refs.values()})}}
        dst=out/(alias+'.external.json');put(dst,side)
        require(dst.stat().st_size<=(32_000_000 if a.large_mesh else 16_000_000),'Sidecar exceeds private reader budget')
        datasets.append({'id':alias,'title':t,'locales':list(LANGS),**{k:str(v) for k,v in paths.items()},'native_locale_by_requested':locs,'external_observations':str(dst),'external_observations_sha256':sha(dst)})
        if a.large_mesh: datasets[-1]['access_mode']='mesh-paged/1'
        counts[t]={'dataset_id':alias,'references':len(refs),'distinct_external':len(side['observations']),'native_locale_by_requested':locs,'observations_by_language':{l:dict(collections.Counter(obs[q,l]['status'] for q in side['observations'])) for l in LANGS}}
    config=out/'v11-reader.local.json';put(config,{'profile':'konstellation.v11-local-reader/0.1','mode':'local-only','python':sys.executable,'framework_root':str(a.framework.resolve()),'integration_pack_root':str(P(__file__).resolve().parents[1]),'principals':[a.principal],'datasets':datasets})
    put(out/'C1-READER-REPORT.json',{'publication_authorized':False,'canonical_admission':False,'configuration':str(config),'datasets':counts,'source_observations_sha256':before,'reader_browser_tested':False})
    print(config)
if __name__=='__main__': main()
