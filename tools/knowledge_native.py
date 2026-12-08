"""Knowledge Update 2: native-definition inventory and derived private sidecars.
Requires the installed, unchanged Knowledge Update 1 compiler as a dependency.
"""
import argparse, collections, hashlib, json, re, sys
from pathlib import Path
from knowledge_cards import guard, need, sha, raw, load, pinned, put, bare, relfile, uniq, read_light, read_kon, LANGS, KQ
LABELS={'fr':{'définition','défini comme','définie comme'},'en':{'definition','defined as'},'es':{'definición','definido como','definida como'},'it':{'definizione','definito come','definita come'},'de':{'definition','definiert als'},'fi':{'määritelmä','määritellään'}}
LANG=re.compile(r'[a-z]{2,8}(?:-[A-Za-z0-9]{1,8})*\Z')

def native(graph,ids,cat_path=None,cat_sha=None):
    """Only explicit definition predicates, never infer from prose. Keep KA and qualifiers."""
    ns=graph['namespace_id'];need(ids<=set(graph['entities']),'Native entities mismatch');props=set(graph['properties']);sources=set(graph['sources']);evidence=collections.defaultdict(list);labels=collections.defaultdict(set);skipped=[];definitions=collections.defaultdict(list);inventory=collections.Counter();missing_source=0
    if cat_path is not None:
        cat_path=guard(cat_path);cat=pinned(cat_path,cat_sha) if cat_sha else load(cat_path);cat_hash=sha(raw(cat_path));need(cat['namespace_id']==ns and cat['artifact_type']=='kristal_dictionary_catalog','Native catalog namespace mismatch')
        for l in cat['languages']:
            lang=l['tag']
            for layer in l['layers']:
                if layer['kind']!='curated' or not layer['path'].endswith('.json'):
                    skipped.append({'kind':layer['kind'],'reason':'NOT_CURATED_JSON'});continue
                d=pinned(relfile(cat_path.parent,layer['path']),layer['sha256']);need(d['namespace_id']==ns and d['language']==lang and d['artifact_type']=='kristal_curated_dictionary','Layer scope mismatch')
                for e in d['entries']:
                    k=e['semantic_id'];name=e.get('preferred_term','');proof={'catalog_sha256':cat_hash,'layer_sha256':bare(layer['sha256']),'layer_id':layer['layer_id'],'locale':lang,'label':name,'review':e.get('review')}
                    if k in props and isinstance(name,str) and name.strip():
                        if lang in LABELS:labels[k].add((lang,name.strip().casefold()))
                        if name.strip().casefold() in LABELS.get(lang,()):evidence[k].append(proof)
                    if k in ids and isinstance(e.get('definition'),str) and e['definition'].strip():
                        definitions[k].append({'kind':'dictionary_definition','text':e['definition'],'locale':lang if LANG.fullmatch(lang) else 'und','dictionary_evidence':proof,'validation':'SOURCE_DECLARED_NOT_INDEPENDENTLY_VERIFIED'})
    # Fail closed on competing meaning in any of the six recognised languages.
    allowed={k:v for k,v in evidence.items() if all(t in LABELS[l] for l,t in labels[k])}
    counts=collections.Counter({'string_assertions':0});seen=set()
    for a in graph['assertions']:
        o=a['object'];k=a['subject'];p=a['predicate'];aid=a['id'];need(aid not in seen,'Duplicate assertion');seen.add(aid)
        if o.get('kind')!='literal' or o.get('datatype')!='string':continue
        counts['string_assertions']+=1;inventory[p]+=1
        if k not in ids or p not in allowed or not isinstance(o.get('value'),str) or not o['value'].strip():continue
        ss=a.get('sources',[])
        if not ss or not set(ss)<=sources:missing_source+=1;continue
        l=o.get('language','und');l=l if isinstance(l,str) and LANG.fullmatch(l) else 'und'
        definitions[k].append({'kind':'native_definition_assertion','text':o['value'],'locale':l,'assertion_id':aid,'predicate':p,'source_refs':ss,'qualifiers':a.get('qualifiers',[]),'predicate_evidence':allowed[p],'validation':'SOURCE_DECLARED_NOT_INDEPENDENTLY_VERIFIED'})
    counts.update({'definition_records':sum(map(len,definitions.values())),'notions_with_definition':len(definitions),'native_definition_assertions':sum(x['kind']=='native_definition_assertion' for xs in definitions.values() for x in xs),'dictionary_definitions':sum(x['kind']=='dictionary_definition' for xs in definitions.values() for x in xs),'unclassified_string_assertions':counts['string_assertions']-sum(x['kind']=='native_definition_assertion' for xs in definitions.values() for x in xs),'missing_source':missing_source})
    return dict(definitions),{**counts,'by_locale':dict(collections.Counter(x['locale'] for xs in definitions.values() for x in xs)),'string_predicates':dict(inventory),'definition_predicates':allowed,'skipped_layers':skipped,'catalog_status':'VERIFIED_DECLARED_LAYERS' if cat_path else 'NOT_FOUND'}

