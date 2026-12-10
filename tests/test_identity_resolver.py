from __future__ import annotations
import sys,tempfile,unittest
from pathlib import Path
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here if (here/'identity_resolver.py').is_file() else here.parent/'tools'))
from identity_resolver import IdentityResolver
from test_knowledge_composer import fixture, KnowledgeComposer, sha

class Fake:
    def __init__(self,reader='light'):
        self.reader=reader; self.closed=False;self.registry_sha256='a'*64
        self.rows={x:{} for x in ('a','b','c','d')}
        self.data={'a':{'KQ1':'Q1','KQ2':'Q2','KQ3':None},'b':{'KQ1':'Q1','KQ8':'Q2','KQ9':'Q2'},'c':{'KQ5':'Q1'},'d':{'KQ1':'Q9'}}
    def _dataset(self,d):
        refs={k:{'external_id':q,'mapping_status':'accepted' if self.reader=='light' else 'candidate','mapping_id':d+k,'relation':'exactMatch'} for k,q in self.data[d].items() if q}
        return {'namespace_id':'ns:'+d,'graph_sha256':d*64,'references':refs},{},set(self.data[d])
    def compose(self,*args,**kwargs):return args,kwargs

class Tests(unittest.TestCase):
    def setUp(self):self.b=Fake();self.r=IdentityResolver(self.b,authorized_datasets=['a','b','c'])
    def call(self,method,k='KQ1',**kw):return getattr(self.r,method)('a','ns:a','a'*64,k,**kw)
    def test_accepted(self):
        x=self.call('links');self.assertEqual([v['status'] for v in x['links']],['SHARED_ACCEPTED_REFERENCE']*2);self.assertEqual(x['total'],2);self.assertFalse(x['semantic_equivalence_approved']);self.assertFalse(x['links'][0]['automatic_navigation_authorized'])
    def test_candidate(self):
        self.r=IdentityResolver(Fake('kon'),authorized_datasets=['a','b']);self.assertEqual(self.call('links')['links'][0]['status'],'SHARED_CANDIDATE_REFERENCE')
    def test_ambiguous(self):
        x=self.call('links','KQ2');self.assertEqual(x['total'],2);self.assertTrue(all(v['status']=='AMBIGUOUS_SHARED_REFERENCE' for v in x['links']));self.assertEqual(x['links'][0]['destination_dataset_matches'],2)
        x=self.r.links('b','ns:b','b'*64,'KQ8');self.assertEqual(x['links'][0]['source_dataset_matches'],2);self.assertEqual(x['links'][0]['status'],'AMBIGUOUS_SHARED_REFERENCE')
    def test_unmapped(self):
        self.assertEqual(self.call('resolve','KQ3')['state'],'LOCAL_ONLY');self.assertEqual(self.call('links','KQ3')['total'],0)
    def test_bad_context(self):
        for args in [('d','ns:d','d'*64,'KQ1'),('a','ns:b','a'*64,'KQ1'),('a','ns:a','b'*64,'KQ1'),('a','ns:a','a'*64,'Q1'),('a','ns:a','a'*64,'KQ99')]:
            with self.assertRaises(ValueError):self.r.resolve(*args)
    def test_no_kq_only_merge(self):
        self.r=IdentityResolver(self.b,authorized_datasets=['a','d']);self.assertEqual(self.call('links')['total'],0)
    def test_scope_required(self):
        for s in ([],['missing'],'a',None):
            with self.assertRaises(ValueError):IdentityResolver(self.b,authorized_datasets=s)
    def test_pagination(self):
        a=self.call('links',limit=1);b=self.call('links',limit=1,offset=a['next_offset']);self.assertNotEqual(a['links'],b['links']);self.assertIsNone(b['next_offset'])
        for kw in ({'limit':0},{'limit':True},{'offset':-1},{'limit':101}):
            with self.assertRaises(ValueError):self.call('links',**kw)
    def test_isolation(self):
        x=self.call('resolve');x['mapping']['mapping_status']='bad';self.assertEqual(self.call('resolve')['mapping']['mapping_status'],'accepted')
    def test_closed(self):
        self.b.closed=True
        with self.assertRaises(ValueError):self.call('resolve')
    def test_stats(self):self.assertEqual(self.r.stats(),{'datasets':3,'notions':7,'mapped_occurrences':6,'unmapped_occurrences':1,'distinct_q':2,'shared_q_across_datasets':2,'ambiguous_shared_q':1})
    def test_real_composer_fixture(self):
        with tempfile.TemporaryDirectory() as t:
            p,r=fixture(Path(t))
            for reader in ('light','kon'):
                with KnowledgeComposer(p,sha(p),reader) as b:
                    resolver=IdentityResolver(b,authorized_datasets=['demo']);d=r['datasets'][reader][0];args=('demo',d['namespace_id'],d['graph_sha256'],'KQ1');self.assertEqual(resolver.resolve(*args)['mapping']['mapping_status'],'accepted' if reader=='light' else 'candidate');self.assertEqual(resolver.links(*args)['total'],0);self.assertEqual(resolver.compose(*args,'fr')['reader'],reader);self.assertEqual(resolver.compose(*args[:3],'KQ2','fr')['state'],'LOCAL_ONLY')
if __name__=='__main__':unittest.main(verbosity=2)
