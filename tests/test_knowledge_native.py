import tempfile,unittest,json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from knowledge_native import native
from knowledge_cards import sha
class Tests(unittest.TestCase):
 def fixture(self,root,label='définition',extra=None):
  graph={'namespace_id':'urn:test','entities':['KQ1','KQ2'],'properties':['KP1','KP2'],'sources':['KS1'],'assertions':[{'id':'KA1','subject':'KQ1','predicate':'KP1','object':{'kind':'literal','datatype':'string','value':'Un texte','language':'fr'},'sources':['KS1'],'qualifiers':[{'predicate':'KP2','object':{'kind':'entity','id':'KQ2'}}]},{'id':'KA2','subject':'KQ2','predicate':'KP2','object':{'kind':'literal','datatype':'string','value':'Not a definition'},'sources':['KS1']}]}
  entries=[{'semantic_id':'KP1','preferred_term':label},{'semantic_id':'KP2','preferred_term':'notes'}]+(extra or []);d={'artifact_type':'kristal_curated_dictionary','namespace_id':'urn:test','language':'fr','entries':entries};p=root/'layer.json';p.write_text(json.dumps(d));c={'artifact_type':'kristal_dictionary_catalog','namespace_id':'urn:test','languages':[{'tag':'fr','layers':[{'kind':'curated','path':'layer.json','layer_id':'layer','sha256':sha(p.read_bytes())}]}]};cp=root/'catalog.json';cp.write_text(json.dumps(c));return graph,cp
 def test_definition_scope(self):
  with tempfile.TemporaryDirectory() as td:
   g,c=self.fixture(Path(td));d,s=native(g,{'KQ1','KQ2'},c,sha(c.read_bytes()));self.assertEqual(set(d),{'KQ1'});self.assertEqual(d['KQ1'][0]['qualifiers'],g['assertions'][0]['qualifiers']);self.assertEqual(s['unclassified_string_assertions'],1)
 def test_unknown_language(self):
  with tempfile.TemporaryDirectory() as td:
   g,c=self.fixture(Path(td));del g['assertions'][0]['object']['language'];self.assertEqual(native(g,{'KQ1'},c)[0]['KQ1'][0]['locale'],'und')
 def test_conflicting_label(self):
  with tempfile.TemporaryDirectory() as td:
   g,c=self.fixture(Path(td),extra=[{'semantic_id':'KP1','preferred_term':'notes'}]);self.assertEqual(native(g,{'KQ1'},c)[0],{})
 def test_tamper(self):
  with tempfile.TemporaryDirectory() as td:
   g,c=self.fixture(Path(td));(Path(td)/'layer.json').write_text('{}');self.assertRaises(ValueError,native,g,{'KQ1'},c)
 def test_missing_sources(self):
  with tempfile.TemporaryDirectory() as td:
   g,c=self.fixture(Path(td));g['assertions'][0]['sources']=['KS9'];d,s=native(g,{'KQ1'},c);self.assertEqual(d,{});self.assertEqual(s['missing_source'],1)
 def test_no_catalog(self):
  with tempfile.TemporaryDirectory() as td:
   g,c=self.fixture(Path(td));d,s=native(g,{'KQ1'});self.assertEqual(d,{});self.assertEqual(s['string_assertions'],2)
 def test_no_string_assertions(self):
  with tempfile.TemporaryDirectory() as td:
   g,c=self.fixture(Path(td));g['assertions']=[];self.assertEqual(native(g,{'KQ1'},c)[1]['string_assertions'],0)
 def test_explicit_dictionary_definition(self):
  with tempfile.TemporaryDirectory() as td:
   g,c=self.fixture(Path(td),extra=[{'semantic_id':'KQ2','preferred_term':'Terme','definition':'Définition donnée'}]);d,s=native(g,{'KQ1','KQ2'},c);self.assertEqual(d['KQ2'][0]['kind'],'dictionary_definition')
if __name__=='__main__':unittest.main()
