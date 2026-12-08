#!/usr/bin/env python3
"""Private derived knowledge cards. No writes to diK, canon or existing readers."""
import argparse, collections, hashlib, json, os, re, shutil, sys
from pathlib import Path
LANGS=('fr','en','es','it','fi','de')
SOURCE='c5bfd59f16c6cdf906ead1190d99729108e961be'
Q=re.compile(r'Q[1-9][0-9]{0,17}\Z'); KQ=re.compile(r'KQ[1-9][0-9]*\Z'); H=re.compile(r'[0-9a-f]{64}\Z')
def need(ok,msg):
    if not ok: raise ValueError(msg)
def guard(p):
    p=Path(p).absolute()
    for a in (p,*p.parents): need(not a.is_symlink() and not (hasattr(a,'is_junction') and a.is_junction()),'Linked path: '+str(a))
    return p.resolve()
def sha(b): return hashlib.sha256(b).hexdigest()
def bare(s):
    s=str(s).removeprefix('sha256:');need(H.fullmatch(s),'Invalid digest');return s
def raw(p,limit=256*1024*1024):
    p=guard(p);need(p.is_file() and p.stat().st_size<=limit,'Missing/oversized input: '+str(p));return p.read_bytes()
def load(p): return json.loads(raw(p))
def pinned(p,d):
    b=raw(p);need(sha(b)==bare(d),'Digest mismatch: '+str(p));return json.loads(b)
def encode(obj):return (json.dumps(obj,ensure_ascii=False,sort_keys=True,separators=(',',':'))+'\n').encode('utf-8')
def put(p,obj):
    p.parent.mkdir(parents=True,exist_ok=True);b=encode(obj);need(len(b)<=32*1024*1024,'Projection file budget exceeded: '+p.name)
    with p.open('xb') as f:f.write(b)
    return {'path':p.name,'sha256':'sha256:'+sha(b),'bytes':len(b)}
def relfile(root,path):
    need(isinstance(path,str) and not any(c in path for c in ('\\',':')) and all(c not in ('','.','..') for c in path.split('/')),'Unsafe relative path')
    p=guard(root/path);need(p.is_relative_to(root),'Path outside scope');return p
def uniq(rows,key):
    d={}
    for r in rows:
        k=r[key];need(k not in d,'Duplicate '+str(k));d[k]=r
    return d
def ref(q,status,mapping):
    need(Q.fullmatch(q) and status in ('accepted','candidate') and isinstance(mapping,str) and mapping,'Bad reference')
    return {'external_id':q,'mapping_status':status,'mapping_id':mapping,'relation':'exactMatch'}
def light_refs(report,scope,ids):
    need(report['publication_authorized'] is False and report['namespace_id']==scope['namespace_id'] and bare(report['graph_sha256'])==bare(scope['graph_sha256']),'Light report scope mismatch')
    need(set(report['locales'])==set(LANGS),'Light report locale mismatch')
    need(report.get('r7_extension',{}).get('mapping_policy')=='accepted_exact_only','Expected C1 R7 report')
    need(report.get('r7_extension',{}).get('generation',{}).get('source_sha1')==SOURCE,'Unexpected Light V6 source')
    refs={};seen=set();seen_by_id={}
    for r in report['results']:
        k,l=r['semantic_id'],r['requested_locale'];need((k,l) not in seen and l in LANGS and r['publication_authorized'] is False and r['namespace_id']==report['namespace_id'] and bare(r['graph_sha256'])==bare(report['graph_sha256']) and bare(r['catalog_sha256'])==bare(report['catalog_sha256']),'Mixed/duplicate report cell');seen.add((k,l))
        if k not in ids:continue
        q=r.get('external_id');m=r.get('mapping_id');need(q is None or (isinstance(q,str) and Q.fullmatch(q)),'Unexpected local entity reference');v=ref(q,'accepted',m) if q else None
        need(k not in seen_by_id or seen_by_id[k]==v,'Inconsistent mapping across languages');seen_by_id[k]=v
        if v:refs[k]=v
    need(all((k,l) in seen for k in ids for l in LANGS),'Incomplete Light report cells')
    return refs

