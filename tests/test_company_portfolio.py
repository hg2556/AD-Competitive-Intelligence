"""Non-AD discovery is explicitly separated from ownership and AD exposure."""
import json, os, shutil, subprocess, sys, unittest
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'equity'))
import build
class PortfolioTests(unittest.TestCase):
    def test_registry_metadata(self):
        row={'protocolSection':{'identificationModule':{'nctId':'NCT00000001','briefTitle':'Trial'},'sponsorCollaboratorsModule':{'leadSponsor':{'name':'Example'}},'conditionsModule':{'conditions':['Cancer']},'statusModule':{},'armsInterventionsModule':{'armGroups':[{'label':'A','type':'EXPERIMENTAL'},{'label':'B','type':'ACTIVE_COMPARATOR'}],'interventions':[{'name':'candidate','type':'DRUG','armGroupLabels':['A']},{'name':'reference','type':'DRUG','armGroupLabels':['B']}]}}}
        with patch.object(build,'fetch',return_value=json.dumps({'studies':[row]}).encode()) as f:
            result=build.trials('Example')
        self.assertEqual(result['rows']['NCT00000001'][9],['candidate','reference'])
        self.assertEqual(result['intervention_details']['NCT00000001'][0]['arms'],['EXPERIMENTAL'])
        self.assertEqual(result['intervention_details']['NCT00000001'][1]['arms'],['ACTIVE_COMPARATOR'])
        self.assertIn('InterventionArmGroupLabel',f.call_args[0][1])
    @unittest.skipUnless(shutil.which('node'),'Node not installed')
    def test_discovery_boundaries(self):
        s=(ROOT/'equity/view.html').read_text()
        code=s[s.index('const portfolioAD='):s.index('function mountPortfolio')]
        js=r"""
const assert=require('node:assert/strict');
const row=(role,c,n,status='RECRUITING')=>[role,'Example','Trial',c,['PHASE2'],status,null,'2026-12-01',[],n];
const x={programs:[{name:'AD Drug'}],rows:{
 a:row('Lead',['Alzheimer Disease'],['AD Drug']),
 b:row('Lead',['Cancer'],['Candidate','Reference','Placebo','Device']),
 c:row('Lead',['Diabetes'],['candidate','Assessment']),
 d:row('Collaborator · Example',['Cancer'],['Other']),
 e:row('Lead',['Dementia'],['Unknown']),
 f:row('Lead',['Alzheimer Disease','Cancer'],['Combo']),
 g:row('Lead',[],['Unknown']),
 h:row('Atlas · Lead',['Cancer'],['Excluded'])
},intervention_details:{b:[{name:'Candidate',type:'DRUG',arms:['EXPERIMENTAL']},{name:'Reference',type:'DRUG',arms:['ACTIVE_COMPARATOR']},{name:'Placebo',type:'DRUG',arms:['EXPERIMENTAL']},{name:'Device',type:'DEVICE',arms:['EXPERIMENTAL']}]}};
const p=portfolioData(x);
assert.equal(p.lead,6);assert.equal(p.typed,1);
assert.deepEqual(p.totals,{'AD-related':1,'Mixed / AD-related':1,'Other indications':2,'Unclassified':2});
assert.deepEqual(p.groups.map(g=>g.name),['Candidate','Combo']);
assert.equal(p.groups[0].trials.size,2);assert.equal(p.groups[0].typed,true);assert.equal(p.groups[1].typed,false);
assert.equal(portfolioData({}).lead,0);
"""
        p=subprocess.run(['node','-'],input=code+js,text=True,capture_output=True)
        self.assertEqual(p.returncode,0,p.stderr)
if __name__=='__main__':unittest.main()
