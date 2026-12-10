"""Private KU5-B composition of existing, pinned knowledge projections.
Not an authorization service, canonical identity resolver, or public API.
One reader/session, one thread. Caller authorizes access first.
"""
from __future__ import annotations
from collections import OrderedDict
from contextlib import ExitStack
import hashlib, json, re, types
from pathlib import Path

LANGS=('fr','en','es','it','fi','de')
KQ=re.compile(r'KQ[1-9][0-9]*\Z'); Q=re.compile(r'Q[1-9][0-9]{0,17}\Z'); ID=re.compile(r'[a-z0-9][a-z0-9_-]{0,99}\Z')
FLAGS={'publication_authorized':False,'semantic_authority':False,'canonical_mutation':False,'semantic_equivalence_approved':False,'rights_status':'NOT_REVIEWED_FOR_PUBLICATION'}
def need(ok,msg):
    if not ok: raise ValueError(msg)
def safe(p):
    p=Path(p).absolute(); need(not any(x.is_symlink() or getattr(x,'is_junction',lambda:False)() for x in (p,*p.parents)), 'Linked path refused'); return p

def bare(h):
    need(isinstance(h,str) and re.fullmatch(r'(?:sha256:)?[0-9a-f]{64}',h),'Invalid SHA256');return h.removeprefix('sha256:')