def read_light(run):
    site=guard(run/'private-site');need((site/'PRIVATE-DO-NOT-PUBLISH.txt').is_file(),'Private marker missing')
    cat_bytes=raw(site/'data/catalog.json');cat=json.loads(cat_bytes);need(cat['format']=='konstellation.light-catalog/1.0' and cat['lexical_source']=='dik-private-local-candidates-v1','Not private Light')
    receipt=load(run/'ML6-REPORT.json');need(receipt['format']=='light.private-dik-preview-report/1' and receipt['publication_authorized'] is False and guard(receipt['private_site'])==site,'Wrong ML6 receipt')
    reports=uniq(receipt['rows'],'slug');audit=load(run/'private-reports/collection-audit.json');need(audit['format']=='light.reviewed-localization-audit/1','Wrong audit');scopes=uniq(audit['rows'],'slug')
    datasets=[];uniq(cat['entries'],'slug')
    for row in cat['entries']:
        slug=row['slug'];need(re.fullmatch(r'[a-z0-9][a-z0-9-]{0,99}',slug),'Invalid slug')
        h=bare(row['sha256']);need(row['path']=='data/pack-'+h+'.json','Pack path mismatch');p=relfile(site,row['path']);b=pinned(p,h)
        need(p.stat().st_size==row['bytes'] and b['slug']==slug and b['state_ref']==row['state_ref'] and b['revision']==row['revision'] and b['surface_digest']==row['surface_digest'] and b['semantic_authority'] is False,'Bundle scope mismatch')
        if b['view_kind']!='derived-public-knowledge':continue
        scope=scopes[slug];need(scope['status']=='VERIFIED_TRANSPORT_ONLY' and all(scope[k]==b[k] for k in ('state_ref','surface_digest')) and scope['graph_path']==b['knowledge']['graph_path'],'Audit scope mismatch')
        ids={n['id'] for n in b['nodes'] if n['kind']=='notion' and not n.get('technical_identifier') and KQ.fullmatch(n['id'])}
        rr=reports.get(slug,{})
        refs={};reason=rr.get('status','NO_REPORT');report_hash=rr.get('report_sha256')
        if report_hash:
            report=pinned(run/'private-reports'/f'{slug}.json',report_hash);refs=light_refs(report,scope,ids)
        defs={l:0 for l in LANGS};reviewed={l:0 for l in LANGS}
        for l,d in row.get('localizations',{}).items():
            if l not in LANGS:continue
            doc=pinned(relfile(site,d['path']),d['sha256']);need(doc['slug']==slug and doc['locale']==l and doc['surface_digest']==b['surface_digest'] and doc['state_ref']==b['state_ref'],'Localization scope mismatch')
            for e in doc['entries']:
                if e['node_id'] in ids and isinstance(e.get('definition'),str) and e['definition'].strip():
                    defs[l]+=1;reviewed[l]+=e.get('provenance',{}).get('review_status')=='reviewed'
        datasets.append({'id':slug,'reader':'light','namespace_id':scope['namespace_id'],'graph_sha256':bare(scope['graph_sha256']),'pack_sha256':'sha256:'+h,'revision':b['revision'],'state_ref':b['state_ref'],'surface_digest':b['surface_digest'],'references':refs,'notions':len(ids),'source_status':reason,'source_receipt_sha256':report_hash,'existing_definition_cells':defs,'reviewed_definition_cells':reviewed})
    return site,sha(cat_bytes),datasets,len(cat['entries'])

