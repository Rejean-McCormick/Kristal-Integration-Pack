"""KU5-D private FTS5 bridge. Explicit authorized scopes; no public API or new index.
The verified KU3 file is read only. An unsupported/ambiguous SQL contract fails closed.
"""
from __future__ import annotations
from collections import Counter
import hashlib, json
from contextlib import closing
from pathlib import Path
import re, sqlite3
from knowledge_composer import FLAGS, LANGS, KQ, bare, need, safe, sha
from identity_resolver import IdentityResolver

def qi(s):
    need(isinstance(s,str) and '\x00' not in s,'Invalid SQL identifier')
    return '"'+s.replace('"','""')+'"'
def col(a,c):return f'{a}.{qi(c)}'
def choose(cols,names):
    return next((x for x in names if x in cols),None)
DATASET=('dataset','dataset_id','kristal','kristal_id','slug','collection_id','graph_id','dataset_slug','kristal_slug','collection_slug')
KIND=('kind','type','record_kind','item_kind','entry_kind','target_kind','record_type','entity_type','item_type','target_type')
LOCAL=('local_id','kq','target_id','source_id','notion_id','entity_id','node_id','object_id','document_id','item_id','identifier','ref','target','key','local_key','source_path','path','id')
LANG=('locale','language','lang','language_code','effective_locale','text_locale','lang_code')
KEYS=('entry_id','record_id','item_id','occurrence_id','target_rowid','entry_rowid','record_rowid','item_rowid','search_id','document_rowid','object_id','doc_id','row_id','rid','oid','uid','item_key','record_key','entry_key','occurrence_key','target_key','rowid_ref','text_id','text_rowid','doc_key','id')
NS=('namespace_id','namespace')
HASH=('graph_sha256','graph_hash','graph_digest')

def schema(db):
    tables={}
    for name,sql in db.execute("SELECT name,sql FROM sqlite_schema WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"):
        cols=[r[1] for r in db.execute(f'PRAGMA table_info({qi(name)})')]
        pk=[r[1] for r in db.execute(f'PRAGMA table_info({qi(name)})') if r[5]]
        fk=[tuple(r) for r in db.execute(f'PRAGMA foreign_key_list({qi(name)})')]
        tables[name]={'columns':cols,'pk':pk,'fk':fk,'sql':sql or ''}
    return tables

def fts_tables(s):return [n for n,v in s.items() if re.match(r'CREATE\s+VIRTUAL\s+TABLE\b',v['sql'],re.I) and re.search(r'\bUSING\s+fts5\s*\(',v['sql'],re.I)]

def identity_cols(cols):
    d,k,i=choose(cols,DATASET),choose(cols,KIND),choose(cols,LOCAL)
    return (d,k,i,choose(cols,NS),choose(cols,HASH)) if d and k and i else None

def regular(s,f):return [n for n in s if n!=f and not any(n.startswith(x+'_') for x in fts_tables(s)) and not re.match(r'CREATE\s+VIRTUAL',s[n]['sql'],re.I)]

def edges(s,a,b):
    """Only explicit key relationships, never a join by KQ or label."""
    ac,bc=s[a]['columns'],s[b]['columns'];out=set()
    for r in s[a]['fk']:
        if r[2]==b and r[3] in ac and r[4] in bc:out.add((r[3],r[4]))
    # A content table explicitly named in the FTS definition pins the rowid relation.
    sql=s[a]['sql'];m=re.search(r"\bcontent\s*=\s*['\"]([^'\"]+)['\"]",sql,re.I)
    if m and m.group(1)==b:
        r=re.search(r"\bcontent_rowid\s*=\s*['\"]([^'\"]+)['\"]",sql,re.I);key=r.group(1) if r else 'rowid'
        if key=='rowid' or key in bc:out.add(('rowid',key))
    for k in KEYS:
        if k not in ac:continue
        if k in bc and k!='id':out.add((k,k))
        if k!='id' and 'id' in bc:out.add((k,'id'))
        if k!='id' and len(s[b]['pk'])==1:out.add((k,s[b]['pk'][0]))
    return sorted(out)

def layout_candidates(s):
    for f in fts_tables(s):
        regs=regular(s,f)
        # Require an identity table independent of FTS to retain exact-ID-only notions.
        for t in regs:
            ic=identity_cols(s[t]['columns'])
            if not ic:continue
            for x,y in edges(s,f,t):
                chain=[(t,x,y)]
                for la,table in [('f',f),('i',t)]:
                    l=choose(s[table]['columns'],LANG)
                    if l:yield f,t,ic,chain,la,l
            for mid in regs:
                if mid==t:continue
                for x,y in edges(s,f,mid):
                    for u,v in edges(s,mid,t):
                        for la,table in [('f',f),('m',mid),('i',t)]:
                            l=choose(s[table]['columns'],LANG)
                            if l:yield f,t,ic,[(mid,x,y),(t,u,v)],la,l

def ident_select(ic,alias='i'):
    return ','.join(col(alias,c) if c else 'NULL' for c in ic)
