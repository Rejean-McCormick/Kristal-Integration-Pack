"""KU5-E: private, serial JSON Lines gateway; no HTTP, no ACL authority."""
from __future__ import annotations
import argparse, hashlib, json, re, sys
from pathlib import Path
from contextlib import ExitStack

VERSION='koa.private-knowledge-gateway/1'
LANGS=('fr','en','es','it','fi','de')
OPS=('health','capabilities','search','documents','resolve','knowledge','lexical','bridges')
FLAGS={'publication_authorized':False,'semantic_authority':False,'semantic_equivalence_approved':False,'canonical_mutation':False,'rights_status':'NOT_REVIEWED_FOR_PUBLICATION'}
MAX_REQUEST=16384
MAX_RESPONSE=8*1024*1024
class Rejected(ValueError): pass

def check(ok,msg):
    if not ok: raise Rejected(msg)
def safe(p):
    p=Path(p).absolute()
    if any(x.is_symlink() or getattr(x,'is_junction',lambda:False)() for x in (p,*p.parents)):raise ValueError('Linked path refused')
    return p
def sha(p):
    with safe(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def pinned(p,h):
    p=safe(p)
    if not isinstance(h,str) or not re.fullmatch('[0-9a-f]{64}',h) or sha(p)!=h:raise ValueError('Pinned file drift')
    return p
def strict_json(raw):
    def pairs(items):
        result={}
        for k,v in items:
            if k in result:raise Rejected('Duplicate JSON key')
            result[k]=v
        return result
    def constant(_):raise Rejected('Invalid JSON constant')
    return json.loads(raw.decode('utf-8'),object_pairs_hook=pairs,parse_constant=constant)
def encode(x):return json.dumps(x,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode('utf-8')+b'\n'
def keys(p,required,optional=()):
    check(isinstance(p,dict) and set(required)<=set(p)<=set(required)|set(optional),'Invalid operation parameters')
def integer(p,k,default,lo,hi):
    v=p.get(k,default);check(type(v) is int and lo<=v<=hi,'Invalid pagination');return v
def locale(p):
    v=p.get('locale');check(isinstance(v,str) and v in LANGS,'Unsupported locale');return v

def signature(p):
    p=safe(p);s=p.stat();return s.st_size,s.st_mtime_ns,s.st_ctime_ns

class Gateway:
    def __init__(self,book,resolver,search,*,guard=lambda:None):
        self.book=book;self.resolver=resolver;self.searcher=search;self.guard=guard;self.reader=book.reader
    def identity(self,p):
        i=p.get('identity');fields=('reader','dataset','namespace_id','graph_sha256','local_id')
        check(isinstance(i,dict) and set(i)==set(fields) and all(isinstance(i[k],str) and len(i[k])<=1024 for k in fields),'Full contextual identity required')
        check(i['reader']==self.reader and i['dataset'] in self.resolver.scope,'Identity outside authorized scope')
        ctx=self.resolver._contexts[i['dataset']]
        check(i['namespace_id']==ctx[0] and i['graph_sha256'].removeprefix('sha256:')==ctx[1] and i['local_id'] in self.resolver._ids[i['dataset']],'Identity outside pinned membership')
        return tuple(i[k] for k in fields[1:])
    def dispatch(self,op,p):
        self.guard()
        if op in ('health','capabilities'):
            keys(p,());return {'state':'READY','reader':self.reader,'registry_sha256':self.book.registry_sha256,'ku3_sha256':self.searcher.expected['sha256'],'operations':list(OPS),'languages':list(LANGS),'notion_datasets':sorted(self.resolver.scope),'document_datasets':sorted(self.searcher.doc_scope),'authorization_policy':'TRUSTED_PARENT_PROCESS_FIXED_SCOPE','transport':'PRIVATE_STDIO_JSONL',**FLAGS}
        if op in ('search','documents'):
            keys(p,('query','locale'),('kind','limit','offset') if op=='search' else ('limit','offset'))
            q=p['query'];check(isinstance(q,str) and 0<len(q.strip())<=256,'Invalid query');q=q.strip()
            check(re.fullmatch(r'KQ[1-9][0-9]*',q) or 0<len(re.findall(r'[^\W_]+',q))<=20,'Invalid query tokens')
            k='document' if op=='documents' else p.get('kind','all');check(isinstance(k,str) and k in ('all','notion','document'),'Invalid kind')
            return self.searcher.search(q,locale(p),kind=k,limit=integer(p,'limit',20,1,50),offset=integer(p,'offset',0,0,10000))
        if op=='resolve':
            keys(p,('identity',));return self.resolver.resolve(*self.identity(p))
        if op=='bridges':
            keys(p,('identity',),('limit','offset'));return self.resolver.links(*self.identity(p),limit=integer(p,'limit',25,1,100),offset=integer(p,'offset',0,0,1000000))
        if op in ('knowledge','lexical'):
            keys(p,('identity','locale'),('limit','offset','review'));a=self.identity(p);l=locale(p);review=p.get('review')
            # The pinned diK module defines the valid review filters. No guessed status.
            if review is not None:
                allowed=getattr(sys.modules.get(type(self.book.lex).__module__),'REVIEW',None)
                if allowed is None:allowed=type(self.book.lex).consult.__globals__.get('REVIEW',())
                check(isinstance(review,str) and review in allowed,'Unknown review filter')
            card=self.resolver.compose(*a,l,limit=integer(p,'limit',10,1,25),offset=integer(p,'offset',0,0,1000000),review=review)
            if op=='knowledge':return card
            return {'format':'koa.private-gateway-lexical/1','reader':self.reader,'identity':self.resolver.resolve(*a)['identity'],'mapping':card['mapping'],'lexical':card['lexical'],'state':card['state'],**FLAGS}
        raise Rejected('Unknown operation')

def serve(g,inp,out):
    def send(x):
        raw=encode(x)
        if len(raw)>MAX_RESPONSE:raw=encode({'protocol':VERSION,'id':x.get('id'),'ok':False,'error':{'code':'RESPONSE_TOO_LARGE','message':'Reduce page size'},**FLAGS})
        out.write(raw);out.flush()
    send({'protocol':VERSION,'event':'ready','reader':g.reader,**FLAGS})
    while True:
        raw=inp.readline(MAX_REQUEST+1)
        if not raw:return 0
        rid=None
        if len(raw)>MAX_REQUEST or not raw.endswith(b'\n'):
            send({'protocol':VERSION,'id':None,'ok':False,'error':{'code':'FRAME_INVALID','message':'Frame too large or incomplete; session closed'},**FLAGS});return 2
        try:
            req=strict_json(raw);keys(req,('protocol','id','op','params'));check(req['protocol']==VERSION,'Unsupported protocol');check(isinstance(req['id'],str) and 1<=len(req['id'])<=64 and re.fullmatch(r'[A-Za-z0-9_.-]+',req['id']),'Invalid request id');rid=req['id'];check(isinstance(req['op'],str) and req['op'] in OPS,'Unknown operation');data=g.dispatch(req['op'],req['params']);g.guard();send({'protocol':VERSION,'id':rid,'ok':True,'result':data,**FLAGS})
        except (Rejected,UnicodeError,json.JSONDecodeError,RecursionError) as e:
            send({'protocol':VERSION,'id':rid,'ok':False,'error':{'code':'REQUEST_REJECTED','message':str(e)[:160] if isinstance(e,Rejected) else 'Malformed JSON'},**FLAGS})
        except Exception:
            # Integrity/engine errors are not ordinary invalid requests. Fail closed, no paths/text leaked.
            send({'protocol':VERSION,'id':rid,'ok':False,'error':{'code':'SESSION_FAILED','message':'Generation or engine failed; restart after verification'},**FLAGS});return 2

def open_gateway(stack,generation,h,reader,notions,documents):
    gp=pinned(generation,h);g=strict_json(gp.read_bytes());check(g['format']=='koa.private-gateway-generation/1' and g['publication_authorized'] is False,'Invalid generation');check(reader in ('light','kon'),'Invalid reader');check(bool(notions),'Explicit notion scope required');check(len(set(notions))==len(notions) and len(set(documents))==len(documents),'Duplicate scope')
    tools=safe(Path(__file__).parent)
    for name,digest in g['modules'].items():
        check(name in ('knowledge_composer.py','identity_resolver.py','knowledge_search_composer.py','knowledge_gateway.py'),'Unknown module');pinned(tools/name,digest)
    check(set(g['modules'])=={'knowledge_composer.py','identity_resolver.py','knowledge_search_composer.py','knowledge_gateway.py'},'Missing module pins')
    sys.path.insert(0,str(tools))
    from knowledge_composer import KnowledgeComposer
    from identity_resolver import IdentityResolver
    from knowledge_search_composer import SearchComposer
    for mod in ('knowledge_composer','identity_resolver','knowledge_search_composer'):
        check(Path(sys.modules[mod].__file__).resolve()==(tools/(mod+'.py')).resolve(),'Imported module outside pinned directory')
    p=g['registry'];r=g['readers'][reader];check(set(notions)<=set(r['notion_datasets']) and set(documents)<=set(r['document_datasets']),'Scope outside pinned generation')
    book=stack.enter_context(KnowledgeComposer(p['path'],p['sha256'],reader));resolver=IdentityResolver(book,authorized_datasets=notions);search=stack.enter_context(SearchComposer(resolver,r['database'],r['expected'],authorized_document_datasets=documents))
    check(search.stats['join_sha256']==r['join_sha256'],'KU3 join drift')
    paths=[gp,Path(p['path']),Path(r['database']),*[tools/n for n in g['modules']]];sigs=[signature(x) for x in paths]
    def guard():
        if [signature(x) for x in paths]!=sigs or any(Path(r['database']+s).exists() for s in ('-wal','-shm','-journal')):raise ValueError('Active generation changed')
        if hasattr(book.lex,'_stable'):book.lex._stable()
    return Gateway(book,resolver,search,guard=guard)

def main():
    p=argparse.ArgumentParser();p.add_argument('--generation',required=True);p.add_argument('--sha256',required=True);p.add_argument('--reader',choices=('light','kon'),required=True);p.add_argument('--dataset',action='append',required=True);p.add_argument('--document-dataset',action='append',default=[]);a=p.parse_args()
    try:
        with ExitStack() as s:return serve(open_gateway(s,a.generation,a.sha256,a.reader,a.dataset,a.document_dataset),sys.stdin.buffer,sys.stdout.buffer)
    except Exception:
        print('KU5-E startup refused; verify generation, dependencies and authorized scope.',file=sys.stderr);return 2
if __name__=='__main__':sys.exit(main())
