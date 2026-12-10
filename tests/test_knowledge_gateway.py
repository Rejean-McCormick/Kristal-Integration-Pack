from __future__ import annotations
import io,json,sys,tempfile,unittest,subprocess,shutil
from pathlib import Path
from contextlib import ExitStack
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE if (HERE/'knowledge_gateway.py').is_file() else HERE.parent/'tools'))
from knowledge_gateway import Gateway,VERSION,serve,encode,sha,MAX_REQUEST
from test_knowledge_search_composer import db_fixture
from test_knowledge_composer import fixture,KnowledgeComposer
from identity_resolver import IdentityResolver
from knowledge_search_composer import SearchComposer

def request(op,params=None,id='1'):return {'protocol':VERSION,'id':id,'op':op,'params':params if params is not None else {}}
class Tests(unittest.TestCase):
    def setUp(self):
        self.stack=ExitStack();self.addCleanup(self.stack.close);self.root=Path(self.stack.enter_context(tempfile.TemporaryDirectory()));self.p,self.r=fixture(self.root);self.db=self.root/'light.sqlite';self.e=db_fixture(self.db,'light');self.b=self.stack.enter_context(KnowledgeComposer(self.p,sha(self.p),'light'));self.res=IdentityResolver(self.b,authorized_datasets=['demo']);self.s=self.stack.enter_context(SearchComposer(self.res,self.db,self.e,authorized_document_datasets=['demo']));self.g=Gateway(self.b,self.res,self.s);ctx=self.res._contexts['demo'];self.i={'reader':'light','dataset':'demo','namespace_id':ctx[0],'graph_sha256':ctx[1],'local_id':'KQ1'}
    def run_frames(self,*frames):
        dst=io.BytesIO();rc=serve(self.g,io.BytesIO(b''.join(encode(x) if isinstance(x,dict) else x for x in frames)),dst);a=[json.loads(x) for x in dst.getvalue().splitlines()];self.assertEqual(a[0]['event'],'ready');return rc,a[1:]
    def test_all_operations(self):
        calls=[request('health'),request('capabilities'),request('search',{'query':'banque','locale':'fr'}),request('documents',{'query':'banque','locale':'fr'}),request('resolve',{'identity':self.i}),request('knowledge',{'identity':self.i,'locale':'fr'}),request('lexical',{'identity':self.i,'locale':'fr'}),request('bridges',{'identity':self.i})];rc,a=self.run_frames(*calls);self.assertEqual(rc,0);self.assertTrue(all(x['ok'] and not x['publication_authorized'] for x in a));self.assertEqual(a[3]['result']['hits'][0]['kind'],'document');self.assertEqual(a[5]['result']['mapping']['mapping_status'],'accepted');self.assertEqual(a[6]['result']['lexical']['state'],'OBSERVATIONS_ONLY')
    def test_no_eager_compose(self):
        self.res.compose=lambda *a,**k:self.fail('Eager composition');rc,a=self.run_frames(request('search',{'query':'banque','locale':'fr'}));self.assertEqual(rc,0);self.assertTrue(a[0]['ok'])
    def test_local_only(self):
        i={**self.i,'local_id':'KQ2'};rc,a=self.run_frames(request('knowledge',{'identity':i,'locale':'fr'}),request('lexical',{'identity':i,'locale':'fr'}));self.assertEqual(rc,0);self.assertTrue(all(x['ok'] for x in a));self.assertIsNone(a[1]['result']['lexical']);self.assertEqual(a[0]['result']['state'],'LOCAL_ONLY')
    def test_reject_cross_scope(self):
        frames=[request('resolve',{'identity':{**self.i,k:v}}) for k,v in [('reader','kon'),('dataset','other'),('graph_sha256','0'*64),('namespace_id','other'),('local_id','KQ999')]];rc,a=self.run_frames(*frames,request('health'));self.assertEqual(rc,0);self.assertTrue(all(not x['ok'] for x in a[:-1]));self.assertTrue(a[-1]['ok'])
    def test_no_q_endpoint(self):
        rc,a=self.run_frames(request('lexical',{'q':'Q1','locale':'fr'}));self.assertFalse(a[0]['ok']);self.assertEqual(rc,0)
    def test_scope_mutation_refused(self):
        rc,a=self.run_frames(request('search',{'query':'banque','locale':'fr','scope':['other']}),request('set_scope',{}),request('health'));self.assertEqual(rc,0);self.assertTrue(all(not x['ok'] for x in a[:2]));self.assertEqual(a[2]['result']['notion_datasets'],['demo'])
    def test_documents_disabled(self):
        with SearchComposer(self.res,self.db,self.e) as s:
            self.g=Gateway(self.b,self.res,s);rc,a=self.run_frames(request('documents',{'query':'banque','locale':'fr'}));self.assertEqual(a[0]['result']['hits'],[])
    def test_bad_params(self):
        rc,a=self.run_frames(*[request('search',{'query':'banque','locale':'fr',**kw}) for kw in ({'limit':True},{'offset':-1},{'locale':[]},{'query':'*'},{'kind':[]})]);self.assertEqual(rc,0);self.assertTrue(all(not x['ok'] for x in a))
    def test_malformed(self):
        rc,a=self.run_frames(b'{"id":"a","id":"b"}\n',b'\xff\n',b'{}\n',request('health'));self.assertEqual(rc,0);self.assertTrue(all(not x['ok'] for x in a[:-1]));self.assertTrue(a[-1]['ok'])
    def test_frame_bound(self):
        rc,a=self.run_frames(b'x'*(MAX_REQUEST+1)+b'\n',request('health'));self.assertEqual(rc,2);self.assertEqual(a[0]['error']['code'],'FRAME_INVALID');self.assertEqual(len(a),1)
    def test_fail_closed(self):
        def fail():raise ValueError('SECRET_PATH')
        self.g.guard=fail;rc,a=self.run_frames(request('health'),request('health'));self.assertEqual(rc,2);self.assertEqual(len(a),1);self.assertEqual(a[0]['error']['code'],'SESSION_FAILED');self.assertNotIn('SECRET_PATH',str(a))
    def test_subprocess_pins_and_protocol(self):
        import knowledge_gateway,knowledge_composer,identity_resolver,knowledge_search_composer
        t=self.root/'tools';t.mkdir();mods={}
        for m in (knowledge_gateway,knowledge_composer,identity_resolver,knowledge_search_composer):
            p=t/Path(m.__file__).name;shutil.copyfile(m.__file__,p);mods[p.name]=sha(p)
        g=self.root/'gateway.json';g.write_bytes(encode({'format':'koa.private-gateway-generation/1','publication_authorized':False,'modules':mods,'registry':{'path':str(self.p),'sha256':sha(self.p)},'readers':{'light':{'database':str(self.db),'expected':self.e,'join_sha256':self.s.stats['join_sha256'],'notion_datasets':['demo'],'document_datasets':['demo']}}}));args=[sys.executable,'-I','-B',str(t/'knowledge_gateway.py'),'--generation',str(g),'--sha256',sha(g),'--reader','light','--dataset','demo'];p=subprocess.run(args,input=encode(request('search',{'query':'KQ1','locale':'fr'}))+encode(request('health')),capture_output=True,timeout=30);self.assertEqual(p.returncode,0,p.stderr);a=[json.loads(x) for x in p.stdout.splitlines()];self.assertEqual(len(a),3);self.assertTrue(a[1]['ok']);self.assertEqual(a[2]['result']['document_datasets'],[])
        bad=subprocess.run(args+['--dataset','other'],input=b'',capture_output=True,timeout=30);self.assertEqual(bad.returncode,2);self.assertEqual(bad.stdout,b'')
        (t/'identity_resolver.py').write_text('raise RuntimeError("must not execute")');bad=subprocess.run(args,input=b'',capture_output=True,timeout=30);self.assertEqual(bad.returncode,2);self.assertEqual(bad.stdout,b'')
if __name__=='__main__':unittest.main(verbosity=2)
