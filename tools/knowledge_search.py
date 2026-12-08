#!/usr/bin/env python3
"""KU3 local derived full-text index. No network, no admission, no publication."""
import argparse, collections, json, re, sqlite3, sys, time
from pathlib import Path
from knowledge_cards import guard, need, raw, load, pinned, put, bare, sha, relfile, uniq, read_light, read_kon, LANGS, KQ
from knowledge_native import checked_v1
LOCALES=(*LANGS,'und')
SLUG=re.compile(r'[a-z0-9][a-z0-9_-]{0,99}\Z')
ID=re.compile(r'(?:KQ|Q)[1-9][0-9]*\Z',re.I)
FIELDS=('labels','aliases','definitions','descriptions','documents')

def text(v):return v.strip() if isinstance(v,str) else ''
def add(rows,l,field,v):
    v=text(v)
    if v and l in LOCALES:rows[l][field].append(v)
def cells():return collections.defaultdict(lambda:collections.defaultdict(list))
def check_desc(root,d):
    p=relfile(root,d['path']);need(p.stat().st_size==d.get('bytes',p.stat().st_size),'Descriptor size');return pinned(p,d['sha256'])
def database(path,reader):
    need(not path.exists(),'Index exists');c=sqlite3.connect(path);c.executescript('''
    PRAGMA journal_mode=DELETE;
    CREATE TABLE meta(key TEXT PRIMARY KEY,value TEXT NOT NULL);
    CREATE TABLE occurrences(oid INTEGER PRIMARY KEY, dataset TEXT NOT NULL, namespace TEXT NOT NULL, revision TEXT NOT NULL, kind TEXT NOT NULL, local_id TEXT NOT NULL, external_id TEXT, mapping_status TEXT, title TEXT NOT NULL, original_label TEXT NOT NULL, graph_sha TEXT NOT NULL, source_path TEXT NOT NULL, UNIQUE(dataset,kind,local_id));
    CREATE TABLE display_labels(oid INTEGER,locale TEXT,label TEXT,PRIMARY KEY(oid,locale));
    CREATE INDEX by_local ON occurrences(local_id); CREATE INDEX by_q ON occurrences(external_id);
    CREATE VIRTUAL TABLE terms USING fts5(oid UNINDEXED,locale UNINDEXED,labels,aliases,definitions,descriptions,documents,tokenize='unicode61 remove_diacritics 2');
    ''');c.executemany('INSERT INTO meta VALUES(?,?)',[('format','koa.knowledge-search/1'),('reader',reader),('publication_authorized','false')]);return c

def insert(c,ds,kind,k,label,rows,ref=None,path=''):
    ref=ref or {};oid=c.execute('INSERT INTO occurrences(dataset,namespace,revision,kind,local_id,external_id,mapping_status,title,original_label,graph_sha,source_path) VALUES(?,?,?,?,?,?,?,?,?,?,?)',(ds['id'],ds.get('namespace_id',''),ds.get('revision',''),kind,k,ref.get('external_id'),ref.get('mapping_status'),ds['title'],text(label),ds.get('graph_sha256',''),path)).lastrowid
    for l,fields in rows.items():
        values=['\n'.join(dict.fromkeys(fields.get(f,[]))) for f in FIELDS]
        if any(values):c.execute('INSERT INTO terms VALUES(?,?,?,?,?,?,?)',(oid,l,*values))
        if values[0]:c.execute('INSERT INTO display_labels VALUES(?,?,?)',(oid,l,values[0].split('\n')[0]))

def definitions(rows,defs):
    for d in defs:add(rows,d['locale'] if d['locale'] in LANGS else 'und' if d['locale']=='und' else '', 'definitions',d['text'])
def external(rows,ref,obs):
    if not ref:return
    for l,v in obs[ref['external_id']]['languages'].items():
        add(rows,l,'labels',v.get('label'));add(rows,l,'descriptions',v.get('description'))
        for a in v.get('aliases',[]) or []:add(rows,l,'aliases',a)

def light_localizations(site,row,b,ids):
    result={k:cells() for k in ids}
    for l,d in row.get('localizations',{}).items():
        if l not in LANGS:continue
        doc=check_desc(site,d);need(doc['slug']==row['slug'] and doc['locale']==l and doc['surface_digest']==b['surface_digest'] and doc['state_ref']==b['state_ref'],'Localization scope');seen=set()
        for e in doc['entries']:
            k=e['node_id'];need(k not in seen,'Duplicate localization');seen.add(k)
            if k not in ids or e.get('provenance',{}).get('review_status') not in ('reviewed','candidate','public_source'):continue
            prov=e.get('provenance',{});effective=prov.get('effective_locale',l)
            # Projection's language is the declared resource language; explicit fallback remains separate.
            if prov.get('display_only') or prov.get('fallback') or prov.get('english_fallback'):effective=prov.get('effective_locale','en')
            add(result[k],effective,'labels',e.get('label'));add(result[k],effective,'definitions',e.get('definition'))
            for v in e.get('aliases',[]) or []:add(result[k],effective,'aliases',v)
    return result