def read_kon(config):
    c=load(config);need(c['profile']=='konstellation.v11-local-reader/0.1' and c['mode']=='local-only' and c['principals']==['local-user'] and len(c['datasets'])==20,'Wrong private Konstellation config')
    datasets=[]
    for d in c['datasets']:
        side=pinned(d['external_observations'],d['external_observations_sha256']);need(side.get('r7_generation',{}).get('source_sha1')==SOURCE,'Unexpected Kon V6 generation');need(side['profile']=='c1.private-external-display/1' and all(side[k] is False for k in ('publication_authorized','canonical_admission','local_identity_resolution')),'Wrong Kon sidecar')
        inputs={k:pinned(d[k],side['hashes'][k]) for k in ('graph','registry','crosswalk','catalog')};graph=inputs['graph'];ns=graph['namespace_id'];need(ns==side['namespace_id'],'Kon namespace mismatch')
        ids=set(graph['entities']);native={}
        for m in inputs['crosswalk']['mappings']:
            lr=m['local_ref'];ex=m['external_ref'];k=lr['id']
            if lr['namespace_id']!=ns or k not in ids or m['relation']!='exactMatch' or m['status'] not in ('accepted','candidate') or ex['system']!='wikidata':continue
            need(k not in native,'Ambiguous mapping '+k);native[k]=ref(ex['id'],m['status'],m['mapping_id'])
        refs={}
        for k,v in side['references'].items():
            if k not in ids:continue
            need(k in native and all(v[f]==native[k][f] for f in ('external_id','mapping_id','mapping_status','relation')),'Kon mapping drift');refs[k]=native[k]
        need(refs==native,'Kon mapping completeness mismatch')
        datasets.append({'reader':'kon','id':d['id'],'namespace_id':ns,'graph_sha256':bare(side['hashes']['graph']),'references':refs,'notions':len(ids),'source_receipt_sha256':d['external_observations_sha256'],'source_status':'C1_PRIVATE_DISPLAY','existing_definition_cells':None,'reviewed_definition_cells':None})
    return datasets

def observation(coll,q):
    sid,status,row=coll.identity(q);out={'identity_state':status,'revision':row[0] if row else None,'languages':{},'sitelinks':{},'sitelinks_status':'NOT_IN_V6_PAYLOAD'}
    if row:
        for l in LANGS:
            o=coll.observation(sid,l);out['languages'][l]={'state':o['state'],'label':o.get('label'),'aliases':o.get('aliases',[]),'description':o.get('description')}
    return out

def stats(ds,obs):
    refs=ds['references'];counts={l:{'description_exact':0,'description_en_fallback':0,'aliases_exact':0,'label_exact':0,'resource_not_compiled':0} for l in LANGS}
    for r in refs.values():
        o=obs[r['external_id']]['languages'];en=o.get('en',{})
        for l,c in counts.items():
            x=o.get(l,{});c['description_exact']+=bool(x.get('description'));c['description_en_fallback']+=bool(l!='en' and not x.get('description') and en.get('description'));c['aliases_exact']+=bool(x.get('aliases'));c['label_exact']+=bool(x.get('label'));c['resource_not_compiled']+=x.get('state')=='NOT_COMPILED'
    return {**{k:v for k,v in ds.items() if k!='references'},'mapped':len(refs),'accepted':sum(r['mapping_status']=='accepted' for r in refs.values()),'candidate':sum(r['mapping_status']=='candidate' for r in refs.values()),'distinct_q':len({r['external_id'] for r in refs.values()}),'coverage':counts,'wikipedia_links':0,'wikipedia_status':'NOT_ACQUIRED'}