def checked_v1(root,report,reader):
    index=pinned(root/reader/'index.json',report[reader+'_index']['sha256']);need(index['reader']==reader and index['publication_authorized'] is False and index['semantic_authority'] is False,'V1 scope')
    for group in ('maps','shards'):
        for desc in index[group].values():
            p=relfile(root/reader,desc['path']);need(p.stat().st_size==desc['bytes'] and sha(raw(p))==bare(desc['sha256']),'V1 projection drift')
    return index

def main():
    ap=argparse.ArgumentParser();
    for x in ('v1','run','collection','config','output'):ap.add_argument('--'+x,type=Path,required=True)
    a=ap.parse_args();v1,run,col,config,out=map(guard,(a.v1,a.run,a.collection,a.config,a.output));need(not out.exists() and not any((p/'.git').exists() for p in (out,*out.parents)) and all(not out.is_relative_to(p) and not p.is_relative_to(out) for p in (v1,run,col,config.parent)),'New private output required')
    report=load(v1/'RAPPORT.json');need(report['format']=='koa.knowledge-coverage/1' and report['publication_authorized'] is False,'Expected V1 receipt');need(sha(raw(config))==report['kon_config_sha256'],'Kon config drift');site,cat_hash,light,total=read_light(run);kon=read_kon(config);need(cat_hash==report['light_catalog_sha256'] and total==127 and len(light)==77 and len(kon)==20,'Scope mismatch')
    audit=uniq(load(run/'private-reports/collection-audit.json')['rows'],'slug');cfg=uniq(load(config)['datasets'],'id');original=uniq([{'key':(x['reader'],x['id']),**x} for x in report['rows']],'key');cat=uniq(load(site/'data/catalog.json')['entries'],'slug');out.mkdir(parents=True);result=[];indices={}
    for reader,datasets in [('light',light),('kon',kon)]:
        idx=checked_v1(v1,report,reader);maps={};root=out/reader
        for d in datasets:
            i=d['id'];r=original[reader,i];need(all(d[k]==r[k] for k in ('namespace_id','graph_sha256','notions')),'Dataset drift');m=pinned(v1/reader/idx['maps'][i]['path'],idx['maps'][i]['sha256']);need(m['references']==d['references'] and m['graph_sha256']==d['graph_sha256'],'V1 map mismatch')
            if reader=='light':
                graph_path=relfile(guard(col/'kristals'/i),audit[i]['graph_path']);cp=graph_path.parent/'dictionaries/catalog.json';csha=None
                # The public graph is exactly pinned. The dictionary catalog must match a snapshot-reviewed digest before interpreting predicates.
                pin=load(Path(__file__).with_name('knowledge_native_light_pins.json'))['datasets'].get(i,{})
                need(pin.get('graph_sha256')==d['graph_sha256'],'Unreviewed Light graph '+i)
                if pin.get('catalog_sha256'):
                    csha=pin['catalog_sha256'];need(cp.is_file() and sha(raw(cp))==csha,'Light catalog drift '+i)
                else:cp=None
                bundle=pinned(relfile(site,cat[i]['path']),cat[i]['sha256']);ids={n['id'] for n in bundle['nodes'] if n['kind']=='notion' and not n.get('technical_identifier') and KQ.fullmatch(n['id'])}
            else:
                c=cfg[i];side=pinned(c['external_observations'],c['external_observations_sha256']);graph_path=guard(c['graph']);cp=guard(c['catalog']);csha=side['hashes']['catalog'];ids=None
            graph=pinned(graph_path,d['graph_sha256']);need(graph['namespace_id']==d['namespace_id'],'Graph namespace mismatch');ids=set(graph['entities']) if ids is None else ids;need(len(ids)==d['notions'],'Notion count mismatch');defs,stats=native(graph,ids,cp,csha)
            # Kon may contain candidate-only native data; never assert validation or admission.
            scope={k:d[k] for k in ('reader','id','namespace_id','graph_sha256')};scope.update({k:d[k] for k in ('revision','pack_sha256','surface_digest','state_ref') if k in d});maps[i]=put(root/f'native-{i}.json',{'format':'koa.knowledge-native-map/1','publication_authorized':False,**scope,'definitions':defs})
            result.append({**scope,'notions':len(ids),**stats});print(reader,i,stats['definition_records'],flush=True)
        indices[reader]=put(root/'index.json',{'format':'koa.knowledge-native-index/1','publication_authorized':False,'reader':reader,'v1_index_sha256':report[reader+'_index']['sha256'],'catalog_sha256':cat_hash if reader=='light' else None,'maps':maps})
    result_doc={'format':'koa.knowledge-native-audit/1','publication_authorized':False,'v1_report_sha256':sha(raw(v1/'RAPPORT.json')),'kon_config_sha256':report['kon_config_sha256'],'indices':indices,'rows':result,'scope_note':'Only explicit native definition predicates with matching curated labels and dictionary definition fields; other textual assertions inventoried but not interpreted.'}
    put(out/'RAPPORT.json',result_doc);print('NATIVE_READY',len(result),sum(x['definition_records'] for x in result))
if __name__=='__main__':main()