def kon_localizations(row,side,ids):
    cp=guard(row['catalog']);cat=pinned(cp,side['hashes']['catalog']);need(cat['namespace_id']==side['namespace_id'],'Native lexical scope');out={}
    for lg in cat['languages']:
        l=lg['tag']
        if l not in LOCALES:continue
        for layer in lg['layers']:
            if layer['kind']!='curated' or not layer['path'].endswith('.json'):continue
            d=pinned(relfile(cp.parent,layer['path']),layer['sha256']);need(d['namespace_id']==cat['namespace_id'] and d['language']==l and d['artifact_type']=='kristal_curated_dictionary','Native lexical layer scope')
            for e in d['entries']:
                k=e['semantic_id']
                if k not in ids:continue
                rr=out.setdefault(k,cells());add(rr,l,'labels',e.get('preferred_term'))
                for a in e.get('aliases',[]) or []:add(rr,l,'aliases',a)
    return out

def translated_documents(site,row,reading):
    out=collections.defaultdict(dict);hashes={};docs=uniq(reading.get('documents',[]),'path')
    for l in LANGS:
        f=site/'data'/('c1-documents-'+bare(row['sha256'])+'-'+l+'.json')
        if not f.exists():continue
        b=raw(f);s=json.loads(b);need(s['format']=='light.private-document-translation/1' and s['slug']==row['slug'] and s['locale']==l and s['pack_sha256']==row['sha256'] and s['publication_authorized'] is False and s['semantic_authority'] is False and s['review_status']=='candidate','Document sidecar scope');hashes[l]=sha(b)
        for x in uniq(s['documents'],'path').values():
            d=docs[x['path']];need(d['sha256']==x['sha256'],'Document source drift');allowed={d['title'],d['excerpt'],*(z['title'] for z in d['sections'])};
            if d['path']==reading.get('overview_path'):allowed.update([reading.get('intro',''),*(t[k] for t in reading.get('topics',[]) for k in ('title','detail','section'))])
            lookup=uniq(x['strings'],'original');need(set(lookup)<=allowed and all(text(v['translation']) for v in lookup.values()),'Unknown translation source')
            out[d['path']][l]={k:v['translation'] for k,v in lookup.items()}
    return out,hashes

def light_docs(c,ds,b,site,row):
    reading=b.get('reading') or {};docs=uniq(reading.get('documents',[]),'path');translated,hashes=translated_documents(site,row,reading);files={n['label']:n['id'] for n in b['nodes'] if n['kind']=='hosted_file'};paths=set(docs)|set(files)
    for p in sorted(paths):
        d=docs.get(p,{});label=d.get('title') or p;r=cells();add(r,'und','labels',label);add(r,'und','documents',p);add(r,'und','documents',d.get('excerpt'))
        for s in d.get('sections',[]):add(r,'und','documents',s['title'])
        for l,values in translated.get(p,{}).items():
            add(r,l,'labels',values.get(d.get('title')));add(r,l,'documents',values.get(d.get('excerpt')))
            for s in d.get('sections',[]):add(r,l,'documents',values.get(s['title']))
        # Semantic reading documents have no graph node; use path as distinct local document key.
        insert(c,ds,'document',files.get(p,p),label,r,path=p)
    return len(paths),hashes

def projections(v1,v2,r1,r2,reader):
    idx=checked_v1(v1,r1,reader);ni=check_desc(v2/reader,r2['indices'][reader]);need(ni['reader']==reader and ni['publication_authorized'] is False and ni['v1_index_sha256']==r1[reader+'_index']['sha256'] and set(ni['maps'])==set(idx['maps']),'Native index scope')
    obs={}
    for d in idx['shards'].values():
        s=check_desc(v1/reader,d);need(s['format']=='koa.knowledge-observations/1' and s['source_sha1']==idx['source_sha1'] and s['publication_authorized'] is False,'Observation scope');need(not set(obs)&set(s['records']),'Duplicate Q');obs.update(s['records'])
    return idx,ni,obs

