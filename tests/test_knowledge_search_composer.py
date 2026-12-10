from __future__ import annotations
import sys,tempfile,unittest,sqlite3
from pathlib import Path
from contextlib import closing
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here if (here/'knowledge_search_composer.py').is_file() else here.parent/'tools'))
from knowledge_search_composer import SearchComposer, sha
from identity_resolver import IdentityResolver
from test_knowledge_composer import fixture,KnowledgeComposer

def db_fixture(path,reader,external=False):
    with closing(sqlite3.connect(path)) as db, db:
        db.execute('CREATE TABLE items(id INTEGER PRIMARY KEY, dataset TEXT, kind TEXT, local_id TEXT)')
        db.executemany('INSERT INTO items VALUES(?,?,?,?)',[(1,'demo','notion','KQ1'),(2,'demo','notion','KQ2')]+([(3,'demo','document','doc-a')] if reader=='light' else []))
        if external:
            db.execute('CREATE TABLE texts(id INTEGER PRIMARY KEY, item_id INTEGER REFERENCES items(id), locale TEXT, body TEXT)')
            db.execute("CREATE VIRTUAL TABLE fts USING fts5(locale UNINDEXED,body,content='texts',content_rowid='id')")
            db.executemany('INSERT INTO texts(item_id,locale,body) VALUES(?,?,?)',[(1,'fr','banque rivière'),(1,'en','bank'),(1,'fr','banque finance')]+([(3,'und','banque document')] if reader=='light' else []))
            db.execute("INSERT INTO fts(fts) VALUES('rebuild')")
        else:
            db.execute('CREATE VIRTUAL TABLE fts USING fts5(item_id UNINDEXED,locale UNINDEXED,body)')
            db.executemany('INSERT INTO fts VALUES(?,?,?)',[(1,'fr','banque rivière'),(1,'en','bank'),(1,'fr','banque finance')]+([(3,'und','banque document')] if reader=='light' else []))
    return {'bytes':path.stat().st_size,'sha256':sha(path),'counts':{'notion':2,**({'document':1} if reader=='light' else {})},'language_rows':{'fr':2,'en':1,**({'und':1} if reader=='light' else {})},'indexed_notions_with_text':1}

class Tests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name);self.p,self.r=fixture(self.root);self.db=self.root/'light.sqlite';self.expected=db_fixture(self.db,'light');self.b=KnowledgeComposer(self.p,sha(self.p),'light');self.res=IdentityResolver(self.b,authorized_datasets=['demo'])
    def tearDown(self):self.b.close();self.temp.cleanup()
    def searcher(self,docs=()):return SearchComposer(self.res,self.db,self.expected,authorized_document_datasets=docs)
    def test_search_dedup_and_no_eager_composition(self):
        with self.searcher() as s:
            old=self.res.compose;self.res.compose=lambda *a,**k: self.fail('Eager compose')
            hits=s.search('banque','fr')['hits'];self.assertEqual(len(hits),1);self.assertEqual(hits[0]['identity']['local_id'],'KQ1');self.assertEqual(hits[0]['mapping']['mapping_status'],'accepted');self.assertIn('banque',hits[0]['indexed_preview']);self.res.compose=old
            x=s.enrich(hits[0]['identity'],'fr');self.assertEqual(x['composition']['local_id'],'KQ1');self.assertEqual(x['links']['total'],0);self.assertFalse(x['publication_authorized'])
    def test_documents_scope(self):
        with self.searcher(['demo']) as s:
            a=s.search('banque','fr',kind='document')['hits'];self.assertEqual(a[0]['document_id'],'doc-a');self.assertFalse(a[0]['composition_available']);self.assertEqual(a[0]['matched_locale'],'und')
        with self.searcher() as s:self.assertEqual(s.search('banque','fr',kind='document')['hits'],[])
    def test_exact_id_only(self):
        with self.searcher() as s:
            x=s.search('KQ2','fi')['hits'][0];self.assertIsNone(x['mapping']);self.assertIsNone(x['matched_locale']);self.assertEqual(s.enrich(x['identity'],'fi')['composition']['state'],'LOCAL_ONLY')
    def test_locale(self):
        with self.searcher() as s:self.assertEqual(s.search('bank','fr')['hits'],[]);self.assertEqual(s.search('bank','en')['hits'][0]['matched_locale'],'en')
    def test_pagination(self):
        with self.searcher(['demo']) as s:
            x=s.search('banque','fr',limit=1);self.assertEqual(x['next_offset'],1);y=s.search('banque','fr',limit=1,offset=1);self.assertNotEqual(x['hits'],y['hits']);self.assertIsNone(y['next_offset'])
    def test_query_literal(self):
        with self.searcher() as s:
            self.assertEqual(s.search('bank OR banque','en')['hits'],[])
            for q in ('','*','a '*21):
                with self.assertRaises(ValueError):s.search(q,'fr')
    def test_invalid_context(self):
        with self.searcher() as s:
            h=s.search('KQ1','fr')['hits'][0]['identity']
            for k,v in [('reader','kon'),('namespace_id','wrong'),('graph_sha256','b'*64),('dataset','unknown'),('local_id','Q1')]:
                with self.assertRaises(ValueError):s.enrich({**h,k:v},'fr')
    def test_hash(self):
        self.expected['sha256']='0'*64
        with self.assertRaises(ValueError):self.searcher()
    def test_bad_counts(self):
        self.expected['language_rows']['fr']=3
        with self.assertRaises(ValueError):self.searcher()
    def test_missing_row(self):
        with closing(sqlite3.connect(self.db)) as d,d:d.execute("UPDATE items SET local_id='KQ99' WHERE id=2")
        self.expected.update(bytes=self.db.stat().st_size,sha256=sha(self.db))
        with self.assertRaises(ValueError):self.searcher()
    def test_sidecar(self):
        Path(str(self.db)+'-wal').touch()
        with self.assertRaises(ValueError):self.searcher()
    def test_external_content_and_candidate(self):
        p=self.root/'kon.sqlite';e=db_fixture(p,'kon',True)
        with KnowledgeComposer(self.p,sha(self.p),'kon') as b:
            r=IdentityResolver(b,authorized_datasets=['demo'])
            with SearchComposer(r,p,e) as s:
                h=s.search('banque','fr')['hits'][0];self.assertEqual(h['mapping']['mapping_status'],'candidate');self.assertFalse(s.enrich(h['identity'],'fr')['composition']['semantic_equivalence_approved'])
    def test_closed(self):
        with self.searcher() as s:pass
        with self.assertRaises(ValueError):s.search('bank','en')
if __name__=='__main__':unittest.main(verbosity=2)
