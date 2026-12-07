import sys, unittest, os
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from c1_private_reader_config import select,native_mappings,dataset_id,dataset_aliases
if os.environ.get("DIK_ROOT"):
    sys.path.insert(0,str(Path(os.environ["DIK_ROOT"])/"src"))
try:
    from dik.private_lexical import select_observation
    DIK_AVAILABLE=True
except ImportError:
    DIK_AVAILABLE=False
class PrivateReaderTests(unittest.TestCase):
    def test_documentary_alias(self):
        t='ENR-'+'a'*32
        self.assertEqual(dataset_id(t),t.lower())
        self.assertEqual(dataset_id('agriculture'),'agriculture')
        with self.assertRaises(ValueError):dataset_aliases([t,t.lower()])
        with self.assertRaises(ValueError):dataset_id('OTHER-abc')
        with self.assertRaises(ValueError):dataset_id('../enr')
    @unittest.skipUnless(DIK_AVAILABLE,"diK consumer API required")
    def test_fallback(self):
        r={'external_id':'Q1','scope':'EXTERNAL_REFERENCE_ONLY','publication_authorized':False,'requested_locale':'fi','selected_external_observation':{'source':'V6_DISPLAY_FALLBACK','term':'word','locale':'en','italic':True},'selection_status':'V6_DISPLAY_FALLBACK|FALLBACK'}
        self.assertTrue(select(r)['italic'])
        r['publication_authorized']=True
        with self.assertRaises(ValueError):select(r)
    @unittest.skipUnless(DIK_AVAILABLE,"diK consumer API required")
    def test_missing(self):
        self.assertEqual(select({'external_id':'Q1','scope':'EXTERNAL_REFERENCE_ONLY','publication_authorized':False,'requested_locale':'fi','selected_external_observation':None,'selection_status':'MULTIPLE_TERMS_NO_AUTOMATIC_PREFERENCE'}),{'status':'MULTIPLE_TERMS_NO_AUTOMATIC_PREFERENCE'})
    def test_mapping_is_candidate(self):
        reg={'identities':[{'id':'KQ1','kind':'entity'}]};graph={'namespace_id':'n','entities':['KQ1'],'properties':[]};m={'local_ref':{'namespace_id':'n','id':'KQ1'},'external_ref':{'system':'wikidata','id':'Q1'},'status':'candidate','relation':'exactMatch','mapping_id':'m'}
        self.assertEqual(native_mappings(reg,{'mappings':[m]},graph)['KQ1']['mapping_status'],'candidate')
        with self.assertRaises(ValueError):native_mappings(reg,{'mappings':[m,m]},graph)
        m['external_ref']['id']='P1'
        with self.assertRaises(ValueError):native_mappings(reg,{'mappings':[m]},graph)
if __name__=='__main__':unittest.main()
