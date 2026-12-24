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
    # Restore workflow must also accept previously checksummed releases.
    if 'data/release-quality.json' in actual:
        report=json.loads((site/'data/release-quality.json').read_text())
        for ref in report['authoritative_inputs'].values():
            check(actual.get(ref['file'])==ref['sha256'],'Source integrity mismatch '+ref['file'])
        if 'recovery' in report:
            from release_contract import verify_recovery
            verify_recovery(report)
            js=(site/'edition.js').read_text()
            check('[0,6,1,2,4].map' in js,'Incorrect primary navigation')
            check('[0,6,3,1,2,4].map' not in js,'Duplicate Atlas route')
            check('Detailed FITE comparisons' in (site/'therapies/index.html').read_text(),'FITE access missing')
        records=json.loads((site/'data/briefing.json').read_text())['records']
        check(len({r['event_id'] for r in records})==len(records),'Duplicate intelligence events')
        for n in ['equity-cache.json','atlas-literature-cache.json','lab-literature.json','marketcap-cache.json']:
            check('data/'+n not in actual,'Internal cache in publication '+n)
    ET.parse(site/'sitemap.xml')
    for p in site.glob('*.html'):
        s=p.read_text()
        check(s.count('rel="canonical"')==1 and 'og:image' in s,'SEO '+str(p))
        for name in re.findall(r'href="([\w-]+\.html)"',s):check(name in actual,name)
    print('Verified',len(actual),'public files')
# Founder profile. All public links are set here.
NAME='Himanshu Pawankumar Gupta, PhD'
PROFILE='founder.html'
LINKS={'LinkedIn':'https://www.linkedin.com/in/himanshu529/',
       'Google Scholar':'https://scholar.google.com/citations?user=A-6Y-PUAAAAJ',
       'ORCID':'https://orcid.org/0000-0002-1939-3022'}
CITE='Gupta, H. P. (2026). NeuroDrug Atlas: Alzheimer’s Disease Drug Development and Competitive Intelligence Platform. https://neurodrugatlas.com/'
CSS="""
.ndaBrand .fpCredit{display:block;font:400 13px/1.5 system-ui;color:#cae3ed;margin-top:4px}
.fpCredit a{font-weight:650}.ndaBrand .fpCredit a:hover,.ndaFoot a:hover{text-decoration:underline}
.fpCard{margin:20px 0 24px;padding:clamp(18px,4vw,34px);background:linear-gradient(118deg,#102a43 30%,#075e68);color:#fff;border-radius:16px}
.fpTop{display:flex;align-items:center;gap:24px}
.fpCard small{font:700 11px system-ui;color:#9ff5ed;letter-spacing:1.6px}.fpCard h2{font:650 clamp(24px,3.4vw,32px)/1.15 system-ui;letter-spacing:-1px;color:white;margin:8px 0}
.fpCard p{margin:0;color:#dbf2f4}.fpLinks{display:flex;gap:8px;flex-wrap:wrap;margin-top:23px}.fpLinks a,.fpAction{display:inline-block;font:600 13px/1.45 system-ui;padding:10px 12px;border-radius:8px;text-decoration:none;cursor:pointer}
.fpLinks a{color:#fff;border:1px solid #82b8bc}.fpLinks a:last-child,.fpLinks a:hover{background:#b5f6ed;color:#103444}
.fpAction,.ndaDoc a.fpAction{background:#056c70;color:white;border:0}.fpAction:hover{background:#102a43}
.fpNote,.fpCitation{background:#eff7f7;border-left:4px solid #087f8c;padding:15px 20px;margin:20px 0;border-radius:0 10px 10px 0}.fpCitation h3{margin:0}.fpCitation output{margin-left:10px}
@media(max-width:610px){.fpTop{align-items:flex-start;flex-direction:column;gap:14px}.fpLinks a{font-size:12px}.ndaBrand .fpCredit{font-size:12px}.fpCard h2{overflow-wrap:normal}}
"""
from urllib.parse import urlencode, quote