def join_sql(layout):
    f,t,ic,chain,la,l=layout;sql=f'{qi(f)} f';prev='f'
    for j,(table,x,y) in enumerate(chain):
        alias='i' if j==len(chain)-1 else 'm';sql+=f' JOIN {qi(table)} {alias} ON {col(prev,x)}={col(alias,y)}';prev=alias
    return sql

def validate_identities(db,t,ic,resolver,expected,document_scope):
    # Validate all rows, not just sample hits. The document scope is independent of notion ACL.
    # Qualification uses full reader scope; runtime subset is filtered before any hit is returned.
    r=resolver;book=r._book;counts=Counter();seen=set();notions={};docs=set()
    for d,k,i,ns,h in db.execute(f'SELECT {ident_select(ic)} FROM {qi(t)} i'):
        need(k in ('notion','document') and isinstance(d,str) and isinstance(i,str) and i,'Invalid KU3 identity row')
        key=(d,k,i);need(key not in seen,'Duplicate KU3 occurrence');seen.add(key);counts[k]+=1
        if k=='notion':
            need(d in book.rows and KQ.fullmatch(i),'Invalid notion identity');notions.setdefault(d,set()).add(i)
            ctx=book.rows[d]
            if ns is not None:need(ns==ctx['namespace_id'],'KU3 namespace drift')
            if h is not None:need(bare(h)==bare(ctx['graph_sha256']),'KU3 graph drift')
            if d in r.scope:need(i in r._ids[d],'KU3 notion outside pinned membership')
        else:
            need(book.reader=='light' and d in book.entries,'Document outside reader catalogue');docs.add(d)
    need(dict(counts)==expected['counts'],'KU3 counts mismatch')
    need(set(notions)==set(book.rows),'KU3 notion dataset scope drift')
    for d in r.scope:need(notions[d]==set(r._ids[d]),'KU3 membership drift')
    need(set(document_scope)<=docs,'Unknown authorized document dataset')
    return counts,docs

def validate_layout(db,layout,resolver,expected,document_scope):
    f,t,ic,chain,la,l=layout
    validate_identities(db,t,ic,resolver,expected,document_scope)
    j=join_sql(layout);d,k,i,*_=ic;lc=col(la,l)
    total=db.execute(f'SELECT count(*) FROM {qi(f)}').fetchone()[0]
    n,unique=db.execute(f'SELECT count(*),count(DISTINCT f.rowid) FROM {j}').fetchone()
    need(n==unique==total and total>0,'FTS join loses or duplicates rows')
    langs=dict(db.execute(f'SELECT {lc},count(*) FROM {j} GROUP BY {lc}'))
    need(all(x in (*LANGS,'und') for x in langs),'Unknown FTS locale')
    need(langs==expected['language_rows'],'KU3 language counts mismatch')
    text_count=db.execute(f'SELECT count(*) FROM (SELECT DISTINCT {col("i",d)},{col("i",i)} FROM {j} WHERE {col("i",k)}=?)',('notion',)).fetchone()[0]
    need(text_count==expected['indexed_notions_with_text'],'KU3 text coverage mismatch')
    # Prove equivalence when several SQL paths expose exactly the same row identities.
    digest=hashlib.sha256()
    for row in db.execute(f'SELECT f.rowid,{ident_select(ic)},{lc} FROM {j} ORDER BY f.rowid'):
        digest.update(json.dumps(row,ensure_ascii=False,separators=(',',':')).encode('utf-8')+b'\n')
    return {'fts_rows':total,'language_rows':langs,'indexed_notions_with_text':text_count,'join_sha256':digest.hexdigest()}