def maps(v1,v2,idx,ni,reader,ds):
    i=ds['id'];m=check_desc(v1/reader,idx['maps'][i]);n=check_desc(v2/reader,ni['maps'][i]);
    for x in (m,n):
        need(x['reader']==reader and x['publication_authorized'] is False and all(x[k]==ds[k] for k in ('id','namespace_id','graph_sha256')),'Map scope mismatch')
        if reader=='light':need(all(x[k]==ds[k] for k in ('revision','pack_sha256','state_ref','surface_digest')),'Light map scope mismatch')
    need(m['references']==ds['references'],'Mapping drift');return m,n

def build(v1,v2,run,config,out):
    v1,v2,run,config,out=map(guard,(v1,v2,run,config,out));need(not out.exists() and not any((p/'.git').exists() for p in (out,*out.parents)) and all(not out.is_relative_to(p) for p in (v1,v2,run,config.parent)),'New output outside repositories required')
    r1=load(v1/'RAPPORT.json');r2=load(v2/'RAPPORT.json');need(r1['format']=='koa.knowledge-coverage/1' and r2['format']=='koa.knowledge-native-audit/1' and r1['publication_authorized'] is False and r2['publication_authorized'] is False and r2['v1_report_sha256']==sha(raw(v1/'RAPPORT.json')) and sha(raw(config))==r1['kon_config_sha256']==r2['kon_config_sha256'],'KU1/KU2 scope')
    site,h,light,total=read_light(run);kon=read_kon(config);need(h==r1['light_catalog_sha256'] and total==127 and len(light)==77 and len(kon)==20,'Collection scope');cat=uniq(load(site/'data/catalog.json')['entries'],'slug');cfg=uniq(load(config)['datasets'],'id');known=uniq([{'key':(x['reader'],x['id']),**x} for x in r2['rows']],'key')
    out.mkdir(parents=True);report={'format':'koa.knowledge-search-report/1','publication_authorized':False,'v1_report_sha256':sha(raw(v1/'RAPPORT.json')),'v2_report_sha256':sha(raw(v2/'RAPPORT.json')),'config_sha256':sha(raw(config)),'catalog_sha256':h,'readers':{},'rows':[],'translation_sidecars':{}}
    for reader,data in [('light',light),('kon',kon)]:
        idx,ni,obs=projections(v1,v2,r1,r2,reader);need(set(idx['maps'])=={d['id'] for d in data},'Dataset scope');path=out/(reader+'.sqlite');c=database(path,reader);dsmap=uniq(data,'id');targets=cat if reader=='light' else cfg
        try:
            for i,row in targets.items():
                ds=dsmap.get(i);b=None;num=0;docs=0
                if reader=='light':
                    b=check_desc(site,row);need(b['slug']==i and all(b[k]==row[k] for k in ('revision','state_ref','surface_digest')) and b['semantic_authority'] is False,'Bundle scope')
                    base={'id':i,'title':row['title'],'revision':b['revision']}
                else:base={'id':i,'title':row['title']}
                if ds:
                    ds={**ds,**base};m,n=maps(v1,v2,idx,ni,reader,ds);need(known[reader,i]['graph_sha256']==ds['graph_sha256'],'KU2 audit mismatch')
                    if reader=='light':
                        nodes={x['id']:x for x in b['nodes'] if x['kind']=='notion' and not x.get('technical_identifier') and KQ.fullmatch(x['id'])};ls=light_localizations(site,row,b,set(nodes))
                    else:
                        side=pinned(row['external_observations'],row['external_observations_sha256']);g=pinned(row['graph'],ds['graph_sha256']);nodes={k:{} for k in g['entities']};ls=kon_localizations(row,side,set(nodes))
                    need(len(nodes)==ds['notions'] and set(n['definitions'])<=set(nodes),'Notion scope')
                    for k,node in nodes.items():
                        rr=ls.get(k) or cells();label=text(node.get('label'));add(rr,'und','labels',label);ref=m['references'].get(k);definitions(rr,n['definitions'].get(k,[]));external(rr,ref,obs)
                        if reader=='kon' and ref:
                            for o in side['observations'][ref['external_id']].values():add(rr,o.get('locale'),'labels',o.get('term'))
                        insert(c,ds,'notion',k,label,rr,ref);num+=1
                    need(num==known[reader,i]['notions'],'Audit count')
                if reader=='light':
                    docs,hashes=light_docs(c,ds or base,b,site,row)
                    if hashes:report['translation_sidecars'][i]=hashes
                report['rows'].append({'reader':reader,'id':i,'notions':num,'documents':docs});print(reader,i,num,docs,flush=True)
            c.commit();c.execute("INSERT INTO terms(terms) VALUES('optimize')");c.commit();need(c.execute('PRAGMA integrity_check').fetchone()[0]=='ok','SQLite integrity');counts=dict(c.execute('SELECT kind,count(*) FROM occurrences GROUP BY kind'));rows=dict(c.execute('SELECT locale,count(*) FROM terms GROUP BY locale'));need(counts.get('notion')==sum(d['notions'] for d in data),'Index completeness');report['readers'][reader]={'counts':counts,'language_rows':rows,'indexed_notions_with_text':c.execute("SELECT count(DISTINCT o.oid) FROM occurrences o JOIN terms t ON t.oid=o.oid WHERE o.kind='notion'").fetchone()[0]}
        finally:c.close()
        # Streaming digest; index may exceed the JSON reader budget.
        import hashlib
        with path.open('rb') as f:report['readers'][reader].update({'sha256':hashlib.file_digest(f,'sha256').hexdigest(),'bytes':path.stat().st_size})
    need(sha(raw(config))==report['config_sha256'] and sha(raw(site/'data/catalog.json'))==h,'Source changed');put(out/'RAPPORT.json',report);return report