EMAIL = 'contact@neurodrugatlas.com'
CONTACTS = {
    'General inquiry': ('Ask a question about NeuroDrug Atlas or suggest a collaboration.',
                        'Topic: \nQuestion or proposal: '),
    'Database correction': ('Report a missing program, duplicate entry or incorrect company, stage or trial ID.',
                            'Record ID or link: \nCurrent entry: \nProposed correction: \nSource link and date: '),
    'Feedback': ('Share a suggestion or describe an issue using the site.',
                 'Page or feature: \nWhat happened or what would help: '),
    'Scientific correction': ('Flag a mechanism, endpoint, interpretation or FITE comparison for scientific review.',
                              'Program or comparison: \nStatement to review: \nSuggested revision and reasoning: \nDOI, trial ID or source URL and date: ')
}

ROUTES = {'General inquiry':EMAIL, 'Database correction':'corrections@neurodrugatlas.com',
          'Feedback':'feedback@neurodrugatlas.com','Scientific correction':'research@neurodrugatlas.com'}
def mailto(topic, body=''):
    fields = {'subject': 'NeuroDrug Atlas | ' + topic}
    if body:
        fields['body'] = body.replace('\n','\r\n')
    return escape('mailto:' + ROUTES.get(topic,EMAIL) + '?' + urlencode(fields, quote_via=quote))

def contact_page():
    options = ''.join(
        f'<option value="{mailto(topic,body)}" data-note="{escape(note)}">{topic}</option>'
        for topic,(note,body) in CONTACTS.items())
    return f"""<p>Selected inbox <strong id="inbox" style="overflow-wrap:anywhere">{EMAIL}</strong>. Choose a topic to prepare the subject and message in your email app.</p>
    <label for="mailTopic"><strong>What can we help with?</strong></label>
    <select id="mailTopic" style="display:block;width:100%;font:inherit;color:#143e38;background:white;padding:12px;border:1px solid #688680;border-radius:6px;margin-top:8px">{options}</select>
    <p id="mailHint" aria-live="polite">{CONTACTS['General inquiry'][0]}</p>
    <div class="fpLinks"><a id="mailDraft" href="{mailto('General inquiry', CONTACTS['General inquiry'][1])}">Open email draft ↗</a></div>
    <script>
    (()=>{{
      const topic=document.getElementById('mailTopic');
      function sync(){{
        document.getElementById('mailDraft').href=topic.value;
        document.getElementById('inbox').textContent=topic.value.slice(7).split('?')[0];
        document.getElementById('mailHint').textContent=topic.selectedOptions[0].dataset.note;
      }}
      topic.addEventListener('change',sync);
      window.addEventListener('pageshow',sync);
      sync();
    }})();
    </script>
    <p>If the draft does not open, copy the address above and use the topic as your subject.</p>
    <aside class="fpNote">Include only public evidence. Please omit patient details, credentials and confidential information.
    Corrections are reviewed before publication. Email alone cannot change the database.</aside>"""

CSS += """
.mailGrid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(270px,100%),1fr));gap:14px}
.mailGrid a{display:block;text-decoration:none;border:1px solid #bcd9d9;border-radius:14px;padding:20px;background:#f4faf9}
.mailGrid a:hover,.mailGrid a:focus-visible{border-color:#087f8c;background:#e9f6f4}
.mailGrid strong{font-size:17px}.mailGrid span{display:block;color:#365164;margin-top:7px;font-weight:400}
"""

def citation():
    return '<section class="fpCitation"><h3>How to cite NeuroDrug Atlas</h3><p id="fpText">'+escape(CITE)+'</p>'+"""<button class="fpAction" id="fpCopy" type="button">Copy citation</button><output id="fpStatus" aria-live="polite"></output>
    <p>For a changing record, add the access date and record ID. Cite the original study or filing separately.</p></section>
    <script>document.getElementById("fpCopy").onclick=async function(){
    const text=document.getElementById("fpText"),msg=document.getElementById("fpStatus");
    try{await navigator.clipboard.writeText(text.textContent);msg.textContent="Copied"}
    catch{window.getSelection().selectAllChildren(text);msg.textContent="Press Ctrl+C or ⌘C to copy"}
    }</script>"""
