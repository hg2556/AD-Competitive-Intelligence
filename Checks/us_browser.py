"""Serve the exact staged build locally. No authentication or external requests."""
import os,threading,http.server,functools
from playwright.sync_api import sync_playwright
class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self,*args):pass
srv=http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Quiet,directory='site'))
threading.Thread(target=srv.serve_forever,daemon=True).start()
root='http://127.0.0.1:%d/'%srv.server_port
with sync_playwright() as p:
 b=p.chromium.launch(executable_path=os.environ.get('ATLAS_BROWSER'),args=['--disable-gpu'])
 t=b.new_page()
 errors=[]
 t.on('pageerror',lambda e:errors.append(str(e)))
 t.route('**/*',lambda r:r.continue_() if r.request.url.startswith(root) else r.abort())
 t.set_default_timeout(5500)
 import json,urllib.parse
 scope=json.load(open('site/equity/scope.json'))['companies']
 listed=[n for n,x in scope.items() if x['tier']=='US listed']
 t.goto(root+'equity/')
 t.wait_for_function("document.getElementById('scope-filter').value==='US listed'")
 t.select_option('#scope-filter',index=0)
 assert str(len(scope)) in t.inner_text('#directory-results')
 for n in listed:
    t.goto(root+'equity/?company='+urllib.parse.quote(n))
    t.wait_for_selector('#ad-focus')
    for i,v in enumerate(['1000','250','150']):t.fill('#ad-v'+str(i),v)
    assert '15.0%' in t.inner_text('#ad-result') and '850.00' in t.inner_text('#ad-result')
    t.fill('#ad-v2','500')
    assert 'cannot exceed' in t.inner_text('#ad-result')
 print(len(listed),'profiles and sensitivities passed')
 assert not errors,errors
 b.close()
srv.shutdown()
