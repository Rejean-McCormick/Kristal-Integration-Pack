#!/usr/bin/env python3
"""Loopback-only read-only search UI. One reader per process; no static file serving."""
import argparse, hashlib, html, json, sqlite3, urllib.parse, sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from knowledge_cards import guard, need, load, LANGS
from knowledge_search import search

def esc(s):return html.escape(str(s if s is not None else ''),quote=True)
def url(base,params):return base+'?'+urllib.parse.urlencode(params)
NAMES={'fr':'français','en':'English','es':'español','it':'italiano','fi':'suomi','de':'Deutsch'}
STYLE='''*{box-sizing:border-box}body{margin:0;background:#f4f6f8;color:#172c3e;font:16px/1.5 system-ui,sans-serif}main{max-width:1000px;margin:auto;padding:24px}header{display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap}header strong{letter-spacing:.12em}small,.muted{color:#536575}h1{font-size:clamp(1.6rem,4vw,2.5rem);margin:.5em 0 .2em}h2{font-size:1.15rem;margin:0 0 .35em;overflow-wrap:anywhere}form,article{background:white;border:1px solid #d6dfe6;border-radius:12px;padding:18px;margin:16px 0}.search{display:flex;gap:10px;margin:8px 0 15px}.search input{flex:1;min-width:0}input,select,button{font:inherit;padding:8px 10px;border:1px solid #99aab8;border-radius:6px}button{background:#205c75;color:white;cursor:pointer;border-color:#205c75}a{color:#165771;font-weight:600;overflow-wrap:anywhere}a:focus-visible,button:focus-visible,input:focus-visible,select:focus-visible{outline:3px solid #d08423;outline-offset:3px}.filters{display:flex;gap:16px;flex-wrap:wrap;align-items:end}.filter{display:flex;flex-direction:column;max-width:100%}.checks{display:flex;gap:16px;flex-wrap:wrap;margin-top:12px}.meta{display:flex;gap:10px;flex-wrap:wrap;font-size:.85rem;color:#536575}.candidate{color:#815211}.snippet{white-space:pre-wrap;overflow-wrap:anywhere;margin:.7em 0}.path{font:13px ui-monospace,monospace;overflow-wrap:anywhere}nav{display:flex;justify-content:space-between;gap:15px;margin:24px 0}details{font-size:.85rem;margin-top:9px}footer{font-size:.85rem;color:#536575}'''

def reader_link(r,reader,locale,port):
    base=f'http://127.0.0.1:{port}/'
    if reader=='light':
        p={'ui':locale,'k':r['dataset'],'r':r['revision'],'lens':'constellation','ids':'1'}
        if r['kind']=='notion':p['focus']=r['local_id'];return url(base,p),True
        if r['local_id'].startswith('file:'):p.update(lens='registry',focus=r['local_id']);return url(base,p),True
        p['lens']='discover';return url(base,p),False
    # Optional guarded KU3 patch recognizes these parameters. Requires KU2 settings.
    return url(base,{'ku3_dataset':r['dataset'],'ku3_focus':r['local_id'],'ku3_graph':r['graph_sha'],'ku3_locale':locale}),True

