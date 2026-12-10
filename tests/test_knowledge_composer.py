from __future__ import annotations
import json, tempfile, unittest, sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent if (Path(__file__).resolve().parent/'knowledge_composer.py').exists() else Path(__file__).resolve().parents[1]/'tools'))
from knowledge_composer import KnowledgeComposer, digest, sha, language_field, LANGS

H='a'*64; V='b'*40

def put(p,x):
    p.parent.mkdir(parents=True,exist_ok=True);b=json.dumps(x,sort_keys=True).encode();p.write_bytes(b);return {'path':p.name,'bytes':len(b),'sha256':'sha256:'+digest(b)}

def fixture(root):
    private={'publication_authorized':False};sources={k:{'root':str(root/k),'indices':{}} for k in ('ku1','ku2','ku4b')};datasets={};identity={};cindices={};aindices={};q='Q1'
    for reader in ('light','kon'):
        tag='accepted' if reader=='light' else 'candidate';common={**private,'reader':reader};nspace='ns:'+reader;ident='demo';r={'id':ident,'namespace_id':nspace,'graph_sha256':H,'notions':2};native={'KQ2':[{'kind':'native_definition_assertion','text':'texte','locale':'und','validation':'SOURCE_DECLARED_NOT_INDEPENDENTLY_VERIFIED','assertion_id':'KA1','predicate':'KP1','source_refs':[],'qualifiers':[],'predicate_evidence':{}}]}
        if reader=='light':
            site=root/'site';site.mkdir();(site/'PRIVATE-DO-NOT-PUBLISH.txt').touch();scope={'revision':'rev','state_ref':'state','surface_digest':'surface'};p={'slug':ident,'semantic_authority':False,'view_kind':'derived-public-knowledge',**scope,'nodes':[{'id':'KQ1','kind':'notion'},{'id':'KQ2','kind':'notion'},{'id':'KQ3','kind':'valeur'}]};b=json.dumps(p,sort_keys=True).encode();h=digest(b);pack=site/'data'/f'pack-{h}.json';pack.parent.mkdir();pack.write_bytes(b);r.update(scope,pack_sha256='sha256:'+h);x=site/'data/catalog.json';cat=put(x,{'format':'konstellation.light-catalog/1.0','lexical_source':'dik-private-local-candidates-v1','entries':[{'slug':ident,**scope,'path':'data/'+pack.name,'sha256':'sha256:'+h,'bytes':len(b)}]});catalog=cat['sha256'][7:];identity[reader]={'path':str(x),'sha256':catalog}
        else:
            g=root/'graph.json';d=put(g,{'namespace_id':nspace,'artifact_type':'kristal_semantic_graph','entities':['KQ1','KQ2']});r['graph_sha256']=d['sha256'][7:];x=root/'config.json';d=put(x,{'profile':'konstellation.v11-local-reader/0.1','mode':'local-only','principals':['local-user'],'datasets':[{'id':ident,'graph':str(g)}]});identity[reader]={'path':str(x),'sha256':d['sha256'][7:]}
        datasets[reader]=[r];a=root/'ku1'/reader;b=root/'ku2'/reader;c=root/'ku4b'/reader;ref={'external_id':q,'mapping_id':'m1','mapping_status':tag,'relation':'exactMatch'};m=put(a/'map-demo.json',{'format':'koa.knowledge-map/1',**common,**r,'references':{'KQ1':ref}});n=put(b/'native-demo.json',{'format':'koa.knowledge-native-map/1',**common,**r,'definitions':native});s=put(a/'q-001.json',{'format':'koa.knowledge-observations/1',**private,'source_sha1':V,'records':{q:{'languages':{'en':{'label':'bank','description':'english description','aliases':['bank'],'state':'FOUND'},'fr':{'label':'banque','description':None,'aliases':['banque'],'state':'FOUND'}},'revision':1}}});catsha=catalog if reader=='light' else None
        ai=put(a/'index.json',{'format':'koa.knowledge-index/1',**common,'semantic_authority':False,'source_sha1':V,'locales':list(LANGS),'catalog_sha256':catsha,'maps':{'demo':m},'shards':{'001':s}});bi=put(b/'index.json',{'format':'koa.knowledge-native-index/1',**common,'v1_index_sha256':ai['sha256'],'catalog_sha256':catsha,'maps':{'demo':n}});s=put(c/'q-001.json',{'format':'koa.encyclopedic-references-shard/1',**common,'records':{q:{'qid':q,'state':'UNLOCATED'}}});ci=put(c/'index.json',{'format':'koa.encyclopedic-references-index/1',**common,'source_sha1':V,'semantic_authority':False,'complete':True,'mapping_policy':tag+'_exact_only','ku1_index_sha256':ai['sha256'],'shards':{'001':s}})
        for k,d in [('ku1',ai),('ku2',bi),('ku4b',ci)]:sources[k]['indices'][reader]=d
        aindices[reader]=ai['sha256'];cindices[reader]='sha256:'+H
    lex=root/'lex.py';lex.write_text('''class LexicalBook:
    def __init__(self,r,h,reader): self.reader=reader; self._scope={'Q1'}
    def __enter__(self): return self
    def __exit__(self,*a): pass
    def verify_all(self): return {'scope_q':1}
    def consult(self,q,lang,**kw): return {'state':'OBSERVATIONS_ONLY','external_q':q,'reader':self.reader,'kaikki':[{'gloss_locale':None,'review_evidence':{'review':'CONFLICT_OR_AMBIGUITY'}}],'next_offset':None}
''');reg=root/'lexical.json';lr=put(reg,{**private,'ku1_indices':aindices,'source_sha1':V,'sources':{'ku4c':{'indices':cindices}}});r={'format':'koa.private-knowledge-composer-generation/1',**private,'semantic_authority':False,'source_sha1':V,'catalog_sha256':catalog,'sources':sources,'datasets':datasets,'identity_sources':identity,'lexical':{'registry':str(reg),'sha256':lr['sha256'],'module':str(lex),'module_sha256':sha(lex),'ku4c_indices':cindices}};path=root/'registry.json';put(path,r);return path,r