def digest(b):return hashlib.sha256(b).hexdigest()
def sha(p):
    with safe(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(p,h,size=None):
    p=safe(p); n=p.stat().st_size; need(0<n<=256*1024*1024 and (size is None or n==size),'Invalid size: '+p.name)
    b=p.read_bytes();need(digest(b)==bare(h),'Digest mismatch: '+p.name);x=json.loads(b);need(isinstance(x,dict),'Expected object');return x

def part(root,d,name):
    need(d['path']==name and '/' not in name and '\\' not in name,'Descriptor mismatch');return read(root/name,d['sha256'],d['bytes'])
def clone(x):return json.loads(json.dumps(x,ensure_ascii=False))
def private(x):need(x.get('publication_authorized') is False,'Publication flag mismatch')
def scope(x,reader,fmt):private(x);need(x.get('reader')==reader and x.get('format')==fmt,'Reader/format mismatch')
def load_lexical(p,h):
    p=safe(p);b=p.read_bytes();need(digest(b)==bare(h),'diK module drift');m=types.ModuleType('_ku5b_pinned_dik_lexical');m.__file__=str(p);exec(compile(b,str(p),'exec'),m.__dict__);return m.LexicalBook

def language_field(cells,lang,key):
    for l in dict.fromkeys((lang,'en')):
        row=cells.get(l,{})
        if row.get(key):return {'value':row[key],'requested_locale':lang,'effective_locale':l,'state':'EXACT' if l==lang else 'ENGLISH_FALLBACK','source_cell_state':row.get('state')}
    return {'value':None,'requested_locale':lang,'effective_locale':None,'state':'NOT_OBSERVED','source_cell_state':cells.get(lang,{}).get('state')}

class KnowledgeComposer:
    def __init__(self,registry,registry_sha256,reader):
        need(reader in ('light','kon'),'Explicit reader required');self.reader=reader;self.registry_sha256=bare(registry_sha256);self.r=read(registry,registry_sha256);self.stack=ExitStack();self.cache=OrderedDict();self.closed=True
        try:self._open()
        except BaseException:self.stack.close();raise
        self.closed=False
    def _open(self):
        r=self.r;private(r);need(r['format']=='koa.private-knowledge-composer-generation/1' and r['semantic_authority'] is False,'Registry contract'); reader=self.reader
        self.roots={k:safe(Path(r['sources'][k]['root'])/reader) for k in ('ku1','ku2','ku4b')};self.idx={k:part(self.roots[k],r['sources'][k]['indices'][reader],'index.json') for k in self.roots}
        a,b,c=(self.idx[k] for k in ('ku1','ku2','ku4b'))
        for x,fmt in [(a,'koa.knowledge-index/1'),(b,'koa.knowledge-native-index/1'),(c,'koa.encyclopedic-references-index/1')]:scope(x,reader,fmt)
        ah=r['sources']['ku1']['indices'][reader]['sha256'];need(a['semantic_authority'] is False and a['source_sha1']==c['source_sha1']==r['source_sha1'] and tuple(a['locales'])==LANGS,'V6/locale drift');need(b['v1_index_sha256']==c['ku1_index_sha256']==ah and c['complete'] is True and c['semantic_authority'] is False and c['mapping_policy']==('accepted_exact_only' if reader=='light' else 'candidate_exact_only'),'Dependency drift')
        need(a['catalog_sha256']==b['catalog_sha256']==(r['catalog_sha256'] if reader=='light' else None),'Catalogue drift')
        self.rows={x['id']:x for x in r['datasets'][reader]};need(len(self.rows)==len(r['datasets'][reader]) and set(a['maps'])==set(b['maps'])==set(self.rows),'Dataset scope mismatch')
        self.identity_source=r['identity_sources'][reader];self.identity=read(self.identity_source['path'],self.identity_source['sha256'])
        if reader=='light':
            need(self.identity['format']=='konstellation.light-catalog/1.0' and self.identity['lexical_source']=='dik-private-local-candidates-v1' and (Path(self.identity_source['path']).parent.parent/'PRIVATE-DO-NOT-PUBLISH.txt').is_file(),'Private catalogue required')
            self.entries={x['slug']:x for x in self.identity['entries']};need(len(self.entries)==len(self.identity['entries']) and set(self.rows)<=set(self.entries),'Light catalogue scope')
        else:
            need(self.identity['profile']=='konstellation.v11-local-reader/0.1' and self.identity['mode']=='local-only' and self.identity['principals']==['local-user'],'Private configuration required');self.entries={x['id']:x for x in self.identity['datasets']};need(len(self.entries)==len(self.identity['datasets']) and set(self.entries)==set(self.rows),'Kon scope mismatch')
        lex=r['lexical']; lr=read(lex['registry'],lex['sha256']);private(lr);need(lr['ku1_indices'][reader]==ah and lr['sources']['ku4c']['indices'][reader]==lex['ku4c_indices'][reader] and lr['source_sha1']==r['source_sha1'],'diK generation mismatch')
        book=load_lexical(lex['module'],lex['module_sha256']);self.lex=self.stack.enter_context(book(lex['registry'],lex['sha256'],reader))
    def __enter__(self):need(not self.closed,'Closed composer');return self
    def __exit__(self,*args):self.close()
    def close(self):self.stack.close();self.cache.clear();self.closed=True
    def _cached(self,key,fn):
        if key not in self.cache:
            self.cache[key]=fn()
            if len(self.cache)>12:self.cache.popitem(last=False)
        self.cache.move_to_end(key);return self.cache[key]
    def _dataset(self,ident):
        need(isinstance(ident,str) and ID.fullmatch(ident) and ident in self.rows,'Dataset outside scope')
        def load():
            r=self.rows[ident];e=self.entries[ident];m=part(self.roots['ku1'],self.idx['ku1']['maps'][ident],f'map-{ident}.json');n=part(self.roots['ku2'],self.idx['ku2']['maps'][ident],f'native-{ident}.json')
            scope(m,self.reader,'koa.knowledge-map/1');scope(n,self.reader,'koa.knowledge-native-map/1')
            keys=('id','namespace_id','graph_sha256')+ (('revision','state_ref','pack_sha256','surface_digest') if self.reader=='light' else ())
            need(all(m[k]==n[k]==r[k] for k in keys) and m['notions']==r['notions'],'Dataset identity mismatch')
            if self.reader=='light':
                h=bare(e['sha256']);need(e['path']==f'data/pack-{h}.json' and bare(m['pack_sha256'])==h and all(e[k]==r[k] for k in ('revision','state_ref','surface_digest')),'Light pack scope mismatch')
                p=Path(self.identity_source['path']).parent/e['path'].split('/')[-1];g=read(p,h,e['bytes']);need(g['slug']==ident and g['semantic_authority'] is False and g['view_kind']=='derived-public-knowledge' and all(g[k]==r[k] for k in ('revision','state_ref','surface_digest')),'Light pack mismatch')
                ids={x['id'] for x in g['nodes'] if x['kind']=='notion' and not x.get('technical_identifier') and KQ.fullmatch(x['id'])}
            else:
                g=read(e['graph'],r['graph_sha256']);need(g['namespace_id']==r['namespace_id'] and g['artifact_type']=='kristal_semantic_graph','Kon graph mismatch');ids=set(g['entities'])
            need(len(ids)==r['notions'] and all(KQ.fullmatch(x) for x in ids) and set(m['references'])<=ids and set(n['definitions'])<=ids,'Membership mismatch')
            for ref in m['references'].values():need(Q.fullmatch(ref['external_id']) and ref['relation']=='exactMatch' and ref['mapping_status']==('accepted' if self.reader=='light' else 'candidate') and isinstance(ref['mapping_id'],str) and ref['mapping_id'],'Mapping policy mismatch')
            if 'mapped' in r:need(len(m['references'])==r['mapped'] and len({v['external_id'] for v in m['references'].values()})==r['distinct_q'],'Dataset mapping count mismatch')
            for defs in n['definitions'].values():
                need(isinstance(defs,list) and all(d['kind'] in ('native_definition_assertion','dictionary_definition') and d['validation']=='SOURCE_DECLARED_NOT_INDEPENDENTLY_VERIFIED' and isinstance(d['locale'],str) and isinstance(d['text'],str) and d['text'].strip() for d in defs),'Invalid native definitions')
            return m,n,ids
        return self._cached(('dataset',ident),load)
    def _shard(self,source,key):
        def load():
            x=part(self.roots[source],self.idx[source]['shards'][key],f'q-{key}.json');private(x)
            if source=='ku1':need(x['format']=='koa.knowledge-observations/1' and x['source_sha1']==self.r['source_sha1'],'KU1 shard scope')
            else:scope(x,self.reader,'koa.encyclopedic-references-shard/1')
            rows=x['records'];need(all(Q.fullmatch(q) and int(q[1:])%256==int(key) for q in rows),'Shard bucket mismatch')
            if source=='ku4b':need(all(v['qid']==q and v['state'] in ('FOUND','UNLOCATED') for q,v in rows.items()),'Invalid B row')
            return rows
        return self._cached((source,key),load)
    def compose(self,dataset,namespace_id,graph_sha256,local_id,locale,*,limit=10,offset=0,review=None):
        need(not self.closed,'Closed composer');need(locale in LANGS and isinstance(local_id,str) and KQ.fullmatch(local_id),'Explicit KQ and locale required');need(type(limit) is int and 1<=limit<=25 and type(offset) is int and 0<=offset<=1000000,'Invalid pagination')
        m,n,ids=self._dataset(dataset);need(namespace_id==m['namespace_id'] and bare(graph_sha256)==m['graph_sha256'] and local_id in ids,'Local identity outside pinned membership')
        defs=n['definitions'].get(local_id,[]);ref=m['references'].get(local_id);result={'format':'koa.private-knowledge-composition/1','reader':self.reader,'dataset':dataset,'namespace_id':namespace_id,'graph_sha256':m['graph_sha256'],'local_id':local_id,'requested_locale':locale,'registry_sha256':self.registry_sha256,'source_indices':{k:self.r['sources'][k]['indices'][self.reader]['sha256'] for k in self.roots},'native':{'state':'SOURCE_DECLARED' if defs else 'NO_PROJECTED_DEFINITION','requested_locale_definitions':[d for d in defs if d['locale']==locale],'other_locale_definitions':[d for d in defs if d['locale']!=locale]},'mapping':ref,'external':None,'encyclopedic':None,'lexical':None,'state':'LOCAL_ONLY' if ref is None else 'MAPPED_OBSERVATIONS','authorization_policy':'CALLER_AUTHORIZES_PRIVATE_READER','definition_policy':'NO_SYNTHETIC_DEFINITION',**FLAGS}
        if ref:
            q=ref['external_id'];key=f'{int(q[1:])%256:03}';o=self._shard('ku1',key)[q];b=self._shard('ku4b',key)[q];lex=self.lex.consult(q,locale,limit=limit,offset=offset,review=review);need(lex['state']=='OBSERVATIONS_ONLY' and lex['external_q']==q and lex['reader']==self.reader,'Lexical scope mismatch')
            result.update(external={'mapping_status':ref['mapping_status'],'kind':'WIKIDATA_OBSERVATION','observation':o,'description':language_field(o['languages'],locale,'description'),'aliases':language_field(o['languages'],locale,'aliases')},encyclopedic={'mapping_status':ref['mapping_status'],'kind':'ENCYCLOPEDIC_REFERENCE_OBSERVATION','observation':b,'index_revision_policy':'NO_ARTICLE_CONTENT_OR_REVISION_EQUIVALENCE_CLAIM'},lexical=lex)
        return clone(result)
    def verify_all(self):
        """Activation-only complete verification of maps, membership, shards and lexical scope."""
        need(not self.closed,'Closed composer');qs=set();notions=mapped=defs=0;sample_mapped=sample_unmapped=sample_native=None
        for i,r in self.rows.items():
            m,n,ids=self._dataset(i);notions+=len(ids);mapped+=len(m['references']);defs+=sum(map(len,n['definitions'].values()));qs.update(x['external_id'] for x in m['references'].values())
            if sample_mapped is None and m['references']:sample_mapped=(i,r,next(iter(m['references'])))
            if sample_unmapped is None and ids-set(m['references']):sample_unmapped=(i,r,sorted(ids-set(m['references']))[0])
            if sample_native is None and n['definitions']:sample_native=(i,r,next(iter(n['definitions'])))
        for s in ('ku1','ku4b'):
            seen=set()
            for key in self.idx[s]['shards']:
                need(re.fullmatch(r'[0-9]{3}',key) and int(key)<256,'Invalid bucket');rows=self._shard(s,key);need(not seen.intersection(rows),'Duplicate Q');seen.update(rows)
            need(seen==qs,'Incomplete shard scope')
        lex=self.lex.verify_all();need(lex['scope_q']==len(qs) and self.lex._scope==qs,'diK scope mismatch')
        samples={}
        for k,v in [('mapped',sample_mapped),('unmapped',sample_unmapped),('native',sample_native)]:
            if v is None:samples[k]='NOT_PRESENT';continue
            i,r,id=v;x=self.compose(i,r['namespace_id'],r['graph_sha256'],id,'fr',limit=1)
            need((k!='mapped' or x['mapping'] is not None) and (k!='unmapped' or x['mapping'] is None) and (k!='native' or x['native']['state']=='SOURCE_DECLARED'),'Composition sample failed');samples[k]='OK'
        return {'datasets':len(self.rows),'notions':notions,'mapped_occurrences':mapped,'distinct_q':len(qs),'native_definition_records':defs,'all_maps_membership_and_shards_verified':True,'lexical':lex,'samples':samples}