def search(c,q,locale='fr',english=True,original=True,kind='all',dataset='',page=0,all_languages=False):
    need(locale in LANGS and kind in ('all','notion','document') and isinstance(page,int) and 0<=page<=200 and (not dataset or SLUG.fullmatch(dataset)),'Invalid filter');q=q.strip();need(0<len(q)<=160,'Invalid query');c.row_factory=sqlite3.Row
    conditions=[];args=[]
    if kind!='all':conditions.append('o.kind=?');args.append(kind)
    if dataset:conditions.append('o.dataset=?');args.append(dataset)
    where=(' AND '+' AND '.join(conditions)) if conditions else '';limit=30;offset=page*limit
    if ID.fullmatch(q):
        # Identity lookup independent of language and availability of text.
        sql='SELECT o.*,NULL AS locale,NULL AS matched,NULL AS matched_label FROM occurrences o WHERE (local_id=? OR external_id=?)'+where+' ORDER BY dataset,local_id LIMIT ? OFFSET ?';rs=c.execute(sql,[q.upper(),q.upper(),*args,limit+1,offset]).fetchall()
    else:
        tokens=re.findall(r'[^\W_]+',q,flags=re.UNICODE);need(0<len(tokens)<=16,'No searchable words / too many words');expr=' AND '.join('"'+t+'"*' for t in tokens);langs=list(dict.fromkeys([locale]+(list(LANGS) if all_languages else ['en'] if english else [])+(['und'] if original else [])));ph=','.join('?' for _ in langs)
        # Materialize matches once; window function chooses best language row per occurrence.
        sql=f'''WITH hits AS MATERIALIZED (SELECT o.*,t.locale,t.labels AS matched_label,snippet(terms,-1,'[',']',' … ',28) AS matched,bm25(terms,0,0,10,6,3,2,2) AS score FROM terms t JOIN occurrences o ON o.oid=t.oid WHERE terms MATCH ? AND t.locale IN ({ph}) {where}), ranked AS (SELECT *,row_number() OVER(PARTITION BY oid ORDER BY CASE WHEN locale=? THEN 0 ELSE 1 END,score,locale) AS rn FROM hits) SELECT * FROM ranked WHERE rn=1 ORDER BY CASE WHEN locale=? THEN 0 ELSE 1 END,score,dataset,local_id LIMIT ? OFFSET ?'''
        rs=c.execute(sql,[expr,*langs,*args,locale,locale,limit+1,offset]).fetchall()
    result=[]
    for row in rs[:limit]:
        d=dict(row);label=text(d.get('matched_label')).split('\n')[0];label_locale=d['locale'] if label else None
        if not label:
            for l in dict.fromkeys([locale]+(list(LANGS) if all_languages else ['en'] if english else [])+(['und'] if original else [])):
                x=c.execute('SELECT label FROM display_labels WHERE oid=? AND locale=?',(d['oid'],l)).fetchone()
                if x:label=x[0];label_locale=l;break
        d['display_label']=label or d['local_id'];d['label_locale']=label_locale;d.pop('matched_label',None);d.pop('score',None);d.pop('rn',None);result.append(d)
    return {'results':result,'more':len(rs)>limit,'page':page}

def main():
    p=argparse.ArgumentParser();
    for k in ('v1','v2','run','config','output'):p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args();r=build(a.v1,a.v2,a.run,a.config,a.output);print(json.dumps(r['readers'],indent=2))
if __name__=='__main__':main()