class Tests(unittest.TestCase):
    def setUp(self):self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.p,self.r=fixture(self.root)
    def tearDown(self):self.tmp.cleanup()
    def book(self,reader='light'):return KnowledgeComposer(self.p,sha(self.p),reader)
    def get(self,b,k='KQ1',**kw):
        r=self.r['datasets'][b.reader][0];return b.compose('demo',kw.pop('namespace',r['namespace_id']),kw.pop('graph',r['graph_sha256']),k,kw.pop('locale','fr'),**kw)
    def test_full_both(self):
        for reader in ('light','kon'):
            with self.book(reader) as b:
                v=b.verify_all();self.assertEqual(v['notions'],2);self.assertEqual(v['distinct_q'],1);self.assertEqual(v['native_definition_records'],1);self.assertEqual(v['samples'],{'mapped':'OK','unmapped':'OK','native':'OK'})
    def test_mapping_policy(self):
        for reader,tag in [('light','accepted'),('kon','candidate')]:
            with self.book(reader) as b:
                x=self.get(b);self.assertEqual(x['mapping']['mapping_status'],tag);self.assertFalse(x['semantic_equivalence_approved']);self.assertEqual(x['encyclopedic']['observation']['state'],'UNLOCATED');self.assertIsNone(x['lexical']['kaikki'][0]['gloss_locale'])
    def test_no_q_native(self):
        with self.book() as b:
            x=self.get(b,'KQ2');self.assertEqual(x['state'],'LOCAL_ONLY');self.assertIsNone(x['external']);self.assertIsNone(x['lexical']);self.assertEqual(x['native']['other_locale_definitions'][0]['locale'],'und');self.assertEqual(x['native']['requested_locale_definitions'],[])
    def test_unknown_kq(self):
        with self.book() as b:
            for k in ('KQ3','Q1','KP1','KQ99'):
                with self.assertRaises(ValueError):self.get(b,k)
    def test_namespace_and_graph(self):
        with self.book() as b:
            for kw in ({'namespace':'ns:kon'},{'graph':'c'*64}):
                with self.assertRaises(ValueError):self.get(b,**kw)
    def test_languages(self):
        with self.book() as b:
            x=self.get(b);self.assertEqual(x['external']['description']['state'],'ENGLISH_FALLBACK');self.assertEqual(x['external']['aliases']['state'],'EXACT');self.assertEqual(x['external']['description']['effective_locale'],'en');self.assertIsNone(x['external']['observation']['languages']['fr']['description'])
    def test_pagination(self):
        with self.book() as b:
            for kw in ({'limit':0},{'limit':26},{'offset':-1},{'locale':'xx'}):
                with self.assertRaises(ValueError):self.get(b,**kw)
    def test_mutation_isolation(self):
        with self.book() as b:
            x=self.get(b);x['mapping']['mapping_status']='invalid';self.assertEqual(self.get(b)['mapping']['mapping_status'],'accepted')
    def test_index_tamper(self):
        (self.root/'ku2/light/index.json').write_text('{}')
        with self.assertRaises(ValueError):self.book()
    def test_map_tamper(self):
        (self.root/'ku1/light/map-demo.json').write_text('{}')
        with self.book() as b:
            with self.assertRaises(ValueError):self.get(b)
    def test_lexical_code_tamper(self):
        (self.root/'lex.py').write_text('raise AssertionError("must not execute")')
        with self.assertRaises(ValueError):self.book()
    def test_pack_tamper(self):
        next((self.root/'site/data').glob('pack-*')).write_text('{}')
        with self.book() as b:
            with self.assertRaises(ValueError):self.get(b)
    def test_closed(self):
        with self.book() as b:pass
        with self.assertRaises(ValueError):self.get(b)
    def test_registry_pin(self):
        with self.assertRaises(ValueError):KnowledgeComposer(self.p,'0'*64,'light')
    def test_no_language_guess(self):
        self.assertEqual(language_field({},'fi','description')['state'],'NOT_OBSERVED')
if __name__=='__main__':unittest.main(verbosity=2)
