"""Read-only enrichment for the Therapeutic Evolution Atlas."""
import json,re,datetime,os,time
from urllib.request import urlopen,Request
from urllib.parse import urlencode
from pathlib import Path

# The secondary taxonomy is intentionally broader than the ten pathways.
MAP="""0082|synapse|α7 nicotinic receptor modulation • external association
0046|immune|Innate immunity
0062||Multi-target botanical
0118|immune|Innate immunity
0109|synapse|Cannabinoid signaling
0096|mitochondria|Oxidative injury
0043|neurons|Cortisol signaling
0089||Circulating factors
0002||Reproductive neuroendocrine signaling
0183|proteostasis|LRRK2 and vesicle trafficking
0067|synapse|Cannabinoid signaling
0136|neurons|Klotho and aging
0077|immune|Pathogen-associated proteases
0115||Reproductive neuroendocrine signaling
0141|synapse|Neuronal chloride balance
0088||Combination • components undisclosed
0158|immune|Microbiome and host signaling
0152|mitochondria|Oxidative injury
0102||Multi-target stress response
0085|synapse|Monoamine metabolism
0057|synapse|Sigma-2 and oligomer toxicity
0084|mitochondria|Reactive carbonyl stress
0053|synapse|Endocannabinoid metabolism
0045|mitochondria|Energy metabolism
0073|neurons|Glucocorticoid signaling
0035|synapse|Adenosine signaling
0114|neurons|Cellular senescence
0065|bbb|Vascular signaling
0127|tau|Tau lowering • external association
0128||Investigational biologic • target undisclosed
0040|bbb|Blood pressure regulation
0032|synapse|Cannabinoid signaling
0042|immune|Microbiome and host signaling
0030|immune|Peptide immunotherapy
0010|mitochondria|Ketone metabolism"""
# Identity guards populated from the original snapshot.
IDENTITIES={'0082': ['MK-1167', 'Undisclosed', 'Target not publicly disclosed in baseline'], '0046': ['Aluminum hydroxide', 'Innate immunity', 'Immunomodulation using aluminum adjuvant'], '0062': ['Astragalus', 'Multi-target', 'Botanical formulation'], '0118': ['BCG vaccine', 'Innate immunity', 'BCG-mediated immunomodulation'], '0109': ['Cannabidiol', 'Cannabinoid receptors', 'Cannabinoid signaling modulation'], '0096': ['Edaravone', 'Free radicals', 'Reactive oxygen species scavenger'], '0043': ['Emestedastat (Xanamem)', '11β-HSD1', '11β-HSD1 inhibition reduces brain cortisol'], '0089': ['Exercised plasma', 'Circulating factors', 'Plasma transfer from trained donors'], '0002': ['Gonadorelin', 'GnRH / LH', 'Neuroendocrine pathway modulation'], '0183': ['HT-4253', 'LRRK2 / RAB10', 'LRRK2 inhibition to reduce pRAB10'], '0067': ['IGC-AD1', 'CB1', 'THC-based CB1 receptor agonism'], '0136': ['KS101', 'Klotho', 'Klotho-restoring metabolic agent'], '0077': ['LHP588', 'P. gingivalis gingipains', 'Gingipain protease inhibition'], '0115': ['Leuprolide', 'GnRH / LH', 'GnRH agonist reducing luteinizing hormone'], '0141': ['NPT 2042', 'NKCC1', 'NKCC1 chloride cotransporter modulation'], '0088': ['Polypill', 'Undisclosed', 'Combination; components not specified'], '0158': ['Probiotics', 'Gut microbiome', 'Microbiome-directed intervention'], '0152': ['Recombinant human serum albumin', 'Oxidative stress', 'Albumin-mediated antioxidant activity'], '0102': ['Sodium pentaborate pentahydrate', 'Multi-target', 'Broad stress-signaling modulation'], '0085': ['Tisolagiline', 'MAO-B', 'Monoamine oxidase inhibition'], '0057': ['Zervimesine (CT1812)', 'Sigma-2 / TMEM97', 'Sigma-2 complex modulator; oligomer toxicity'], '0084': ['2-HOBA', 'Oxidative stress', 'Scavenges reactive dicarbonyl species'], '0053': ['BMS-986368', 'FAAH / MAGL', 'Endocannabinoid metabolism inhibition'], '0045': ['Benfotiamine', 'Thiamine metabolism', 'Thiamine analog; neuronal energy metabolism'], '0073': ['CORT108297', 'Glucocorticoid receptor', 'Selective GR antagonist'], '0035': ['Caffeine', 'Adenosine', 'Adenosine receptor antagonism'], '0114': ['Dasatinib + quercetin', 'Senescence / kinases', 'Senolytic combination'], '0065': ['Fasudil', 'Rho kinase / blood flow', 'ROCK inhibition and vascular modulation'], '0127': ['LY3954068', 'Undisclosed', 'Biologic mechanism not disclosed'], '0128': ['LY4006895', 'Undisclosed', 'Biologic mechanism not disclosed'], '0040': ['Losartan + amlodipine', 'Angiotensin / calcium channel', 'ARB plus calcium channel blocker'], '0032': ['Nabilone', 'CB1 / CB2', 'Cannabinoid agonist for agitation'], '0042': ['Rifaximin', 'Gut microbiome', 'Gut microbiome modulation via antibiotic'], '0030': ['Tertomotide', 'Telomerase peptide', 'hTERT-based peptide immunotherapy'], '0010': ['Tricaprilin', 'Ketone metabolism', 'Caprylic triglyceride; ketosis support']}
QUESTIONS={
'amyloid':'How does active vaccination differ from passive targeting of plaque-associated amyloid?',
'tau':'Can lowering tau synthesis address a limitation of blocking aggregation? Biomarkers alone cannot answer this.',
'immune':'Does a specific microglial receptor offer more selective intervention than broad inflammation control?',
'apoe':'Changing isoform expression differs from indirectly modulating lipid biology. Can mouse findings translate to people?',
'synapse':'These two symptomatic treatments act on different transmitter systems. Neither trial establishes comparative superiority.',
'mitochondria':'Would changing NAD availability affect a different injury process than antioxidant protection? The mouse models differ.',
'proteostasis':'Can a change in a clearance marker demonstrate actual cargo degradation in humans?',
'insulin':'Would measuring delivered insulin exposure clarify whether central delivery changes clinical response?',
'bbb':'Does temporarily increasing permeability improve local antibody exposure enough to change clinical outcomes?',
'neurons':'Do delivery location and tissue distribution explain the gap between early observations and controlled testing?'}
def get(base,params):
    req=Request(base+'?'+urlencode(params),headers={'User-Agent':'NeuroDrugAtlas/2 contact@neurodrugatlas.com'})
    with urlopen(req,timeout=12) as f:return json.load(f)