DOC_HEAD='<header id="mast"><div class="edWrap"><div class="edBar"><a class="edLogo" href="./#atlas/home"><svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 96 96" width="40" height="40" aria-hidden="true" style="display:block;max-height:40px" fill="none"><path fill="#103f39" d="M46 13C43 2 25 3 22 15C12 15 5 24 8 35C0 40 0 55 8 61C5 73 14 82 24 81C28 94 46 93 46 81Z"/><g stroke="#faf9f4" stroke-width="4.5" stroke-linecap="round"><path d="M20 12Q18 29 33 30M8 35Q23 33 23 48Q23 54 16 57M46 42Q33 42 33 55M22 82Q20 67 34 67M32 20L32 30"/></g><path fill="#087667" d="M50 6A42 42 0 0 1 50 90Z"/><g stroke="#faf9f4" stroke-width="4" stroke-linecap="round"><path d="M52 7C76 22 76 74 52 89M50 48H93M50 28Q71 28 84 21M50 68Q71 68 84 75"/></g><g transform="rotate(-42 63 67)"><rect x="29" y="53" width="68" height="28" rx="14" fill="#faf9f4" stroke="#faf9f4" stroke-width="12"/><rect x="29" y="53" width="68" height="28" rx="14" stroke="#a54121" stroke-width="5"/><path d="M63 53H83A14 14 0 0 1 83 81H63Z" fill="#a54121"/></g></svg>NeuroDrug <em>Atlas</em></a><div class="fpCredit"><a href="library/">Research library</a>\u3000 <a href="contact.html">Contact</a></div></div><nav aria-label="Atlas sections"><a href="./#atlas/home">Home</a><a href="./#atlas/therapies">Therapeutic Atlas</a><a href="./#atlas/programs">Drug Pipeline</a><a href="./#atlas/developers">Companies</a><a href="./#atlas/brief">Intelligence</a><a href="research/">Research</a></nav></div></header>'
DOC_STYLE="<style>\nbody.paper{margin:0;background:#faf9f4;color:#123c36;font:16px/1.65 Arial,sans-serif}\n.paper .ndaDoc{margin:44px auto 62px;background:none;border:0;border-radius:0;padding:0;width:min(90%,860px);max-width:none}\n.paper .ndaDoc :is(h1,h2,h3){font-family:Georgia,'Noto Serif',serif;font-weight:400;line-height:1.15;letter-spacing:-.7px;color:#123c36;margin:32px 0 14px}\n.paper .ndaDoc h2{font-size:38px}.paper .ndaDoc h3{font-size:28px}\n.paper .ndaDoc p{font-size:17px;color:#344e46;margin:12px 0 20px}\n.paper .fpCard{border:0;border-top:2px solid #123c36;border-bottom:1px solid #c4d1c7;background:none;color:#123c36;padding:26px 0 30px;border-radius:0;margin:0}\n.paper .fpCard small{color:#a34b2e;font:700 12px Arial;letter-spacing:1.8px}\n.paper .fpCard h1{font-size:clamp(32px,4.1vw,52px);letter-spacing:-1.7px;margin:14px 0 10px;text-wrap:balance}\n.paper .fpCard p{margin:0;color:#3d5d52}.paper .fpLinks{gap:10px;margin-top:22px}\n.paper .fpLinks a,.paper .fpAction{background:transparent;border:1px solid #afc3bb;color:#0a6055;border-radius:5px;font:600 14px Arial;padding:12px 15px;text-decoration:none}\n.paper .fpLinks a:last-child,.paper .fpLinks a:hover,.paper .fpAction{background:#123c36;color:white}\n.paper .fpNote,.paper .fpCitation{border:0;border-radius:0;border-left:3px solid #197663;background:#e6eee7;color:#123c36;padding:20px 24px;margin:28px 0}\n.paper .fpCitation{border-top:1px solid #bacdc2;border-left:0;background:transparent;padding:24px 0 0}.paper .fpCitation h3{margin:0}.paper .fpCitation p{font-size:15px}\n.paper .fpLinks a:focus-visible,.paper a:focus-visible{outline:3px solid #a34b2e;outline-offset:3px}\n.paper #mast .fpCredit{font-size:14px}\n@media(max-width:760px){.paper #mast{position:static}.paper #mast nav{display:grid;grid-template-columns:repeat(3,1fr);gap:0 10px;padding-bottom:10px}.paper #mast nav a{padding:7px 0;font-size:14px}.paper #mast .fpCredit{display:none}.paper .ndaDoc{margin:20px auto 36px}.paper .fpLinks{display:grid;grid-template-columns:1fr 1fr;gap:6px}.paper .fpLinks a{font-size:13px;text-align:center;padding:12px 4px}.paper .fpCard h1{letter-spacing:-1px}.paper .ndaDoc h3{font-size:24px}}\n</style>"

