"""Private context resolver for the pinned KU5-B composer, not an ACL service.
No global Q endpoint, no cross-reader traversal, no canonical equivalence inference.
Caller supplies the authorized dataset scope after application access checks.
"""
from __future__ import annotations
from collections import defaultdict
from dataclasses import dataclass, asdict
from knowledge_composer import KnowledgeComposer, KQ, LANGS, FLAGS, bare, need, clone

@dataclass(frozen=True, order=True)
class LocalIdentity:
    reader: str
    dataset: str
    namespace_id: str
    graph_sha256: str
    local_id: str

class IdentityResolver:
    """One reader, one authorized scope, one composer session/thread.
    Uses KU5-B's pinned internal _dataset contract; index lives only in memory.
    Reopen after any generation change; no persistent index or global activation.
    """
    def __init__(self, composer: KnowledgeComposer, *, authorized_datasets):
        need(not composer.closed,'Closed composer')
        need(isinstance(authorized_datasets,(list,tuple,set,frozenset)) and len(authorized_datasets)>0,'Explicit nonempty authorized dataset scope required')
        need(all(isinstance(x,str) for x in authorized_datasets),'Invalid dataset scope')
        scope=frozenset(authorized_datasets)
        need(scope<=set(composer.rows),'Dataset scope outside reader')
        self._book=composer; self.reader=composer.reader; self.scope=scope
        self._contexts={}; self._ids={}; self._refs={}; self._reverse=defaultdict(list)
        for dataset in sorted(scope):
            m,_,ids=composer._dataset(dataset)
            context=(m['namespace_id'],bare(m['graph_sha256']))
            self._contexts[dataset]=context;self._ids[dataset]=frozenset(ids)
            for k,ref in m['references'].items():
                key=LocalIdentity(self.reader,dataset,*context,k)
                self._refs[key]=clone(ref);self._reverse[ref['external_id']].append(key)
        self._reverse={q:tuple(sorted(keys)) for q,keys in self._reverse.items()}
    def _live(self):need(not self._book.closed,'Closed composer')
    def _key(self,dataset,namespace_id,graph_sha256,local_id):
        self._live();need(isinstance(dataset,str) and dataset in self.scope,'Dataset not in authorized scope')
        need(isinstance(local_id,str) and KQ.fullmatch(local_id),'Explicit local KQ required')
        ctx=(namespace_id,bare(graph_sha256));need(ctx==self._contexts[dataset] and local_id in self._ids[dataset],'Local identity outside pinned membership')
        return LocalIdentity(self.reader,dataset,*ctx,local_id)
    def _envelope(self):
        return {'reader':self.reader,'composer_registry_sha256':self._book.registry_sha256,'authorization_policy':'CALLER_AUTHORIZES_PRIVATE_DATASET_SCOPE',**FLAGS}
    def resolve(self,dataset,namespace_id,graph_sha256,local_id):
        k=self._key(dataset,namespace_id,graph_sha256,local_id);ref=self._refs.get(k)
        return {'format':'koa.private-contextual-identity/1',**self._envelope(),'identity':asdict(k),'mapping':clone(ref),'state':'LOCAL_ONLY' if ref is None else 'MAPPED_OBSERVATIONS'}
    def links(self,dataset,namespace_id,graph_sha256,local_id,*,limit=25,offset=0):
        k=self._key(dataset,namespace_id,graph_sha256,local_id)
        need(type(limit) is int and 1<=limit<=100 and type(offset) is int and 0<=offset<=1000000,'Invalid pagination')
        ref=self._refs.get(k); groups=defaultdict(list)
        if ref:
            for dest in self._reverse[ref['external_id']]:groups[dest.dataset].append(dest)
        source_count=len(groups.get(dataset,[]));targets=[]
        for dest_id,keys in sorted(groups.items()):
            if dest_id==dataset:continue # same graph is not inter-Kristal navigation
            ambiguous=source_count>1 or len(keys)>1
            for d in keys:
                dr=self._refs[d];same_local_key=(k.namespace_id,k.local_id)==(d.namespace_id,d.local_id)
                # Never turn shared external observations into semantic identity or routing authorization.
                status='AMBIGUOUS_SHARED_REFERENCE' if ambiguous else ('SHARED_ACCEPTED_REFERENCE' if ref['mapping_status']==dr['mapping_status']=='accepted' else 'SHARED_CANDIDATE_REFERENCE')
                targets.append({'identity':asdict(d),'mapping':clone(dr),'status':status,'source_dataset_matches':source_count,'destination_dataset_matches':len(keys),'same_namespace_and_kq':same_local_key,'automatic_navigation_authorized':False,'semantic_equivalence_approved':False})
        return {'format':'koa.private-contextual-links/1',**self._envelope(),'origin':asdict(k),'source_mapping':clone(ref),'state':'LOCAL_ONLY' if ref is None else 'SHARED_REFERENCES_ONLY','source_dataset_matches':source_count,'total':len(targets),'offset':offset,'next_offset':offset+limit if offset+limit<len(targets) else None,'links':targets[offset:offset+limit]}
    def compose(self,dataset,namespace_id,graph_sha256,local_id,locale,**kwargs):
        k=self._key(dataset,namespace_id,graph_sha256,local_id)
        return self._book.compose(k.dataset,k.namespace_id,k.graph_sha256,k.local_id,locale,**kwargs)
    def stats(self):
        self._live(); shared=ambiguous=0; mapped=0
        for keys in self._reverse.values():
            counts=defaultdict(int)
            for k in keys:counts[k.dataset]+=1
            mapped+=len(keys)
            if len(counts)>1:
                shared+=1;ambiguous+=any(v>1 for v in counts.values())
        notions=sum(map(len,self._ids.values()))
        return {'datasets':len(self.scope),'notions':notions,'mapped_occurrences':mapped,'unmapped_occurrences':notions-mapped,'distinct_q':len(self._reverse),'shared_q_across_datasets':shared,'ambiguous_shared_q':ambiguous}
