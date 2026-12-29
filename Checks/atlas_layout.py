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
 for width in [1348,1024,390,320]:
    t.set_viewport_size({'width':width,'height':900})
    t.goto(root)
    t.wait_for_selector('#homeBars a')
    stages=t.locator('#homeBars a span').all_inner_texts()
    print(width,stages,t.evaluate('''()=>[document.documentElement.scrollWidth,document.querySelector('#mast').offsetHeight,document.querySelector('.conciseHero').offsetHeight]'''),errors)
    assert t.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
    assert stages.index('Phase 1')<stages.index('Phase 2')<stages.index('Phase 3')
    t.locator('[data-mechanism="tau"]').click()
    assert 'Tau' in t.locator('#homeMechanism').inner_text()
 t.locator('#homeBars a').filter(has_text='Phase 2').click()
 t.locator('#edResult').wait_for()
 print(t.locator('#edResult').inner_text()[:60])
 t.goto(root+'equity/?company=AbbVie')
 t.get_by_text('Aliada Therapeutics',exact=False).first.wait_for(state='attached')
 print(t.locator('#ownershipHistory').inner_text())
 assert 'ABBV-1758' in t.locator('#ownershipHistory').inner_text()
 assert not errors,errors
 b.close()
srv.shutdown()