def founder():
    buttons=''.join(f'<a href="{escape(url)}" rel="me noopener noreferrer" target="_blank">{label} →</a>' for label,url in LINKS.items())
    return f"""<section class="fpCard"><div class="fpTop"><div><small>FOUNDER &amp; SCIENTIFIC LEAD</small><h1>{NAME}</h1><p>Neuroscience researcher · New York</p></div></div>
    <div class="fpLinks">{buttons}<a href="{mailto('Contact founder')}">Contact founder →</a></div></section>
    <h3>Why I built NeuroDrug Atlas</h3>
    <p>When a drug trial ends, what should the next research team do differently? I built NeuroDrug Atlas to help readers trace that question from a clinical result to the design of another Alzheimer’s disease therapy.</p>
    <p>For example, two antibodies can target amyloid yet bind different forms of it. In <a href="fite.html">Failure-Informed Therapeutic Evolution (FITE)</a>, I compare those design choices alongside trial populations, outcomes and remaining uncertainties. A later trial’s success alone cannot tell us which change made the difference.</p>
    <h3>Research background</h3>
    <p>I am an Associate Research Scientist at Columbia University’s Mortimer B. Zuckerman Mind Brain Behavior Institute. I study how neural circuits develop and how neurons select their connections. My work combines developmental neurobiology, single-cell transcriptomics and connectomics with computational analysis.</p>
    <p>My broader interests include neurodegeneration, translational neuroscience and pharmaceutical competitive intelligence. The Atlas brings together clinical evidence, drug mechanisms and company information so readers can evaluate each program in context.</p>
    <aside class="fpNote"><strong>Independent project</strong><br>I developed NeuroDrug Atlas in a personal capacity. Columbia University has no affiliation with the project and does not endorse it.</aside>
    {citation()}<a href="about.html">About the Atlas</a> · <a href="methods.html">Data and methods</a>"""
def structured(k,t,desc,url):
    if not k:
        return json.dumps({'@context':'https://schema.org','@type':'WebSite','name':'NeuroDrug Atlas','url':url,'description':desc})
    person={'@type':'Person','@id':base+PROFILE+'#person','name':'Himanshu Pawankumar Gupta','alternateName':'Himanshu Gupta','honorificSuffix':'PhD','jobTitle':'Founder & Scientific Lead','url':base+PROFILE,'sameAs':list(LINKS.values()),'knowsAbout':['Neuroscience','Connectomics','Alzheimer’s disease drug development']}
    org={'@type':'Organization','@id':base+'#project','name':'NeuroDrug Atlas','url':base,'founder':{'@id':person['@id']}}
    page={'@type':'ProfilePage' if k=='founder' else 'WebPage' if k else 'WebSite','@id':url+'#page','url':url,'name':t,'description':desc,'creator':{'@id':person['@id']},'publisher':{'@id':org['@id']}}
    if k=='founder':page['mainEntity']={'@id':person['@id']}
    return json.dumps({'@context':'https://schema.org','@graph':[page,person,org]}).replace('<',r'\u003c')