def shard(q):return str(int(q[1:])%256).zfill(3)
def project(dest,datasets,obs,source,cat_sha,reader):
    root=dest;root.mkdir(parents=True,exist_ok=False);selected=[d for d in datasets if d['reader']==reader];used={r['external_id'] for d in selected for r in d['references'].values()};buckets=collections.defaultdict(dict)
    for q in sorted(used):buckets[shard(q)][q]=obs[q]
    desc={k:put(root/f'q-{k}.json',{'format':'koa.knowledge-observations/1','source_sha1':source,'publication_authorized':False,'records':v}) for k,v in sorted(buckets.items())}
    maps={}
    for d in selected:
        i=d['id'];need(re.fullmatch(r'[a-z0-9][a-z0-9_-]{0,99}',i),'Bad dataset id');maps[i]=put(root/f'map-{i}.json',{'format':'koa.knowledge-map/1','publication_authorized':False,**{k:v for k,v in d.items() if k not in ('existing_definition_cells','reviewed_definition_cells')}})
    return put(root/'index.json',{'format':'koa.knowledge-index/1','publication_authorized':False,'semantic_authority':False,'reader':reader,'source_sha1':source,'catalog_sha256':cat_sha,'locales':LANGS,'maps':maps,'shards':desc})

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for arg in ('run','config','dik','v6','output'):ap.add_argument('--'+arg,type=Path,required=True)
    a=ap.parse_args();a.run=guard(a.run);a.config=guard(a.config);a.dik=guard(a.dik);a.v6=guard(a.v6);out=guard(a.output)
    need(not out.exists() and not any((p/'.git').exists() for p in (out,*out.parents)) and all(not out.is_relative_to(p) and not p.is_relative_to(out) for p in (a.run,a.config.parent,a.dik,a.v6)),'Output must be new and outside inputs/Git')
    sys.dont_write_bytecode=True;sys.path.insert(0,str(a.dik/'src'));from dik.wikidata_v6 import Collection
    site,cat_sha,light,total=read_light(a.run);kon=read_kon(a.config);datasets=light+kon
    need(total==127 and len(light)==77 and len(kon)==20,'Unexpected collection scope; review before compiling')
    qs=sorted({r['external_id'] for d in datasets for r in d['references'].values()});need(qs,'No external references')
    print(f'Light: {len(light)} semantic / {total}; Kon: {len(kon)}; unique Q: {len(qs)}',flush=True)
    obs={};manifest_sha=sha(raw(a.v6/'manifest.json'))
    with Collection(a.v6) as coll:
        need(coll.source['sha1']==SOURCE,'Unexpected V6 generation');need(all(coll.code_state(l)=='COMPILED' for l in LANGS),'V6 locale not compiled')
        for n,q in enumerate(qs,1):
            obs[q]=observation(coll,q)
            if n%5000==0:print(f'V6 {n}/{len(qs)}',flush=True)
    need(sha(raw(a.v6/'manifest.json'))==manifest_sha,'V6 manifest changed');need(sha(raw(site/'data/catalog.json'))==cat_sha,'Light catalogue changed')
    out.mkdir(parents=True);li=project(out/'light',datasets,obs,SOURCE,cat_sha,'light');ko=project(out/'kon',datasets,obs,SOURCE,None,'kon')
    report={'format':'koa.knowledge-coverage/1','publication_authorized':False,'source_sha1':SOURCE,'v6_manifest_sha256':manifest_sha,'light_catalog_sha256':cat_sha,'kon_config_sha256':sha(raw(a.config)),'light_collection':total,'light_semantic':len(light),'kon_datasets':len(kon),'unique_q':len(qs),'light_index':li,'kon_index':ko,'distinct_external_coverage':{l:{'description_exact':sum(bool(o['languages'].get(l,{}).get('description')) for o in obs.values()),'alias_exact':sum(bool(o['languages'].get(l,{}).get('aliases')) for o in obs.values())} for l in LANGS},'rows':[stats(d,obs) for d in datasets],'definition_audit_scope':'Light existing localization fields only; Kon/native definitions not measured','wikipedia_status':'NOT_ACQUIRED','full_v6_db_rehash':False}
    put(out/'RAPPORT.json',report);print(json.dumps({k:v for k,v in report.items() if k!='rows'},indent=2),flush=True)
if __name__=='__main__':main()
