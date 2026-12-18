"""Extract arm denominators and selected AD clinical outcomes during the registry refresh."""
import re
def summary(study):
    result=study.get('resultsSection') or {}
    if not result:return
    measures=[]
    for x in result.get('outcomeMeasuresModule',{}).get('outcomeMeasures',[]):
        title=x.get('title','')
        if not re.search(r'cdr.?sb|dementia rating|adas.?cog|cognitive subscale|iadrs|integrated alzheimer|mmse|mini.mental|adcs.?adl|activities of daily living|amyloid pet|tau pet',title,re.I):continue
        measures.append(dict(title=title,groups=[{'id':g.get('id'),'title':g.get('title')} for g in x.get('groups',[])],time=x.get('timeFrame'),unit=x.get('unitOfMeasure'),analyses=[{k:a.get(k) for k in ['groupIds','ciNumSides','ciPctValue','ciLowerLimit','ciUpperLimit','paramValue','paramType','pValue']} for a in x.get('analyses',[]) if a.get('ciLowerLimit') is not None]))
    ae=result.get('adverseEventsModule',{})
    return dict(measures=measures,timeFrame=ae.get('timeFrame'),eventGroups=[{k:g.get(k) for k in ['title','seriousNumAffected','seriousNumAtRisk','deathsNumAffected','deathsNumAtRisk']} for g in ae.get('eventGroups',[])])
