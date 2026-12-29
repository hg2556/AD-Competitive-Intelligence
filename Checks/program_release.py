"""Verify the rendered drug record contract; no network, no data writes."""
import json,re
from pathlib import Path
from xml.etree import ElementTree as ET
P=Path('site')
def load(name):return json.loads((P/'data'/name).read_text())
def check(ok,msg):
    if not ok:raise ValueError(msg)
def main():
    master=load('master.json'); science=load('scientific-adjudication.json'); catalog=load('catalog.json'); home=load('home.json')
    drugs={r['id']:r for r in master['science']}
    records={r['path']:r for r in catalog if r['group']=='drugs'}
    check(len(drugs)==len(master['science'])==len(records),'Duplicate or omitted drug page')
    check(len(drugs)>=197,'Historical data omitted')
    check(science['summary']['baseline_cohort']>=142,'Historical cohort lost')
    check(science['summary']['new_expert_approvals']==0,'Autonomous expert grant')
    sitemap={e.text for e in ET.parse(P/'sitemap.xml').getroot().iter() if e.tag.endswith('}loc')}
    approved=home['approved_treatment_types']
    check(sum(approved.values())>=10,'Documented approval categories missing')
    check('Kisunla' in drugs['AD-0014']['aliases'],'Brand alias missing')
    check('Kisunla' in records['drugs/AD-0014/']['tags'],'Catalog alias missing')
    check('stopped' in drugs['AD-0075']['stage'].lower(),'Posdinemab stage regression')
    for pid in drugs:
        path='drugs/'+pid+'/'
        page=(P/path/'index.html').read_text()
        idx=records[path]['indexed']
        check(('https://neurodrugatlas.com/'+path in sitemap)==idx,'Sitemap disagreement: '+pid)
        check(('name="robots" content="index,follow"' in page)==idx,'Robots disagreement: '+pid)
        check('What changed after failure?' in page,'Missing FITE route: '+pid)
    check(not (P/'data/program_correction_history.json').exists(),'Internal journal published')
    check(science['summary']['proposed_machine_reviewed']>=18,'FITE coverage fell')
    print('Drug record release:',len(drugs),'catalog pages;',sum(x['indexed'] for x in records.values()),'index-eligible;',approved)
if __name__=='__main__':main()
