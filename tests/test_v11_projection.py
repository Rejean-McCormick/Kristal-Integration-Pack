import copy
import os
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from v11_projection import project_documents, project_fragments
from v11_integration import load_framework, IntegrationError

FW = os.environ.get('KRISTAL_FRAMEWORK_ROOT')


def fragment(ns='test:one'):
    return {'identity': {'namespace_id':ns,'semantic_id':'KA1'},
            'assertion': {'id':'KA1','subject':'KQ1','predicate':'KP1',
                          'object':{'kind':'entity','id':'KQ2'},'sources':['KS1'],
                          'qualifiers':[{'predicate':'KP2','object':{'kind':'entity','id':'KQ3'}}]},
            'identities':[{'id':i,'kind':k,'status':'provisional'} for i,k in
                          [('KA1','assertion'),('KQ1','entity'),('KQ2','entity'),('KQ3','entity'),('KP1','property'),('KP2','property'),('KS1','source')]],
            'mappings':[{'mapping_id':'m1','local_ref':{'namespace_id':ns,'id':'KQ1'},
                         'external_ref':{'system':'wikidata','id':'Q1'},'relation':'exactMatch','status':'candidate'}]}


@unittest.skipUnless(FW, 'Requires existing reviewed Framework checkout')
class ProjectionTests(unittest.TestCase):
    def run_projection(self, rows):
        return project_fragments(rows, framework=Path(FW))

    def test_namespace_collisions_not_merged(self):
        a,b = fragment(),fragment('test:two')
        original = copy.deepcopy([a,b]); result = self.run_projection([a,b])
        self.assertEqual([a,b], original)
        self.assertEqual(len(result), 2)
        for row in [a,b]:
            doc = result[row['identity']['namespace_id']]
            self.assertEqual(doc['graph']['assertions'], [row['assertion']])
            self.assertEqual(doc['graph']['entities'], ['KQ1','KQ2','KQ3'])
            self.assertEqual(doc['graph']['properties'], ['KP1','KP2'])
            self.assertEqual(doc['crosswalk']['mappings'][0]['status'],'candidate')

    def test_deterministic(self):
        a,b = fragment(),fragment('test:two')
        self.assertEqual(self.run_projection([a,b]),self.run_projection([b,a]))

    def test_duplicate_rejected(self):
        a = fragment()
        with self.assertRaisesRegex(IntegrationError,'Duplicate'):
            self.run_projection([a,a])

    def test_wrong_identity_rejected(self):
        a = fragment();a['identity']['semantic_id']='KA2'
        with self.assertRaisesRegex(IntegrationError,'KA identity'):
            self.run_projection([a])

    def test_cross_namespace_rejected(self):
        a = fragment();a['mappings'][0]['local_ref']['namespace_id']='other'
        with self.assertRaisesRegex(IntegrationError,'Cross-namespace'):
            self.run_projection([a])

    def test_missing_qualifier_identity_rejected(self):
        a = fragment();a['identities']=[x for x in a['identities'] if x['id']!='KQ3']
        with self.assertRaises(ValueError):self.run_projection([a])

    def test_missing_registry_history_rejected(self):
        a = fragment();a['identities'][0]['replaces']=['KA99']
        with self.assertRaisesRegex(IntegrationError,'Unresolved registry dependency'):
            self.run_projection([a])

    def test_conflicting_registry_rejected(self):
        a = fragment();b=copy.deepcopy(a);b['identity']['semantic_id']='KA2';b['assertion']['id']='KA2';b['identities'][0]['id']='KA2';b['identities'][1]['status']='stable'
        with self.assertRaisesRegex(IntegrationError,'Conflicting source'):
            self.run_projection([a,b])

    def test_native_graph_subset_exact(self):
        docs=self.run_projection([fragment()])['test:one']; v,_,_=load_framework(Path(FW))
        with self.assertRaisesRegex(IntegrationError,'unavailable'):
            project_documents(**docs, assertion_ids=['KA9'], validator=v)
        d=project_documents(**docs, assertion_ids=['KA1'], validator=v)
        self.assertEqual(d['graph']['assertions'], docs['graph']['assertions'])

    def test_accepted_mapping_evidence_retained(self):
        a=fragment();a['identities'].append({'id':'KS9','kind':'source','status':'stable'})
        a['mappings'][0].update(status='accepted', review={'method':'human','decision_id':'review1','evidence_refs':['KS9']})
        d=self.run_projection([a])['test:one']
        self.assertIn('KS9',{r['id'] for r in d['registry']['identities']})
        self.assertEqual(d['crosswalk']['mappings'],a['mappings'])
