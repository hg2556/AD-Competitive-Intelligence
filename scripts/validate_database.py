#!/usr/bin/env python3
"""Structural and semantic publication gate. No network calls or scientific adjudication."""
from ad_common import DATA, ROOT, drugs, sheet, write
from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime
from collections import Counter
import json, math, re

NOW = datetime.now(timezone.utc)

def dateval(x):
    try:
        try: d = datetime.fromisoformat(str(x).replace('Z','+00:00'))
        except ValueError: d = parsedate_to_datetime(str(x))
        return d.replace(tzinfo=timezone.utc) if d.tzinfo is None else d.astimezone(timezone.utc)
    except (ValueError, TypeError, OverflowError): return None

def validate():
    errors, warnings, issues, health, metrics = [], [], [], {}, {}
    def issue(level, code, source, message):
        (errors if level=='error' else warnings).append(f'{source}: {message}')
        issues.append(dict(severity=level, code=code, source=source, message=message))
    def err(c,s,m): issue('error',c,s,m)
    def warn(c,s,m): issue('warning',c,s,m)
    def load(name, required=True, key='records', ids=None, nonempty=False):
        try:
            obj=json.loads((DATA/name).read_text(),parse_constant=lambda x: (_ for _ in ()).throw(ValueError('Invalid number '+x)))
            rows=obj[key]
            if not isinstance(rows,list) or not all(isinstance(r,dict) for r in rows): raise ValueError('Invalid '+key+' collection')
            stamp=obj.get('last_updated') or obj.get('last_checked')
            health[name]=dict(status='available',count=len(rows),source_date=stamp)
            d=dateval(stamp)
            if not d or d>NOW+timedelta(minutes=10) or NOW-d>timedelta(days=3): warn('source_freshness',name,'Missing, future or older-than-3-day processing timestamp')
            if nonempty and not rows: err('empty_required',name,'Required collection is empty')
            if ids:
                keys=[r.get(ids) for r in rows]
                if any(not isinstance(k,str) or not k.strip() for k in keys) or len(set(str(k) for k in keys))!=len(keys): err('invalid_ids',name,'Missing or duplicate '+ids)
            return obj,rows
        except Exception as e:
            health[name]=dict(status='unavailable',error=str(e))
            (err if required else warn)('source_unavailable',name,str(e)); return {},[]
    try:
        p=drugs(); curated=[x.get('Program ID') for x in p]; ids=set(curated)
        if not p or None in ids or '' in ids or len(ids)!=len(p): err('curated_ids','index.html','Empty or duplicate program IDs')
        missing=[x.get('Program ID') for x in p if any(not x.get(k) for k in ('Candidate / asset','Developer / company','Latest documented stage','Stage evidence URL'))]
        if missing: warn('curated_evidence','index.html',f'{len(missing)} programs lack identity, stage or evidence URL')
    except Exception as e: err('curated_parse','index.html',str(e)); ids=set(); p=[]
    for f in DATA.glob('*.json'):
        if f.name=='validation_report.json': continue
        try: json.loads(f.read_text(),parse_constant=lambda x: (_ for _ in ()).throw(ValueError('Invalid number '+x)))
        except Exception as e: err('invalid_json',f.name,str(e))
    _, trials=load('clinical_trials.json',key='trials',ids='nct_id',nonempty=True)
    for f in ('normalized_entities.json','pipeline_update_queue.json'):
        _,rows=load(f,ids='id',nonempty=True)
        if {r.get('id') for r in rows}!=ids: err('program_coverage',f,'Program IDs differ from curated pipeline')
        if f.startswith('pipeline'):
            missing=sum(not r.get('curated_source') for r in rows)
            pending=sum(not r.get('proposed_stage') and not r.get('proposed_status') for r in rows)
            metrics['pipeline_without_proposals']=pending
            if missing: warn('stage_evidence',f,f'{missing} records lack curated evidence URL')
    graph,nodes=load('target_network.json',ids='id',nonempty=True)
    nodeids={r.get('id') for r in nodes}
    edges=graph.get('edges',[])
    if not isinstance(edges,list) or any(not isinstance(e,dict) or e.get('source') not in nodeids or e.get('target') not in nodeids for e in edges): err('dangling_edges','target_network.json','Invalid edge or missing endpoint')
    _,clinical=load('standardized_clinical_results.json',ids='id')
    if not clinical: warn('no_results','standardized_clinical_results.json','No standardized results; investigate coverage')
    fite,auto=load('fite_intelligence.json',ids='id')
    cp=fite.get('curated_profiles',[])
    if not isinstance(cp,list) or any(not isinstance(x,dict) for x in cp): err('fite_schema','fite_intelligence.json','Invalid curated_profiles'); cp=[]
    expected_curated={x.get('comparison_id') for x in cp}
    try:
        baseline={x['Comparison ID'] for x in sheet('MOA Failure Comparisons')}
        if expected_curated!=baseline: err('fite_curated_coverage','fite_intelligence.json','Curated comparison IDs differ from embedded baseline')
    except Exception as e: err('fite_baseline','index.html',str(e))
    if None in expected_curated or len(expected_curated)!=len(cp): err('fite_ids','fite_intelligence.json','Missing or duplicate curated comparison IDs')
    for field, count in [('curated_count',len(cp)),('total_records',len(auto))]:
        if fite.get(field)!=count: err('fite_count','fite_intelligence.json',field+' disagrees with collection')
    moa, packets=load('moa_analysis_queue.json',ids='id')
    expected={'curated:'+str(x) for x in expected_curated}|{x.get('id') for x in auto}
    if {r.get('id') for r in packets}!=expected: err('moa_coverage','moa_analysis_queue.json','Review packet IDs do not match curated and automated FITE inputs')
    for field,count in [('curated_count',len(cp)),('automated_count',len(auto))]:
        if moa.get(field)!=count: err('moa_count','moa_analysis_queue.json',field+' disagrees with FITE input')
    if any(r.get('origin')=='Automated screening' and r.get('evidence_grade') is not None and not r.get('human_review') for r in packets): err('unreviewed_grade','moa_analysis_queue.json','Automated packet assigned evidence grade without attached review')
    if not auto: warn('no_auto_fite','fite_intelligence.json','No automated leads; not evidence of no therapeutic failures')
    metrics.update(curated_fite=len(cp),automated_fite=len(auto),moa_packets=len(packets))
    try:
        cfg=json.loads((ROOT/'config/company_sources.json').read_text())
        if not isinstance(cfg,list) or not all(isinstance(c,dict) and c.get('company') for c in cfg): raise ValueError('Expected list of named companies')
        if (DATA/'source_directory.json').exists():
            _,cfg=load('source_directory.json',ids='company',nonempty=True)
            report,coverage_rows=load('source_coverage.json',ids='company',nonempty=True)
            _,review_rows=load('source_review_queue.json',ids='company')
            expected={c['company'] for c in cfg}
            if report.get('offline') or expected!={x['company'] for x in coverage_rows if x.get('collector_entry')} or {x['company'] for x in review_rows}!={x['company'] for x in coverage_rows if x.get('issues')}:
                err('source_directory_mismatch','source_coverage.json','Offline report or inconsistent source coverage')
            metrics['coverage_summary']=report.get('metrics',{})
        names=[c['company'] for c in cfg]; canon=[c.get('canonical_company') or c['company'] for c in cfg]
        if len(set(names))!=len(names): err('duplicate_config','company_sources.json','Duplicate exact company entries')
        missing=sum(not c.get('pipeline_url') for c in cfg); no_news=sum(not (c.get('rss') or c.get('source_page') or c.get('pipeline_url') or c.get('news_sources')) for c in cfg)
        metrics.update(company_entries=len(cfg),canonical_names=len(set(canon)),missing_pipeline_urls=missing,unconfigured_news_sources=no_news)
        if missing: warn('pipeline_coverage','company_sources.json',f'{missing}/{len(cfg)} entries lack pipeline URLs')
        if no_news: warn('news_coverage','company_sources.json',f'{no_news}/{len(cfg)} entries lack any configured collection source')
        if len(set(canon))<len(canon): warn('aliases','company_sources.json','Aliases retained; count canonical names separately')
    except Exception as e: err('company_config','company_sources.json',str(e)); names=[]
    universe,orgs=load('company_universe.json')
    if orgs:
        counts=Counter(r.get('classification') for r in orgs)
        if None in counts: warn('classification_missing','company_universe.json',f'{counts[None]} organizations lack classification')
        elif universe.get('classification_counts')!=dict(counts): err('classification_counts','company_universe.json','Classification summary differs from records')
        metrics['organizations']=len(orgs)
    news,articles=load('company_news.json',key='articles',ids='id')
    if 'total_articles' in news and news['total_articles']!=len(articles): err('article_count','company_news.json','Article total mismatch')
    statuses=news.get('source_status',[])
    if isinstance(statuses,list):
        success=sum(isinstance(r,dict) and r.get('status')=='Success' for r in statuses)
        metrics['successful_news_sources']=success
        if not success: warn('news_no_success','company_news.json','No successful source retrieval reported')
        if len(statuses)>success: warn('news_partial','company_news.json',f'{len(statuses)-success}/{len(statuses)} entries without confirmed successful retrieval')
        if names and len(statuses)!=len(names): warn('news_config_mismatch','company_news.json','Source status count differs from configured entries')
    else: warn('news_status_schema','company_news.json','Source status not a list')
    if not articles: warn('news_empty','company_news.json','No retained announcements; check retrieval and filters')
    unknown_dates=sum(not dateval(r.get('published')) for r in articles)
    future=sum(bool(dateval(r.get('published')) and dateval(r.get('published'))>NOW+timedelta(days=1)) for r in articles)
    if unknown_dates: warn('news_dates','company_news.json',f'{unknown_dates} announcements lack parseable publication dates')
    if future: warn('future_news','company_news.json',f'{future} announcements have future publication dates')
    _,mon=load('company_pipeline_monitor.json',ids='id')
    failed=sum('fail' in str(r.get('status','')).lower() for r in mon)
    checked=sum(str(r.get('status','')).startswith(('Page checked','Official site checked')) for r in mon)
    metrics.update(pipeline_sources_checked=checked,pipeline_fetch_failures=failed)
    if failed or not checked: warn('pipeline_retrieval','company_pipeline_monitor.json',f'{checked} pages checked; {failed} failures')
    if names and len(mon)!=len(names): warn('pipeline_config_mismatch','company_pipeline_monitor.json','Monitor count differs from configured entries')
    _,finance=load('company_financials.json',required=False,ids='id')
    stale=0; mismatched=0; invalid=0
    for r in finance:
        facts=r.get('reported_facts',{}); anchor=r.get('latest_report') or {}; end=anchor.get('end')
        if not isinstance(facts,dict): err('finance_schema','company_financials.json','reported_facts must be an object'); continue
        for k,v in facts.items():
            if not isinstance(v,dict): invalid+=1; continue
            d=dateval(v.get('end')); value=v.get('val'); start=dateval(v.get('start')); filed=dateval(v.get('filed'))
            if not d or d>NOW+timedelta(days=1) or not isinstance(value,(int,float)) or isinstance(value,bool) or not math.isfinite(value) or (start and start>d) or (filed and filed<d): invalid+=1
            elif (NOW.date()-d.date()).days>180:
                stale+=1
                print('Stale financial fact:',r.get('company'),k,v.get('end'))
            if end and v.get('end')!=end:
                mismatched+=1
                print('Period mismatch:',r.get('company'),k,v.get('end'),'expected',end)
        if facts and not end: warn('finance_anchor','company_financials.json',str(r.get('company'))+' lacks latest report anchor')
        if r.get('source_status') in ('fetch_failed','not_revalidated') and facts: err('finance_failed_current','company_financials.json','Unvalidated retrieval or issuer exposes current facts')
    if invalid: err('finance_invalid','company_financials.json',f'{invalid} invalid current financial facts')
    if stale or mismatched: err('finance_period','company_financials.json',f'{stale} stale and {mismatched} period-mismatched current facts; correct or withhold them')
    if not finance: warn('finance_empty','company_financials.json','No financial coverage')
    metrics.update(financial_issuers=len(finance),stale_financial_facts=stale,mismatched_financial_facts=mismatched,withheld_financial_facts=sum(len(r.get('withheld_financial_facts',[])) for r in finance))
    _,hist=load('pipeline_history.json')
    if not ids.issubset({r.get('id') for r in hist}): err('history_coverage','pipeline_history.json','Missing baseline program history')
    unified,unified_rows=load('unified_intelligence.json',ids='id')
    unified_ids={r.get('id') for r in unified_rows}
    cases=unified.get('cases',[])
    if not isinstance(cases,list) or any(not isinstance(c,dict) or c.get('program_id') not in ids or not set(c.get('evidence_ids',[]))<=unified_ids for c in cases):
        err('unified_case_links','unified_intelligence.json','Invalid case or evidence link')
    if any(not set(r.get('possible_program_ids',[]))<=ids or len(r.get('possible_program_ids',[]))>1 or not r.get('source') for r in unified_rows):
        err('unified_attribution','unified_intelligence.json','Invalid candidate attribution or source')
    missing_sources=[k for k,v in unified.get('source_health',{}).items() if k!='unified_intelligence.json' and v.get('status')!='available']
    if missing_sources:warn('unified_source_gaps','unified_intelligence.json',', '.join(missing_sources))
    failed_feeds=[r.get('publisher','Unknown') for r in unified.get('feed_health',[]) if r.get('status')!='available']
    if failed_feeds:warn('unified_feed_gaps','unified_intelligence.json',', '.join(failed_feeds))
    metrics['unified_leads']=len(unified_rows)
    metrics['unified_cases']=len(cases) if isinstance(cases,list) else 0
    digest,events=load('weekly_digest.json',ids='id')
    cutoff=dateval(digest.get('window_start')) or NOW-timedelta(days=7)
    historical=0; uncertain=0
    for r in events:
        detail=r.get('detail') or {}; detail=detail if isinstance(detail,dict) else {}
        if r.get('category')=='Deal lead':
            event=dateval(detail.get('event_date') or detail.get('announcement_date'))
            if not event: uncertain+=1
            elif event<cutoff: historical+=1
    if historical or uncertain: warn('digest_event_dates','weekly_digest.json',f'{historical} historical and {uncertain} undated deal leads; detection date is not transaction date')
    for f in ('integrated_intelligence.json','clinical_results.json','deal_intelligence.json'):
        # These use different schemas; require an object without imposing a guessed record key.
        try:
            obj=json.loads((DATA/f).read_text());
            if not isinstance(obj,dict): raise ValueError('Expected JSON object')
            health[f]=dict(status='available',source_date=obj.get('last_updated') or obj.get('last_checked'))
        except Exception as e: err('mandatory_database',f,str(e))
    write('validation_report.json',[],errors=errors,warnings=warnings,passed=not errors,source_health=health,issues=issues,metrics=metrics,note='Structural and selected semantic checks only; warnings indicate coverage or review gaps, not scientific conclusions.')
    print(f'Validation: {len(errors)} errors, {len(warnings)} warnings')
    for r in issues: print(f"{r['severity'].upper()} [{r['code']}] {r['source']}: {r['message']}")
    return not errors

if __name__=='__main__':
    raise SystemExit(0 if validate() else 1)