class SearchComposer:
    def __init__(self,resolver:IdentityResolver,db_path,expected,*,authorized_document_datasets=()):
        resolver._live();need(isinstance(authorized_document_datasets,(tuple,list,set,frozenset)) and all(isinstance(x,str) for x in authorized_document_datasets),'Explicit document scope required')
        self.resolver=resolver;self.reader=resolver.reader;self.doc_scope=frozenset(authorized_document_datasets);self.closed=True;self.expected=expected
        p=safe(db_path);need(p.stat().st_size==expected['bytes'] and sha(p)==bare(expected['sha256']),'KU3 database digest mismatch')
        need(not any(Path(str(p)+s).exists() for s in ('-wal','-journal','-shm')),'KU3 sidecar present; refuse activation')
        self.db=sqlite3.connect(p.as_uri()+'?mode=ro&immutable=1',uri=True);self.db.execute('PRAGMA query_only=ON');self.db.execute('PRAGMA trusted_schema=OFF')
        try:
            self.schema=schema(self.db);candidates=list(layout_candidates(self.schema));need(0<len(candidates)<=128,'Unsupported or excessive KU3 layout candidates')
            good=[];errors=[]
            for layout in candidates:
                try:stats=validate_layout(self.db,layout,resolver,expected,self.doc_scope);good.append((layout,stats))
                except (ValueError,sqlite3.Error) as e:errors.append(str(e))
            # Different syntactic paths may be equivalent, but never guess between them.
            need(good and len({(x[0][0],x[0][1],x[1]['join_sha256']) for x in good})==1,'KU3 SQL layout not unique: '+str(len(good))+'; '+str(errors[:5]))
            self.layout,self.stats=good[0];self.closed=False
        except BaseException:self.db.close();raise
    def close(self):
        if not self.closed:self.db.close();self.closed=True
    def __enter__(self):return self
    def __exit__(self,*a):self.close()
    def _live(self):need(not self.closed,'Closed search');self.resolver._live()
    def _env(self):return {'reader':self.reader,'ku3_sha256':bare(self.expected['sha256']),'composer_registry_sha256':self.resolver._book.registry_sha256,**FLAGS}
    def _hit(self,d,k,i,locale,rank=None,preview=None):
        if k=='document':
            need(d in self.doc_scope,'Document outside scope');return {'kind':k,'dataset':d,'document_id':i,'matched_locale':locale,'score':rank,'indexed_preview':preview,'preview_kind':'KU3_INDEX_EXCERPT_NOT_DEFINITION','composition_available':False}
        ctx=self.resolver._book.rows[d];r=self.resolver.resolve(d,ctx['namespace_id'],ctx['graph_sha256'],i)
        return {'kind':k,'identity':r['identity'],'mapping':r['mapping'],'matched_locale':locale,'score':rank,'indexed_preview':preview,'preview_kind':'KU3_INDEX_EXCERPT_NOT_DEFINITION','composition_available':True}
    def search(self,query,locale,*,kind='all',limit=20,offset=0):
        self._live();need(isinstance(query,str) and 0<len(query.strip())<=256 and locale in LANGS and kind in ('all','notion','document'),'Invalid search query')
        need(type(limit) is int and 1<=limit<=50 and type(offset) is int and 0<=offset<=10000,'Invalid pagination')
        query=query.strip();f,t,ic,chain,la,l=self.layout;d,k,i,*_=ic;d,k,i=(col('i',v) for v in (d,k,i));lc=col(la,l)
        scopes=[];params=[]
        for typ,ds in [('notion',self.resolver.scope),('document',self.doc_scope)]:
            if ds and kind in ('all',typ):scopes.append(f'({k}=? AND {d} IN ({",".join("?" for _ in ds)}))');params.extend([typ,*sorted(ds)])
        rows=[]
        if scopes:
            filt='('+' OR '.join(scopes)+')'
            if KQ.fullmatch(query):
                sql=f'SELECT {d},{k},{i},NULL,NULL,NULL FROM {qi(t)} i WHERE {k}=\'notion\' AND {i}=? AND {filt} ORDER BY {d},{i} LIMIT ? OFFSET ?';rows=self.db.execute(sql,[query,*params,limit+1,offset]).fetchall()
            else:
                tokens=re.findall(r'[^\W_]+',query,flags=re.UNICODE);need(0<len(tokens)<=20,'Invalid text search tokens')
                match=' AND '.join('"'+x.replace('"','""')+'"' for x in tokens)
                # All matching rows in requested language only (und is explicit, not translated).
                sql=f'''WITH matches AS MATERIALIZED (SELECT {d} AS ds,{k} AS kd,{i} AS ident,{lc} AS loc,bm25({qi(f)}) AS score,snippet({qi(f)},-1,'','',' … ',18) AS preview FROM {join_sql(self.layout)} WHERE {qi(f)} MATCH ? AND {lc} IN (?, 'und') AND {filt}), ranked AS (SELECT *,row_number() OVER(PARTITION BY ds,kd,ident ORDER BY (loc=?) DESC,score,loc) AS rn FROM matches) SELECT ds,kd,ident,loc,score,preview FROM ranked WHERE rn=1 ORDER BY (loc=?) DESC,score,ds,kd,ident LIMIT ? OFFSET ?'''
                rows=self.db.execute(sql,[match,locale,*params,locale,locale,limit+1,offset]).fetchall()
        return {'format':'koa.private-knowledge-search-composition/1',**self._env(),'requested_locale':locale,'language_policy':'REQUESTED_OR_UNDETERMINED_ONLY','next_offset':offset+limit if len(rows)>limit else None,'hits':[self._hit(*r) for r in rows[:limit]]}
    def enrich(self,identity,locale,*,limit=10,offset=0,link_limit=25,link_offset=0):
        self._live();need(isinstance(identity,dict) and set(identity)=={'reader','dataset','namespace_id','graph_sha256','local_id'} and identity['reader']==self.reader,'Invalid search identity')
        a=tuple(identity[k] for k in ('dataset','namespace_id','graph_sha256','local_id'))
        return {'format':'koa.private-enriched-search-hit/1',**self._env(),'composition':self.resolver.compose(*a,locale,limit=limit,offset=offset),'links':self.resolver.links(*a,limit=link_limit,offset=link_offset)}
