// KU6-B: pure reader-side model. Never a classifier, translator, ACL or renderer.
import {consultationPlan} from './knowledge_presentation.mjs';
export const FORMAT='koa.private-knowledge-presentation-model/1';
const flags={publication_authorized:false,semantic_authority:false,semantic_equivalence_approved:false,canonical_mutation:false};
const fields=['reader','dataset','namespace_id','graph_sha256','local_id'];
const obj=x=>x!==null&&typeof x==='object'&&!Array.isArray(x);
const need=(ok,msg)=>{if(!ok)throw new TypeError(msg);};
const bare=x=>typeof x==='string'?x.replace(/^sha256:/,''):null;
const sameId=(x,y)=>obj(x)&&fields.every(k=>k==='graph_sha256'?bare(x[k])===bare(y[k]):x[k]===y[k]);
const privateResult=x=>need(obj(x)&&Object.keys(flags).every(k=>x[k]===false),'Private source flags required');
const canonical=x=>Array.isArray(x)?x.map(canonical):obj(x)?Object.fromEntries(Object.keys(x).sort().map(k=>[k,canonical(x[k])])):x;
const isDeepStrictEqual=(a,b)=>JSON.stringify(canonical(a))===JSON.stringify(canonical(b));
const array=x=>{need(Array.isArray(x),'Expected source array');return x;};
const status=(state,detail={})=>({state,...detail});
function envelope(x,p,format,identity,registry){privateResult(x);need(x.format===format&&x.reader===p.reader&&sameId(identity,p.identity)&&bare(registry)===bare(p.generation.registry_sha256),'Stale or incompatible response');}
function checkMapping(m,p){if(m===null)return;need(obj(m)&&m.relation==='exactMatch'&&m.mapping_status===(p.reader==='light'?'accepted':'candidate')&&/^Q[1-9]\d*$/.test(m.external_id)&&typeof m.mapping_id==='string'&&m.mapping_id.length>0,'Mapping outside reader policy');}
function checkCard(c,p){
 envelope(c,p,'koa.private-knowledge-composition/1',c,c.registry_sha256);
 need(p.language.knowledge_locale!==null&&c.requested_locale===p.language.knowledge_locale,'Stale knowledge locale');
 checkMapping(c.mapping,p);need(c.state===(c.mapping===null?'LOCAL_ONLY':'MAPPED_OBSERVATIONS')&&c.definition_policy==='NO_SYNTHETIC_DEFINITION','Invalid composition state');
 need(obj(c.native)&&['SOURCE_DECLARED','NO_PROJECTED_DEFINITION'].includes(c.native.state),'Invalid native state');
 const exact=array(c.native.requested_locale_definitions),other=array(c.native.other_locale_definitions);
 for(const [defs,isExact] of [[exact,true],[other,false]])for(const d of defs)need(obj(d)&&typeof d.locale==='string'&&(d.locale===c.requested_locale)===isExact&&typeof d.text==='string'&&d.text.trim().length>0&&d.validation==='SOURCE_DECLARED_NOT_INDEPENDENTLY_VERIFIED','Invalid native definition');
 need((exact.length+other.length>0)===(c.native.state==='SOURCE_DECLARED'),'Invalid native count');
 if(c.mapping===null){need(c.external===null&&c.encyclopedic===null&&c.lexical===null,'Local-only card has external payload');return;}
 need(obj(c.external)&&obj(c.encyclopedic)&&obj(c.lexical)&&c.external.mapping_status===c.mapping.mapping_status&&c.encyclopedic.mapping_status===c.mapping.mapping_status,'External scope mismatch');
 need(c.external.kind==='WIKIDATA_OBSERVATION'&&c.encyclopedic.kind==='ENCYCLOPEDIC_REFERENCE_OBSERVATION','External source kind mismatch');
 need(c.encyclopedic.observation?.qid===c.mapping.external_id&&['FOUND','UNLOCATED'].includes(c.encyclopedic.observation.state),'Encyclopedic reference mismatch');
 const l=c.lexical;need(l.format==='dik.private-lexical-consultation/1'&&l.reader===p.reader&&l.external_q===c.mapping.external_id&&l.word_language===c.requested_locale&&l.state==='OBSERVATIONS_ONLY'&&l.publication_authorized===false&&l.semantic_equivalence_approved===false&&l.canonical_mutation===false&&l.ku4c?.qid===l.external_q,'Lexical scope mismatch');
 array(l.ku4c.native_senses);array(l.ku4c.external_candidates);array(l.kaikki);
 for(const k of ['description','aliases'])externalField(c.external[k],k,c.requested_locale,c.mapping.mapping_status);
}
function externalField(f,k,locale,mapping){
 need(obj(f)&&f.requested_locale===locale&&['EXACT','ENGLISH_FALLBACK','NOT_OBSERVED'].includes(f.state),'Invalid language cell');
 if(f.state==='NOT_OBSERVED'){need(f.value===null&&f.effective_locale===null,'Unexpected unavailable text');return status('NOT_OBSERVED',{mapping_status:mapping});}
 need(f.effective_locale===(f.state==='EXACT'?locale:'en')&&(f.state!=='ENGLISH_FALLBACK'||locale!=='en'),'Invalid effective locale');
 need(k==='description'?typeof f.value==='string'&&f.value.length>0:Array.isArray(f.value)&&f.value.length>0&&f.value.every(v=>typeof v==='string'),'Invalid observation value');
 return status(f.state==='EXACT'?'EXTERNAL_OBSERVATION':'EXPLICIT_LANGUAGE_FALLBACK',{mapping_status:mapping,effective_locale:f.effective_locale,source_cell_state:f.source_cell_state??null});
}
function checkResolve(r,p){envelope(r,p,'koa.private-contextual-identity/1',r.identity,r.composer_registry_sha256);checkMapping(r.mapping,p);need(r.state===(r.mapping===null?'LOCAL_ONLY':'MAPPED_OBSERVATIONS'),'Invalid resolution state');}
function checkBridges(b,p){envelope(b,p,'koa.private-contextual-links/1',b.origin,b.composer_registry_sha256);checkMapping(b.source_mapping,p);need(b.state===(b.source_mapping===null?'LOCAL_ONLY':'SHARED_REFERENCES_ONLY'),'Invalid bridge state');need(Number.isSafeInteger(b.total)&&b.total>=0&&Number.isSafeInteger(b.offset)&&b.offset>=0,'Invalid bridge pagination');for(const l of array(b.links)){need(obj(l.identity)&&Object.keys(l.identity).length===fields.length&&fields.every(k=>typeof l.identity[k]==='string'&&l.identity[k].length>0)&&/^(sha256:)?[0-9a-f]{64}$/.test(l.identity.graph_sha256)&&/^KQ[1-9]\d*$/.test(l.identity.local_id)&&l.identity.reader===p.reader&&l.identity.dataset!==p.identity.dataset&&l.automatic_navigation_authorized===false&&l.semantic_equivalence_approved===false&&['SHARED_ACCEPTED_REFERENCE','SHARED_CANDIDATE_REFERENCE','AMBIGUOUS_SHARED_REFERENCE'].includes(l.status),'Invalid bridge');checkMapping(l.mapping,p);need(l.mapping!==null&&b.source_mapping!==null&&l.mapping.external_id===b.source_mapping.external_id,'Bridge Q mismatch');need(l.status==='AMBIGUOUS_SHARED_REFERENCE'||l.status===(p.reader==='light'?'SHARED_ACCEPTED_REFERENCE':'SHARED_CANDIDATE_REFERENCE'),'Bridge policy mismatch');}need(b.links.length<=b.total&&(b.source_mapping!==null||b.total===0),'Invalid bridge count');}
const failStates=new Set(['ACCESS_DENIED','UNAVAILABLE','FAILED']);
function readFrame(fr,check){
 if(fr===undefined||fr===null)return {state:'NOT_LOADED',result:null};
 need(obj(fr)&&Object.keys(fr).every(k=>['state','result'].includes(k)),'Invalid load frame');
 if(failStates.has(fr.state)){need(!Object.hasOwn(fr,'result'),'Failed response cannot carry data');return {state:fr.state,result:null};}
 need(fr.state==='READY'&&obj(fr.result),'Invalid ready frame');check(fr.result);return {state:'READY',result:structuredClone(fr.result)};
}
function lexicalState(l){const c=l.ku4c;const native=c.native_senses.length,external=c.external_candidates.length,kaikki=l.kaikki.length;return status(native+external+kaikki>0?'LEXICAL_OBSERVATIONS_PRESENT':'NO_SENSE_OBSERVATION_IN_LOADED_PAGE',{native_senses:native,external_candidates:external,kaikki_page:kaikki,next_offset:l.next_offset??null,anchor_state:l.anchor?.state??null,gloss_language_policy:'SOURCE_LOCALE_OR_NOT_VERIFIED',absence_is_not_global:true});}
function nativeState(n){const exact=n.requested_locale_definitions.length,other=n.other_locale_definitions.length;return status(exact?'NATIVE_SOURCE_DECLARED_REQUESTED':other?'NATIVE_SOURCE_DECLARED_OTHER_LOCALE':'NO_PROJECTED_DEFINITION',{requested_count:exact,other_count:other,other_locales:[...new Set(n.other_locale_definitions.map(d=>d.locale))].sort(),independent_qualification:false});}
// The caller must drop all old frames on session/identity/locale changes and enforce server authorization.
// Inputs are trusted reader results, never request payloads from an arbitrary browser.
export function presentationModel(input,frames={}){
 const p=consultationPlan(input);need(obj(frames)&&Object.keys(frames).every(k=>['knowledge','resolve','bridges'].includes(k)),'Unsupported model frame');
 const k=readFrame(frames.knowledge,c=>checkCard(c,p)),r=readFrame(frames.resolve,x=>checkResolve(x,p)),b=readFrame(frames.bridges,x=>checkBridges(x,p));
 for(const l of b.result?.links??[])need(input.capability.notion_datasets.includes(l.identity.dataset),'Bridge outside active scope');
 const mappings=[k.result?.mapping,r.result?.mapping,b.result?.source_mapping].filter(x=>x!==undefined);
 need(mappings.every(x=>isDeepStrictEqual(x,mappings[0])),'Conflicting mapping evidence');
 // Access denial invalidates the whole contextual view rather than mixing previous successful responses.
 const denied=[k,r,b].some(x=>x.state==='ACCESS_DENIED');
 const sources=denied?{knowledge:null,resolve:null,bridges:null}:{knowledge:k.result,resolve:r.result,bridges:b.result};
 const c=sources.knowledge,res=sources.resolve,br=sources.bridges,m=denied?undefined:mappings[0];
 const slots=p.sections.map(s=>{
  let x=status(s.state),source=null,frame=null;
  if(s.operation==='knowledge'||s.operation==='lexical')frame=k;
  else if(s.operation==='resolve')frame=r;else if(s.operation==='bridges')frame=b;
  if(denied)x=status('ACCESS_DENIED');
  else if(frame&&failStates.has(frame.state))x=status(frame.state);
  else if(s.id==='local_identity'&&res){x=status('CONTEXTUAL_IDENTITY_CONFIRMED');source='resolve';}
  else if(s.id==='mapping_evidence'&&m!==undefined){x=status(m===null?'NO_RETAINED_MAPPING':'DECLARED_MAPPING',{mapping_status:m?.mapping_status??null});source=res?'resolve':c?'knowledge':'bridges';}
  else if(s.id==='shared_references'&&br){x=status(br.total===0?'NO_SHARED_REFERENCE':br.links.length?'SHARED_REFERENCE_PAGE':'EMPTY_PAGE',{total:br.total,page_count:br.links.length,next_offset:br.next_offset,ambiguous_page:br.links.filter(l=>l.status==='AMBIGUOUS_SHARED_REFERENCE').length});source='bridges';}
  else if(c){
   if(s.id==='native_definitions'){x=nativeState(c.native);source='knowledge';}
   else if(['external_descriptions','external_aliases','encyclopedic_references','lexical_observations','lexical_evidence'].includes(s.id)){
    if(c.mapping===null)x=status('NO_RETAINED_MAPPING');
    else if(s.id==='external_descriptions'||s.id==='external_aliases')x=externalField(c.external[s.id==='external_descriptions'?'description':'aliases'],s.id==='external_descriptions'?'description':'aliases',c.requested_locale,c.mapping.mapping_status);
    else if(s.id==='encyclopedic_references')x=status(c.encyclopedic.observation.state==='FOUND'?'ENCYCLOPEDIC_ENTITY_OBSERVED':'EXTERNAL_ENTITY_UNLOCATED',{mapping_status:c.mapping.mapping_status,not_article_content:true});
    else x=lexicalState(c.lexical);
    source='knowledge';
   }
  }
  // A slot with an absent frame stays unrequested; no fabricated source field.
  const field=s.id==='mapping_evidence'&&source==='bridges'?'source_mapping':s.field;
  return {...s,...x,source:source?{response:source,field}:null};
 });
 let variant='AWAITING_KNOWLEDGE';
 if(denied)variant='ACCESS_DENIED';else if(p.language.knowledge_locale===null)variant='KNOWLEDGE_LOCALE_REQUIRED';else if(!c&&failStates.has(k.state))variant='KNOWLEDGE_UNAVAILABLE';
 else if(c)variant=c.native.requested_locale_definitions.length?'NATIVE_REQUESTED_FIRST':c.native.other_locale_definitions.length?'NATIVE_OTHER_LOCALE_AVAILABLE':c.mapping===null?'LOCAL_CONTEXT_FIRST':'EXTERNAL_OBSERVATIONS_FIRST';
 // Stable slot IDs, no hidden empty sections. When native only in other languages and exact description exists,
 // the exact description can be shown before the separately marked native other-language section.
 const rank=s=>s.id==='native_definitions'?(s.state==='NATIVE_SOURCE_DECLARED_REQUESTED'?0:s.state==='NATIVE_SOURCE_DECLARED_OTHER_LOCALE'?2:8):s.id==='external_descriptions'?(s.state==='EXTERNAL_OBSERVATION'?1:s.state==='EXPLICIT_LANGUAGE_FALLBACK'?3:9):s.id==='external_aliases'?4:s.id==='lexical_observations'?5:0;
 const ordered=p.tabs.map(tab=>({id:tab,section_ids:slots.filter(s=>s.tab===tab).sort((a,z)=>rank(a)-rank(z)).map(s=>s.id)}));
 return {format:FORMAT,...flags,reader:p.reader,identity:p.identity,language:p.language,generation:p.generation,structure:denied?null:p.structure,nature:{state:'NOT_ATTESTED_BY_KU5',classification:null},variant,title_policy:'EXISTING_READER_LABEL_OR_LOCAL_ID',sections:slots,tabs:ordered,responses:sources,presentation_only:true,authorization_policy:'SERVER_AUTHORIZATION_REQUIRED'};
}
