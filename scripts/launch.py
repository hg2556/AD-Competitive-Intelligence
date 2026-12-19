"""Build the public site after the intelligence modules have been assembled."""
from pathlib import Path
import os,re,shutil,json,hashlib,sys
from html import escape
from xml.etree import ElementTree as ET
base='https://neurodrugatlas.com/'
a=Path('atlas')
site=Path('site')
def check(v,msg):
    if not v:raise ValueError(msg)
def hashes():
    out={}
    for p in sorted(site.rglob('*')):
        check(not p.is_symlink(),'Unsafe link')
        if p.is_file() and p!=site/'manifest.json':
            out[p.relative_to(site).as_posix()]=hashlib.sha256(p.read_bytes()).hexdigest()
    return out
def verify():
    actual=hashes()
    check(actual==json.loads((site/'manifest.json').read_text()),'Backup integrity error')
    for n in ['index.html','data/master.json','mark.svg','sitemap.xml','share.png','privacy.html','contact.html']:
        check(n in actual,'Incomplete site '+n)
    ET.parse(site/'sitemap.xml')
    for p in site.glob('*.html'):
        s=p.read_text()
        check(s.count('rel="canonical"')==1 and 'og:image' in s,'SEO '+str(p))
        for name in re.findall(r'href="([\w-]+\.html)"',s):check(name in actual,name)
    print('Verified',len(actual),'public files')
def build():
    token=os.getenv('CLOUDFLARE_WEB_ANALYTICS_TOKEN','').strip()
    check(not token or re.fullmatch('[0-9a-fA-F]{32}',token),'Use only the 32 hex character public analytics beacon token')
    beacon=('<script defer src="https://static.cloudflareinsights.com/beacon.min.js" data-cf-beacon=\'{"token":"'+token+'"}\'></script>') if token else ''
    pages=json.loads((a/'pages.json').read_text())
    head='<header class="ndaBrand"><h1><a href="./"><img src="mark.svg" alt="" width="46" height="46">NeuroDrug Atlas</a></h1><span>Alzheimer’s disease · Drug development intelligence</span><a href="about.html">About the Atlas ↗</a></header>'
    foot='<footer class="ndaFoot"><div>'+''.join('<a href="'+k+'.html">'+v[0]+'</a>' for k,v in pages.items())+'<a href="./#review">Scientific review</a></div><div>NeuroDrug Atlas · Independent research resource · No medical or investment advice</div></footer>'
    def meta(k,t,desc):
        url=base+(k+'.html' if k else '')
        fields={'title':t,'description':desc,'url':url,'image':base+'share.png','type':'website','site_name':'NeuroDrug Atlas'}
        tags=''.join('<meta property="og:'+n+'" content="'+escape(v)+'">' for n,v in fields.items())
        ld=json.dumps({'@context':'https://schema.org','@type':'WebPage' if k else 'WebSite','url':url,'name':t,'description':desc})
        return f'<title>{escape(t)}</title><meta name="description" content="{escape(desc)}"><link rel="canonical" href="{url}"><link rel="icon" href="mark.svg"><meta name="referrer" content="strict-origin-when-cross-origin"><meta name="twitter:card" content="summary_large_image">{tags}<script type="application/ld+json">{ld}</script><style>'+(a/'theme.css').read_text()+'</style>'+beacon
    path=Path('index.html')
    s=path.read_text()
    for label in ['head','foot']:
        s=re.sub('<!--atlas-'+label+'-->.*?<!--/atlas-'+label+'-->','',s,flags=re.S)
    s=re.sub('<title>[^<]*</title>','',s,count=1)
    s=re.sub('<body><header.*?</header>','<body>'+head,s,count=1,flags=re.S)
    title='NeuroDrug Atlas | Alzheimer’s drug pipeline and clinical trials'
    desc='Explore Alzheimer’s drug candidates, mechanisms, clinical trials, company news and changes in therapeutic design after setbacks.'
    s=s.replace('</head>','<!--atlas-head-->'+meta('',title,desc)+'<!--/atlas-head--></head>',1)
    s=s.replace('</body>','<!--atlas-foot-->'+foot+'<!--/atlas-foot--></body>',1)
    marker='/* AD-UPGRADE-END */'
    hook=' h.onclick=e=>{const t=e.target.closest(\'[data-master]\')'
    check(s.count(marker)==s.count(hook)==1 and head in s,'Homepage integration changed')
    if 'function atlasHome(' not in s:
        s=s.replace(hook,' atlasHome(h,d);\n'+hook).replace(marker,(a/'home.js').read_text()+'\n'+marker)
    check(s.count('function atlasHome(')==1 and s.count('atlasHome(h,d);')==1,'Duplicate homepage')
    s=s.replace("home.after(strip)", "(home.parentNode.querySelector('.ndaMore')?.append(strip) ?? (strip.isConnected || home.after(strip)))")
    path.write_text(s)
    site.mkdir(exist_ok=False)
    for f in ['mark.svg','share.png']:shutil.copy(a/f,site/f)
    shutil.copy(path,site/path)
    for p in Path('data').rglob('*'):
        check(not p.is_symlink() and (p.is_dir() or p.suffix in ['.json','.csv','.html']) and not p.name.startswith('.'),'Unexpected public file '+str(p))
    shutil.copytree('data',site/'data')
    for k,(title,description,body) in pages.items():
        policy='Cloudflare Web Analytics is enabled for these Atlas pages.' if token else 'This build includes no Cloudflare analytics beacon.'
        (site/(k+'.html')).write_text('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'+meta(k,title+' | NeuroDrug Atlas',description)+'</head><body>'+head+'<main class="ndaDoc"><a href="./">← Dashboard</a><h2>'+title+'</h2><p>'+description+'</p>'+body.replace('ANALYTICS_STATE',policy)+'</main>'+foot+'</body></html>')
    (site/'robots.txt').write_text('User-agent: *\nAllow: /\nSitemap: '+base+'sitemap.xml\n')
    (site/'sitemap.xml').write_text('<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'+''.join('<url><loc>'+base+n+'</loc></url>' for n in ['']+[k+'.html' for k in pages])+'</urlset>')
    (site/'manifest.json').write_text(json.dumps(hashes(),indent=2))
if __name__=='__main__':
    if '--verify' not in sys.argv:build()
    verify()