def build():
    token=os.getenv('CLOUDFLARE_WEB_ANALYTICS_TOKEN','').strip()
    check(not token or re.fullmatch('[0-9a-fA-F]{32}',token),'Use only the 32 hex character public analytics beacon token')
    beacon=('<script defer src="https://static.cloudflareinsights.com/beacon.min.js" data-cf-beacon=\'{"token":"'+token+'"}\'></script>') if token else ''
    pages=json.loads((a/'pages.json').read_text())
    pages['founder']=['Founder','Himanshu Pawankumar Gupta, PhD, founded NeuroDrug Atlas to study therapeutic design after clinical setbacks.',founder()]
    pages['about'][2]=pages['about'][2].split('<h3>How to cite')[0]+'<a class="fpAction" href="founder.html">Meet Himanshu Gupta, PhD →</a>'+citation()
    pages['contact']=['Contact', 'Choose the correct inbox for questions, feedback and corrections.',contact_page()]
    pages['privacy'][2] += '<h3>Email correspondence</h3><p>Contact buttons open your email app. If you send a message, Cloudflare Email Routing forwards it to the project inbox, including your sender address. Correspondence is separate from the public approval workflow. Please use public sources and omit sensitive information.</p>'
    pages['privacy'][2] += """<h3>Optional accounts and weekly emails</h3><p>Cloudflare Workers and D1 process sign-in, your email address, explicitly saved searches and email choices. Account searches are linked to your email, and administrators with database access can see these records. We do not automatically save every query to the account. Local workspace items and shared links remain separate. Avoid patient or confidential details.</p><p>Cloudflare Turnstile checks sign-ins. An essential session cookie lasts up to seven days. Resend processes login codes and requested digests and alerts. Topics can reveal interests. Subscribe only if comfortable receiving them by email. Unsubscribe from the message or your account. Account deletion removes active account records, preferences and synced searches. Short-lived abuse controls, service logs, provider backups and delivered messages may persist. Questions? Email contact@neurodrugatlas.com.</p>"""
    pages['privacy'][2]+="""<h3>Workspace and delivery</h3><p>Saved views, followed entities, notes, bookmarks, comparisons, delivery choices and optional history can sync to your account. Browser-only data can remain on this device. Use account export or deletion to manage your records. We use short-lived recovery copies, service logs, delivery events and a suppression list to prevent unwanted mail. Aggregated counts help monitor service reliability. Administrator access is restricted. Do not enter confidential or patient information.</p>"""
    head='<header class="ndaBrand"><div><h1><a href="./"><img src="mark.svg" alt="" width="46" height="46">NeuroDrug Atlas</a></h1><div class="fpCredit"><a href="founder.html">About the founder ↗</a></div></div><span>Alzheimer’s disease · Drug development intelligence</span><a href="library/">Research library</a><a href="about.html">About the Atlas ↗</a></header>'
    foot='<footer class="ndaFoot"><div>'+''.join('<a href="'+k+'.html">'+v[0]+'</a>' for k,v in pages.items())+'<a href="./#atlas/guide">User guide</a><a href="./releases/">Datasets</a></div><div>© 2026 NeuroDrug Atlas · <a href="founder.html">Founded and developed by Himanshu Gupta, PhD</a> · Independent research resource · No medical or investment advice</div></footer>'
    homefoot=foot.replace('<a href="founder.html">Founded and developed by Himanshu Gupta, PhD</a> · ','')
    def meta(k,t,desc):
        url=base+(k+'.html' if k else '')
        fields={'title':t,'description':desc,'url':url,'image':base+'share.png','type':'website','site_name':'NeuroDrug Atlas'}
        tags=''.join('<meta property="og:'+n+'" content="'+escape(v)+'">' for n,v in fields.items())
        ld=structured(k,t,desc,url)
        author='<meta name="author" content="Himanshu Pawankumar Gupta, PhD">' if k else ''
        return f'<title>{escape(t)}</title>{author}<meta name="description" content="{escape(desc)}"><link rel="canonical" href="{url}"><link rel="icon" href="mark.svg"><meta name="referrer" content="strict-origin-when-cross-origin"><meta name="twitter:card" content="summary_large_image">{tags}<script type="application/ld+json">{ld}</script><style>'+(a/'theme.css').read_text()+CSS+'</style><link rel="stylesheet" href="edition.css">'+beacon
    path=Path('index.html')
    s=path.read_text()
    for label in ['head','foot']:
        s=re.sub('<!--atlas-'+label+'-->.*?<!--/atlas-'+label+'-->','',s,flags=re.S)
    s=re.sub('<title>[^<]*</title>','',s,count=1)
    s=re.sub('<body><header.*?</header>','<body>'+head,s,count=1,flags=re.S)
    title='NeuroDrug Atlas | Alzheimer’s drug pipeline and clinical trials'
    desc='Explore Alzheimer’s drug candidates, mechanisms, clinical trials, company news and changes in therapeutic design after setbacks.'
    s=s.replace('</head>','<!--atlas-head-->'+meta('',title,desc)+'<script>window.atlasJump=location.hash</script><!--/atlas-head--></head>',1)
    s=s.replace('</body>','<!--atlas-foot-->'+homefoot+'<script src="member.js" defer></script><!--/atlas-foot--></body>',1)
    marker='/* AD-UPGRADE-END */'
    hook=' h.onclick=e=>{const t=e.target.closest(\'[data-master]\')'
    check(s.count(marker)==s.count(hook)==1 and head in s,'Homepage integration changed')
    if 'function atlasHome(' not in s:
        s=s.replace(hook,' atlasHome(h,d);\n'+hook).replace(marker,(a/'home.js').read_text()+'\n'+marker)
    check(s.count('function atlasHome(')==1 and s.count('atlasHome(h,d);')==1,'Duplicate homepage')
    s=s.replace("home.after(strip)", "(home.parentNode.querySelector('.ndaMore')?.append(strip) ?? (strip.isConnected || home.after(strip)))")
    path.write_text(s)
    site.mkdir(exist_ok=False)
    shutil.copy(a/'share.png',site/'share.png')
    (site/'mark.svg').write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 96 96" width="96" height="96" fill="none">\n<path fill="#103f39" d="M46 13C43 2 25 3 22 15C12 15 5 24 8 35C0 40 0 55 8 61C5 73 14 82 24 81C28 94 46 93 46 81Z"/>\n<g stroke="#faf9f4" stroke-width="4.5" stroke-linecap="round"><path d="M20 12Q18 29 33 30M8 35Q23 33 23 48Q23 54 16 57M46 42Q33 42 33 55M22 82Q20 67 34 67M32 20L32 30"/></g>\n<path fill="#087667" d="M50 6A42 42 0 0 1 50 90Z"/>\n<g stroke="#faf9f4" stroke-width="4" stroke-linecap="round"><path d="M52 7C76 22 76 74 52 89M50 48H93M50 28Q71 28 84 21M50 68Q71 68 84 75"/></g>\n<g transform="rotate(-42 63 67)"><rect x="29" y="53" width="68" height="28" rx="14" fill="#faf9f4" stroke="#faf9f4" stroke-width="12"/><rect x="29" y="53" width="68" height="28" rx="14" stroke="#a54121" stroke-width="5"/><path d="M63 53H83A14 14 0 0 1 83 81H63Z" fill="#a54121"/></g>\n</svg>')
    for file in ('edition.js','edition.css','hybrid.css','Geist.ttf','Geist-OFL.txt','neuron.webp'):
        shutil.copy(Path('scripts')/file,site/file)
    # Start data downloads before parsing the embedded legacy interface.
    boot = """<style>
html.ndaStarting{background:#faf9f4}
html.ndaStarting body:not(.edition){visibility:hidden!important}
html.ndaStarting body:not(.edition)::before{content:"NeuroDrug Atlas";position:fixed;inset:0;display:grid;place-items:center;background:#faf9f4;color:#123c36;font:clamp(24px,5vw,38px) Georgia,serif;visibility:visible;z-index:2147483647}
</style><script>
(function(){
 const root=document.documentElement;
 root.classList.add('ndaStarting');
 const finished=()=>root.classList.remove('ndaStarting');
 window.setTimeout(finished,10000);
 window.addEventListener('error',function(event){
   if(event.target?.getAttribute?.('src')?.startsWith('edition.js'))finished();
 },true);
})();
</script>"""
    boot += ''.join('<link rel="preload" as="fetch" crossorigin="anonymous" href="data/'+key+'.json">' for key in ['master','briefing','alerts','evidence_center'])
    style_id=hashlib.sha256((site/'hybrid.css').read_bytes()).hexdigest()[:12]
    boot += f'<link rel="stylesheet" href="hybrid.css?v={style_id}"><link rel="preload" as="image" href="neuron.webp" fetchpriority="high"><link rel="preload" as="font" href="Geist.ttf" crossorigin>'
    public=s.replace('</head>',boot+'</head>',1)
    rev=hashlib.sha256((site/'edition.js').read_bytes()).hexdigest()[:12]
    (site/path).write_text(public.replace('</body>',f'<script defer src="edition.js?v={rev}"></script></body>',1))
    for p in Path('data').rglob('*'):
        check(not p.is_symlink() and (p.is_dir() or p.suffix in ['.json','.csv','.html']) and not p.name.startswith('.'),'Unexpected public file '+str(p))
    shutil.copytree('data',site/'data',ignore=shutil.ignore_patterns('equity-cache.json','atlas-literature-cache.json','lab-literature.json','marketcap-cache.json'))
    shutil.copy('scripts/member.js',site/'member.js')
    check(s.count('src="member.js"')==1,'Account integration error')
    shutil.copy('scripts/reader.css',site/'reader.css')
    for k,(title,description,body) in pages.items():
        policy='Cloudflare Web Analytics is enabled for these Atlas pages.' if token else 'This build includes no Cloudflare analytics beacon.'
        (site/(k+'.html')).write_text('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'+meta(k,('Himanshu Gupta, PhD · Founder' if k=='founder' else title)+' | NeuroDrug Atlas',description)+DOC_STYLE+'</head><body class="paper">'+DOC_HEAD+'<main class="ndaDoc">'+('' if k=='founder' else '<h2>'+title+'</h2><p>'+description+'</p>')+body.replace('ANALYTICS_STATE',policy)+'</main>'+foot+'</body></html>')
    for page in site.glob('*.html'):
        doc=page.read_text()
        check(doc.count('class="fpCredit"')==1,'Missing credit')
        check(doc.count('data-cf-beacon=')==int(bool(token)),'Analytics count')
        if page.name=='index.html':
            check(NAME not in doc and 'Founded and developed by Himanshu' not in doc,'Unexpected founder credit')
            continue
        check('Selected research' not in doc,'Research list still present')
        graph=json.loads(doc.split('<script type="application/ld+json">')[1].split('</script>')[0])['@graph']
        check(graph[0]['creator']==graph[2]['founder'],'Creator mismatch')
    contact=(site/'contact.html').read_text()
    check('github.com/' not in contact and all(mailto(t,b) in contact for t,(_,b) in CONTACTS.items()),'Check public contact paths')
    check(mailto('Contact founder') in (site/PROFILE).read_text(),'Missing founder email')
    check('class="paper"' in (site/PROFILE).read_text() and '<h1>'+NAME+'</h1>' in (site/PROFILE).read_text(),'Founder theme missing')
    check(CITE in (site/PROFILE).read_text(),'Missing citation')
    (site/'robots.txt').write_text('User-agent: *\nAllow: /\nSitemap: '+base+'sitemap.xml\n')
    (site/'sitemap.xml').write_text('<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'+''.join('<url><loc>'+base+n+'</loc></url>' for n in ['']+[k+'.html' for k in pages])+'</urlset>')
    import atlas_release
    atlas_release.build(site,s,beacon)
    import research_build
    research_build.build(site)
    research=site/'research/index.html'
    bar=DOC_HEAD.replace('href="./','href="../').replace('href="library/','href="../library/').replace('href="research/','href="../research/').replace('href="contact.html','href="../contact.html')
    research.write_text(re.sub(r'<header>.*?</header>',lambda m:bar,research.read_text(),count=1).replace('<title>', '<link rel="stylesheet" href="../edition.css"><title>',1).replace('</style>', '</style><style>body #mast{width:100%;display:block}#mast nav a{font:600 15px Arial}#mast .edLogo{font-family:Georgia,serif}#mast .fpCredit a{font:600 14px Arial} @media(max-width:760px){#mast .fpCredit{display:none}#mast nav{display:grid;grid-template-columns:repeat(3,1fr);gap:0}#mast nav a{font-size:14px;padding:7px 0}#mast{position:static}}</style>',1))
    check('Research publications' not in (site/PROFILE).read_text(),'Unexpected publications link')
    import credibility
    credibility.build(site,beacon)
    import runpy
    runpy.run_path('lab/build.py',run_name='__main__')
    runpy.run_path('equity/build.py',run_name='__main__')
    runpy.run_path('scripts/release_contract.py',run_name='__main__')
    check((site/'data/release-quality.json').is_file() and (site/'quality/index.html').is_file(),'Missing release contract')
    for sub,anchor,label in [('research/index.html','/quality/','Evidence coverage & methods'),('therapies/index.html','/quality/','Comparison coverage & open evidence questions'),('research/index.html','/equity/','Company research & valuation'),('research/index.html','/lab/','Research Lab'),('research/index.html','/library/','Reference library')]:
        dest=site/sub
        if dest.exists():
            content=dest.read_text()
            if anchor not in content:dest.write_text(content.replace('</body>',f'<p style="text-align:center"><a href="{anchor}">{label}</a></p></body>',1))
    (site/'manifest.json').write_text(json.dumps(hashes(),indent=2))
if __name__=='__main__':
    if '--verify' not in sys.argv:build()
    verify()