def render(c,reader,messages,params,reader_port):
    locale=params.get('ui','fr');need(locale in LANGS,'Locale');t=lambda k:messages[k][locale];q=params.get('q','');kind=params.get('kind','all');dataset=params.get('dataset','');need(kind in ('all','notion','document') and len(dataset)<=100,'Filter');english=params.get('en','1')=='1';original=params.get('und','1')=='1';all_languages=params.get('all_lang','0')=='1';page=int(params.get('page','0'));need(0<=page<=200,'Page');domain=list(c.execute('SELECT dataset,min(title) FROM occurrences GROUP BY dataset ORDER BY min(title),dataset'));need(not dataset or dataset in {d[0] for d in domain},'Unknown domain');base={'ui':locale,'q':q,'kind':kind,'dataset':dataset,'en':str(int(english)),'und':str(int(original)),'all_lang':str(int(all_languages))};err=False
    try:r=search(c,q,locale,english,original,kind,dataset,page,all_languages) if q.strip() else {'results':[],'more':False,'page':page}
    except (ValueError,sqlite3.Error):r={'results':[],'more':False,'page':page};err=True
    def domain_title(slug,title):return messages.get('_domains',{}).get(slug,{}).get(locale,title)
    domain.sort(key=lambda d:domain_title(d[0],d[1]).casefold())
    def option(v,name,selected):return '<option value="'+esc(v)+'"'+(' selected' if v==selected else '')+'>'+esc(name)+'</option>'
    s=['<!doctype html><html lang="'+locale+'"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>'+esc(t('search'))+' · Konstellation</title><style>'+STYLE+'</style><main>',f'<header><strong>KONSTELLATION'+(' LIGHT' if reader=='light' else '')+'</strong><small>'+esc(t('private'))+'</small></header>',f'<h1>{esc(t("search"))}</h1><p class="muted">{esc(t("intro"))}</p>',f'<form method="get" action="/"><label for="q">{esc(t("query"))}</label><div class="search"><input name="q" id="q" maxlength="160" required value="{esc(q)}" autofocus><button>{esc(t("submit"))}</button></div><div class="filters"><label class="filter">Language<select name="ui">'+''.join(option(l,NAMES[l],locale) for l in LANGS)+'</select></label>',f'<label class="filter">{esc(t("kind"))}<select name="kind">'+''.join(option(k,t(k),kind) for k in ('all','notion','document') if reader=='light' or k!='document')+'</select></label>',f'<label class="filter">{esc(t("domain"))}<select name="dataset">'+option('',t('all'),dataset)+''.join(option(d[0],domain_title(d[0],d[1]),dataset) for d in domain)+'</select></label></div><div class="checks">']
    # Hidden form marker avoids unchecked inputs being interpreted as default on.
    s.append('<input type="hidden" name="form" value="1">')
    for k,val,label in [('en',english,'english'),('und',original,'original'),('all_lang',all_languages,'allLanguages')]:s.append(f'<label><input type="checkbox" name="{k}" value="1"'+(' checked' if val else '')+'>'+esc(t(label))+'</label>')
    s.append('</div></form>')
    if err:s.append('<p role="alert">'+esc(t('invalid'))+'</p>')
    elif q.strip() and not r['results']:s.append('<p>'+esc(t('empty'))+'</p>')
    for x in r['results']:
        lang=lambda l:t('unknown') if l=='und' else l.upper() if l else ''
        link,direct=reader_link(x,reader,locale,reader_port);status=x['mapping_status'];s.append('<article><div class="meta"><span>'+esc(t(x['kind']))+'</span><span>'+esc(domain_title(x['dataset'],x['title']))+'</span><span>'+esc(lang(x['label_locale']))+'</span></div><h2><a href="'+esc(link)+'">'+esc(x['display_label'])+'</a></h2>')
        if x['matched']:s.append('<p class="snippet"><small>'+esc(t('match'))+' · '+esc(lang(x['locale']))+'</small><br>'+esc(x['matched'])+'</p>')
        if x['kind']=='notion':s.append('<div class="meta"><span class="'+('candidate' if status=='candidate' else '')+'">'+esc(t(status or 'none'))+'</span>'+('<span>'+esc(x['external_id'])+'</span>' if x['external_id'] else '')+'</div>')
        if x['source_path']:s.append('<p class="path">'+esc(x['source_path'])+'</p>')
        s.append('<p><a href="'+esc(link)+'">'+esc(t('open' if direct else 'openDomain'))+' ↗</a></p><details><summary>IDs / SHA-256</summary><div class="path">'+esc(x['local_id'])+'<br>'+esc(x['namespace'])+'<br>'+esc(x['graph_sha'])+'</div></details></article>')
    if q.strip():s.append('<nav>'+('<a href="'+esc(url('/',{**base,'page':page-1}))+'">← '+esc(t('previous'))+'</a>' if page else '<span></span>')+'<span>'+esc(t('page'))+' '+str(page+1)+'</span>'+('<a href="'+esc(url('/',{**base,'page':page+1}))+'">'+esc(t('next'))+' →</a>' if r['more'] and page<200 else '<span></span>')+'</nav>')
    s.append('<footer>'+esc(t('notice'))+'<p>'+esc(t('readerUnavailable'))+'</p></footer></main></html>');return ''.join(s).encode('utf8')

def open_index(root,reader):
    root=guard(root);report=load(root/'RAPPORT.json');need(report['format']=='koa.knowledge-search-report/1' and report['publication_authorized'] is False,'Invalid report');d=report['readers'][reader];p=guard(root/(reader+'.sqlite'));need(p.stat().st_size==d['bytes'],'Index size drift')
    with p.open('rb') as f:need(hashlib.file_digest(f,'sha256').hexdigest()==d['sha256'],'Index drift')
    c=sqlite3.connect(p.as_uri()+'?mode=ro&immutable=1',uri=True);c.execute('PRAGMA query_only=ON');m=dict(c.execute('SELECT key,value FROM meta'));need(m=={'format':'koa.knowledge-search/1','reader':reader,'publication_authorized':'false'},'Index scope mismatch');return c

def main():
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);p.add_argument('--reader',choices=['light','kon'],required=True);p.add_argument('--ui',type=Path,required=True);p.add_argument('--port',type=int,required=True);p.add_argument('--reader-port',type=int,required=True);a=p.parse_args();need(all(1024<=v<=65535 for v in (a.port,a.reader_port)) and a.port!=a.reader_port,'Ports');c=open_index(a.root,a.reader);messages=load(a.ui)
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):pass # Never log queries or private terms.
        def do_GET(self):
            if self.headers.get('Host') not in (f'127.0.0.1:{a.port}',f'localhost:{a.port}') or self.headers.get('Sec-Fetch-Site')=='cross-site':self.send_error(403);return
            if len(self.path)>4096:self.send_error(414);return
            try:
                path=urllib.parse.urlsplit(self.path);need(path.path=='/' and not path.netloc and not path.scheme,'Path');values=urllib.parse.parse_qs(path.query,keep_blank_values=True,max_num_fields=12);need(all(len(v)==1 for v in values.values()),'Repeated parameter');params={k:v[0] for k,v in values.items()};need(set(params)<={'q','ui','kind','dataset','en','und','page','form','all_lang'},'Parameters')
                if params.get('form')=='1':params.setdefault('en','0');params.setdefault('und','0')
                b=render(c,a.reader,messages,params,a.reader_port)
            except (ValueError,KeyError,sqlite3.Error):self.send_error(400,'Invalid search');return
            self.send_response(200);self.send_header('Content-Type','text/html; charset=utf-8');self.send_header('Content-Length',str(len(b)));self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.send_header('Referrer-Policy','no-referrer');self.send_header('X-Frame-Options','DENY');self.send_header('Content-Security-Policy',"default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'");self.end_headers();self.wfile.write(b)
        def do_POST(self):self.send_error(405)
    with HTTPServer(('127.0.0.1',a.port),Handler) as server:
        print(f'KU3 {a.reader} PRIVATE SEARCH http://127.0.0.1:{a.port}/',flush=True)
        try:server.serve_forever()
        except KeyboardInterrupt:pass
        finally:c.close()
if __name__=='__main__':main()
