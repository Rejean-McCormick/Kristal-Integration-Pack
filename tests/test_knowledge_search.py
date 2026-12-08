import tempfile,unittest,json,sqlite3,sys,hashlib
from pathlib import Path
from knowledge_search import *
from knowledge_search_serve import render,reader_link,open_index
class Tests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.c=database(self.root/'light.sqlite','light');self.ds={'id':'biology','title':'Biology','namespace_id':'urn:test','graph_sha256':'a'*64,'revision':'rev'}
 def tearDown(self):self.c.close();self.tmp.cleanup()
 def row(self,k='KQ1',label='Énergie',locale='fr',ref=None,ds=None,fields=None):
  r=cells();add(r,locale,'labels',label)
  for l,f,v in fields or []:add(r,l,f,v)
  insert(self.c,ds or self.ds,'notion',k,'',r,ref)
 def test_accent_prefix(self):
  self.row();self.assertEqual(search(self.c,'ener','fr')['results'][0]['display_label'],'Énergie')
 def test_all_languages_and_language_filter(self):
  self.row(locale='de',label='Sonnenenergie');self.assertFalse(search(self.c,'sonnenenergie','fr',False,False)['results']);self.assertEqual(search(self.c,'sonnenenergie','fr',False,False,all_languages=True)['results'][0]['label_locale'],'de')
 def test_homonyms_not_merged(self):
  self.row();self.row(ds={**self.ds,'id':'physics'});self.assertEqual(len(search(self.c,'énergie')['results']),2)
 def test_one_hit_per_occurrence(self):
  self.row(fields=[('en','labels','Energy'),('en','aliases','Énergie')]);self.assertEqual(len(search(self.c,'energie')['results']),1);self.assertEqual(search(self.c,'energie')['results'][0]['locale'],'fr')
 def test_alias_description_definition(self):
  self.row(fields=[('fr','aliases','force'),('fr','descriptions','rayonnement'),('fr','definitions','transformation')]);
  for q in ('force','rayonnement','transformation'):self.assertEqual(search(self.c,q)['results'][0]['local_id'],'KQ1')
 def test_id_and_mapping(self):
  self.row(label='',ref={'external_id':'Q55','mapping_status':'candidate'});self.row('KQ2','');self.assertEqual(search(self.c,'Q55')['results'][0]['mapping_status'],'candidate');self.assertEqual(search(self.c,'KQ2')['results'][0]['display_label'],'KQ2')
 def test_filters_and_pagination(self):
  for i in range(1,37):self.row('KQ'+str(i))
  self.assertTrue(search(self.c,'energie')['more']);self.assertEqual(len(search(self.c,'energie',page=1)['results']),6);self.assertFalse(search(self.c,'energie',dataset='other')['results']);self.assertFalse(search(self.c,'energie',kind='document')['results'])
 def test_untrusted_query(self):
  self.row();self.assertFalse(search(self.c,'énergie OR xyz')['results']);self.assertRaises(ValueError,search,self.c,'"*"');self.assertRaises(ValueError,search,self.c,'a'*161)
 def test_source_pin_and_duplicate(self):
  f=self.root/'x.json';f.write_text('{}');d={'path':'x.json','sha256':sha(raw(f)),'bytes':2};self.assertEqual(check_desc(self.root,d),{});f.write_text('[]');self.assertRaises(ValueError,check_desc,self.root,d);self.row();self.assertRaises(sqlite3.IntegrityError,self.row)
 def test_separate_databases(self):
  self.row();k=database(self.root/'kon.sqlite','kon');self.assertFalse(search(k,'KQ1')['results']);k.close()
 def test_readonly_digest(self):
  self.row();self.c.commit();f=self.root/'light.sqlite';b=f.read_bytes();put(self.root/'RAPPORT.json',{'format':'koa.knowledge-search-report/1','publication_authorized':False,'readers':{'light':{'bytes':len(b),'sha256':sha(b)}}});c=open_index(self.root,'light');self.assertRaises(sqlite3.OperationalError,c.execute,'DELETE FROM occurrences');c.close()
 def test_document_translation(self):
  r=cells();add(r,'es','labels','Contabilidad');insert(self.c,self.ds,'document','README.md','',r,path='README.md');x=search(self.c,'contabilidad','es',False,False,'document')['results'][0];self.assertEqual(x['kind'],'document');self.assertFalse(reader_link(x,'light','es',4179)[1]);self.assertIn('lens=discover',reader_link(x,'light','es',4179)[0])
 def test_routes(self):
  self.row();x=search(self.c,'KQ1')['results'][0];l,d=reader_link(x,'light','fr',4179);self.assertTrue(d);self.assertIn('focus=KQ1',l);self.assertIn('ids=1',l);l,d=reader_link(x,'kon','fr',4321);self.assertIn('ku3_graph='+'a'*64,l)
 def test_html_escape_and_locale(self):
  self.row(label='<script>Énergie</script>');msgs={k:{l:k for l in LANGS} for k in ['search','private','intro','query','submit','english','original','all','notion','document','domain','kind','open','openDomain','candidate','accepted','none','unknown','match','empty','previous','next','page','invalid','notice','readerUnavailable','allLanguages']};s=render(self.c,'light',msgs,{'q':'energie'},4179).decode();self.assertIn('&lt;script&gt;',s);self.assertNotIn('<script>',s)
if __name__=='__main__':unittest.main()
