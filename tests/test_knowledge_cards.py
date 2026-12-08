import unittest,tempfile,sys,json,sqlite3,hashlib
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import knowledge_cards as k
class TestCards(unittest.TestCase):
 def setUp(self):self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name)
 def test_independent_fields(self):
  class C:
   def identity(self,q):return 5,'FOUND',(7,None)
   def observation(self,sid,l):return {'state':'NO_PREFERRED_LABEL','label':None,'aliases':['humain'] if l=='fr' else [],'description':'être vivant' if l=='fr' else 'living being' if l=='en' else None}
  o=k.observation(C(),'Q5');self.assertEqual(o['languages']['fr']['description'],'être vivant');self.assertEqual(o['languages']['fr']['aliases'],['humain']);self.assertIsNone(o['languages']['de']['description']);self.assertEqual(o['sitelinks'],{})
  d={'references':{'KQ1':k.ref('Q5','accepted','m1'),'KQ2':k.ref('Q5','candidate','m2')}};s=k.stats(d,{'Q5':o});self.assertEqual(s['coverage']['de']['description_en_fallback'],2);self.assertEqual(s['coverage']['fr']['description_exact'],2);self.assertEqual(s['candidate'],1)
 def report(self):
  r={'namespace_id':'ns','graph_sha256':'a'*64,'catalog_sha256':'b'*64,'locales':list(k.LANGS),'publication_authorized':False,'r7_extension':{'mapping_policy':'accepted_exact_only','generation':{'source_sha1':k.SOURCE}}}
  r['results']=[{'semantic_id':'KQ1','requested_locale':l,'external_id':'Q5','mapping_id':'m1',**{x:r[x] for x in ('namespace_id','graph_sha256','catalog_sha256','publication_authorized')}} for l in k.LANGS];return r
 def test_light_accepted(self):
  r=self.report();self.assertEqual(k.light_refs(r,r,{'KQ1'})['KQ1']['mapping_status'],'accepted');r['results'][0]['external_id']='Q6';self.assertRaises(ValueError,k.light_refs,r,r,{'KQ1'})
 def test_no_mapping(self):
  r=self.report();
  for x in r['results']:x['external_id']=None;x['mapping_id']=None
  self.assertEqual(k.light_refs(r,r,{'KQ1'}),{})
 def test_duplicate(self):
  r=self.report();r['results'].append(r['results'][0]);self.assertRaises(ValueError,k.light_refs,r,r,{'KQ1'})
 def test_sharding_scope(self):
  d={'reader':'light','id':'test','references':{'KQ1':k.ref('Q5','accepted','m1')},'existing_definition_cells':{},'reviewed_definition_cells':{}}
  e={**d,'id':'test2'};desc=k.project(self.root/'out',[d,e],{'Q5':{'languages':{}}},k.SOURCE,'a'*64,'light');i=k.pinned(self.root/'out/index.json',desc['sha256']);self.assertEqual(len(i['maps']),2);self.assertEqual(len(i['shards']),1);self.assertEqual(k.pinned(self.root/'out/q-005.json',i['shards']['005']['sha256'])['records'],{'Q5':{'languages':{}}});self.assertRaises(ValueError,k.pinned,self.root/'out/index.json','0'*64)
 def test_unsafe_path(self):self.assertRaises(ValueError,k.relfile,self.root,'../x')
 def test_candidate_ref_not_accepted(self):self.assertEqual(k.ref('Q42','candidate','m')['mapping_status'],'candidate');self.assertRaises(ValueError,k.ref,'KQ42','accepted','m')
 def test_light_receipt_integration(self):
  run=self.root/'run';site=run/'private-site';site.mkdir(parents=True);(site/'PRIVATE-DO-NOT-PUBLISH.txt').write_text('private')
  r=self.report();scope={'slug':'bio','status':'VERIFIED_TRANSPORT_ONLY','namespace_id':'ns','graph_path':'graph.json','graph_sha256':'a'*64,'state_ref':'st','surface_digest':'surf'}
  b={'slug':'bio','state_ref':'st','surface_digest':'surf','revision':'rev','semantic_authority':False,'view_kind':'derived-public-knowledge','knowledge':{'graph_path':'graph.json'},'nodes':[{'id':'KQ1','kind':'notion'}]};h=k.sha(k.encode(b));desc=k.put(site/'data'/('pack-'+h+'.json'),b)
  row={'slug':'bio','state_ref':'st','surface_digest':'surf','revision':'rev','path':'data/'+desc['path'],'sha256':desc['sha256'],'bytes':desc['bytes']};k.put(site/'data/catalog.json',{'format':'konstellation.light-catalog/1.0','lexical_source':'dik-private-local-candidates-v1','entries':[row]});k.put(run/'private-reports/collection-audit.json',{'format':'light.reviewed-localization-audit/1','rows':[scope]});receipt=k.put(run/'private-reports/bio.json',r);k.put(run/'ML6-REPORT.json',{'format':'light.private-dik-preview-report/1','publication_authorized':False,'private_site':str(site),'rows':[{'slug':'bio','status':'CANDIDATE_LABELS','report_sha256':receipt['sha256']}]})
  _,_,datasets,total=k.read_light(run);self.assertEqual(total,1);self.assertEqual(datasets[0]['references']['KQ1']['external_id'],'Q5');(run/'private-reports/bio.json').write_text('{}');self.assertRaises(ValueError,k.read_light,run)
 def test_kon_native_integration(self):
  base=self.root;graph={'namespace_id':'ns','entities':['KQ1']};mapping={'local_ref':{'namespace_id':'ns','id':'KQ1'},'external_ref':{'system':'wikidata','id':'Q5'},'relation':'exactMatch','status':'candidate','mapping_id':'m1'};native={'graph':graph,'registry':{},'crosswalk':{'mappings':[mapping]},'catalog':{}};paths={};hashes={}
  for name,v in native.items():
   p=base/(name+'.json');hashes[name]=k.put(p,v)['sha256'];paths[name]=str(p)
  side={'profile':'c1.private-external-display/1','publication_authorized':False,'canonical_admission':False,'local_identity_resolution':False,'r7_generation':{'source_sha1':k.SOURCE},'hashes':hashes,'namespace_id':'ns','references':{'KQ1':k.ref('Q5','candidate','m1')}};p=base/'side.json';h=k.put(p,side)['sha256'];d={'external_observations':str(p),'external_observations_sha256':h,**paths};cfg=base/'config.json';k.put(cfg,{'profile':'konstellation.v11-local-reader/0.1','mode':'local-only','principals':['local-user'],'datasets':[{'id':'d'+str(i),**d} for i in range(20)]});out=k.read_kon(cfg);self.assertEqual(len(out),20);self.assertEqual(out[0]['references']['KQ1']['mapping_status'],'candidate')
 def test_native_v6(self):
  from dik.wikidata_v6 import Collection
  files=[];source={'sha1':k.SOURCE}
  for l in (None,*k.LANGS):
   p=self.root/(str(l)+'.sqlite');db=sqlite3.connect(p);db.execute('CREATE TABLE meta(key TEXT PRIMARY KEY,value TEXT)');db.executemany('INSERT INTO meta VALUES (?,?)',[(a,json.dumps(b)) for a,b in {'key':l if l else '@registry','source':source,'complete':True,'rows':1}.items()]);
   if l is None:db.execute('CREATE TABLE identities(id INTEGER PRIMARY KEY, revision INTEGER,datatype TEXT)');db.execute('INSERT INTO identities VALUES (5,7,NULL)')
   else:db.execute('CREATE TABLE lexical(id INTEGER PRIMARY KEY,payload BLOB)');db.execute('INSERT INTO lexical VALUES (5,?)',(b'J'+json.dumps([None,['alias'] if l=='fr' else [],'description' if l=='en' else None]).encode(),))
   db.commit();db.close();files.append({'language':l,'file':p.name,'bytes':p.stat().st_size,'rows':1})
  (self.root/'manifest.json').write_text(json.dumps({'version':'6.0-alpha7','progress':{'complete':True},'source':source,'available_codes':list(k.LANGS),'files':files}));
  with Collection(self.root) as c:
   o=k.observation(c,'Q5');self.assertEqual(o['languages']['en']['description'],'description');self.assertEqual(o['languages']['fr']['aliases'],['alias']);self.assertEqual(o['languages']['fr']['state'],'NO_PREFERRED_LABEL');self.assertEqual(k.observation(c,'Q6')['identity_state'],'IDENTITY_NOT_FOUND')
if __name__=='__main__':unittest.main()