def norm(s):return re.sub('[^a-z0-9]','',s.lower())
def enrich(d,site=None):
    paths={p['key']:p for p in d['paths']}
    index={x['id']:x for x in d['programs']}
    for line in MAP.splitlines():
        num,k,label=line.split('|')
        x=index.get('AD-'+num)
        if not x or [x['asset'],x['target'],x['moa']]!=IDENTITIES[num]:continue
        x['classification']=label
        if k:x['groups'].setdefault(k,'classification')
        if num=="0082":x["support"]="https://www.merck.com/news/merck-showcases-data-for-alzheimers-disease-candidates-mk-2214-and-mk-1167-at-ctad-2025/"
        if num=='0127':x['support']='https://www.alzheimers.org.uk/find-a-clinical-trial/study-ly3954068-early-symptomatic-alzheimers-disease'
    for x in index.values():
        x.setdefault('classification',x['target'] or 'Unresolved')
    for key,p in paths.items():
        a,b=p['history'][0],p['history'][-1]
        d['cases'].append(dict(id='Design-'+key,design=True,pathway=p['name'],groups=[key],earlier=a[1],alternative=b[1],
            observation=str(a[0])+' · '+a[4]+' — '+a[5],difference=str(b[0])+' · '+b[4]+' — '+b[5],
            hypothesis=QUESTIONS[key],risk='Selected reports may differ in model, population and endpoint. No direct ranking or causal link is implied.',old=a[6],new=b[6],open=False))
    # Only attach literature to an explicitly mapped intervention, never infer a target from a search hit.
    lookup={}
    for p in paths.values():
        for r in p['history']:
            if len(r[1].split())==1 and len(r[1])>=4:lookup[r[1].lower()]=(p,r)
    found={k:[] for k in paths}
    status=[]
    def add(k,year,name,kind,note,url,node=None,mode=None):
        if not str(year).isdigit() or not 1900<=int(year)<=datetime.date.today().year:return
        if any(t[6].rstrip('/')==url.rstrip('/') for t in paths[k]['history']+found[k]):return
        found[k].append([int(year),name,mode or 'Registry',node,kind,note,url])
    online=site is not None and os.getenv('ATLAS_OFFLINE')!='1'
    if online:
        try:
            query='SRC:MED AND TITLE_ABS:alzheimer* AND ('+' OR '.join('TITLE:"'+s+'"' for s in lookup)+') NOT PUB_TYPE:"Review"'
            js=get('https://www.ebi.ac.uk/europepmc/webservices/rest/search',dict(query=query,format='json',pageSize=500))
            for item in js['resultList']['result']:
                title=item.get('title','')
                if not str(item.get('pmid','')).isdigit() or re.search('retract|erratum|correction|review|meta-analysis',title,re.I):continue
                hits=[s for s in lookup if re.search(r'(?<!\w)'+re.escape(s)+r'(?!\w)',title,re.I)]
                if len(hits)!=1 or not re.search('alzheimer',title,re.I):continue
                p,r=lookup[hits[0]]
                if sum(t[1]==r[1] for t in found[p['key']])>=4:continue
                add(p['key'],item.get('pubYear'),r[1],'Auto · publication',title+' • Title match only. Step inherited from the indexed intervention. Study findings have not been assessed.','https://pubmed.ncbi.nlm.nih.gov/'+item['pmid']+'/',r[3],r[2])
            status.append('Europe PMC checked')
        except Exception as e:status.append('Europe PMC unavailable')
        byid={}
        for x in index.values():
            for u in x['studyLinks'] or []:
                m=re.search(r'NCT\d{8}',str(u))
                if m:byid.setdefault(m[0],[]).append(x)
        ids=sorted(byid)
        errors=0
        for start in range(0,len(ids),50):
            try:
                js=get('https://clinicaltrials.gov/api/v2/studies',{'filter.ids':','.join(ids[start:start+50]),'pageSize':50})
                for s in js['studies']:
                    a=s['protocolSection'];i=a['identificationModule'];n=i['nctId']
                    dt=a['statusModule'].get('resultsFirstPostDateStruct',{}).get('date','')
                    if not dt or 'alzheimer' not in str(a.get('conditionsModule')).lower():continue
                    names={norm(v['name']) for v in a.get('armsInterventionsModule',{}).get('interventions',[])}
                    for x in byid.get(n,[]):
                        if norm(x['asset'].split(' (')[0]) not in names:continue
                        for k in x['groups']:
                            add(k,dt[:4],x['asset'],'Auto · results posted',dt+' • '+i['briefTitle']+' • Posting does not establish efficacy.','https://clinicaltrials.gov/study/'+n)
                time.sleep(.35)
            except Exception:errors+=1
        status.append('Registry batches failed '+str(errors) if errors else ('Registry checked' if ids else 'No registry links'))
    else:status.append('Offline preview • live retrieval disabled')
    for k,p in paths.items():
        p['history']+=found[k]
    d['sync']=' · '.join(status)+' · '+str(sum(map(len,found.values())))+' automatic entries'
    if site:
        print('Atlas sources',d['sync'])
        (site/'data'/'evolution-audit.json').write_text(json.dumps(dict(updated=d['updated'],sync=d['sync'],events=found,classification=[{k:x[k] for k in ['id','asset','classification','groups']} for x in index.values()]),ensure_ascii=False))
