"""Rolling weekly intelligence: source dates are not transaction dates.
Uses existing ad_common.py; no additional dependencies.
"""
from ad_common import read, write, uid, HEALTH
from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime


def parse(value):
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        try:
            d = datetime.fromisoformat(value.strip().replace('Z', '+00:00'))
        except ValueError:
            d = parsedate_to_datetime(value)
        return (d if d.tzinfo else d.replace(tzinfo=timezone.utc)).astimezone(timezone.utc)
    except (ValueError, TypeError, OverflowError):
        return None


def build(now=None):
    now = now or datetime.now(timezone.utc)
    cutoff = now - timedelta(days=7)
    HEALTH.clear()
    previous = read('weekly_digest.json')
    # Persist first observation for sources without a detection timestamp, even after they leave the window.
    from ad_common import DATA
    import json
    old = json.loads((DATA/'weekly_digest.json').read_text()) if (DATA/'weekly_digest.json').exists() else {}
    ledger = old.get('first_seen_ledger', {})
    if not isinstance(ledger, dict):
        raise ValueError('Invalid digest detection ledger')
    rows = []
    seen = set()
    def recent(d):
        return d is not None and cutoff <= d <= now
    for file,key,kind in [('company_news.json','articles','Company announcement'),('deal_intelligence.json','records','Deal lead'),('pipeline_history.json','records','Curated change'),('alerts.json','records','Screened alert')]:
        for x in read(file,key):
            if kind == 'Curated change' and x.get('event') == 'Baseline observed':
                continue
            title = x.get('title') or x.get('candidate') or 'Untitled screening lead'
            ident = uid(file, x.get('id') or x.get('source') or title, x.get('recorded_at') if kind == 'Curated change' else '')
            if ident in seen:
                continue
            seen.add(ident)
            source_type = str(x.get('source_type') or '').lower()
            event = parse(x.get('event_date') or x.get('announcement_date')) if kind == 'Deal lead' else None
            publication = parse(x.get('published') or (x.get('date') if kind in ('Deal lead','Screened alert') else None))
            if kind == 'Company announcement' and str(x.get('date_status','')).lower() in ('unknown','modification','sitemap modification'):
                publication = None
            detected = parse(x.get('recorded_at') if kind == 'Curated change' else x.get('first_detected'))
            if not detected:
                detected = parse(ledger.get(ident)) or now
            ledger[ident] = detected.isoformat()
            # Dates on SEC filings and screened alerts are source dates, not dates of underlying events.
            if kind == 'Curated change':
                bucket = 'Observed curated record change'
                basis = 'Record observation date; not necessarily development event date'
                display = detected
                include = recent(detected)
            elif kind == 'Deal lead' and event:
                bucket = 'Recent dated deal lead' if recent(event) else ('Future-dated lead — review' if event > now else 'Newly discovered historical deal lead')
                basis = 'Explicit event or announcement date supplied; transaction remains unverified'
                display = event if recent(event) else detected
                include = recent(event) or recent(detected)
            elif kind == 'Deal lead':
                bucket = 'Undated transaction lead'
                basis = 'SEC filing or announcement publication date is not transaction occurrence date'
                display = detected
                include = recent(detected)
            elif publication and recent(publication):
                bucket = 'Recent publication' if kind == 'Company announcement' else 'Recent source alert'
                basis = 'Source publication date; underlying event not independently verified'
                display = publication
                include = True
            else:
                bucket = 'Newly discovered historical source' if publication and publication < cutoff else ('Future-dated source — review' if publication and publication > now else 'Undated source lead')
                basis = 'Detection date only; not a recent event'
                display = detected
                include = recent(detected)
            if not include:
                continue
            rows.append(dict(id=ident,category=kind,date=display.isoformat(),title=f'[{bucket}] {title}',source=x.get('source'),review_status=x.get('review_status','Review required'),detail=x,classification=bucket,date_basis=basis,event_date=event.isoformat() if event else None,publication_date=publication.isoformat() if publication else None,first_detected=detected.isoformat(),source_type=source_type))
    # Prefer material screened alert over a duplicate announcement/article URL in the digest.
    alert_urls={r['source'] for r in rows if r.get('source') and r['category']=='Screened alert' and r['detail'].get('unified_event_ids')}
    rows=[r for r in rows if not (r['category']=='Company announcement' and r.get('source') in alert_urls) and not (r['detail'].get('related_primary_source') in alert_urls)]
    rows.sort(key=lambda r:(r['date'],r['id']),reverse=True)
    counts={}
    for r in rows:
        counts[r['classification']]=counts.get(r['classification'],0)+1
    write('weekly_digest.json',rows,source_health=HEALTH,window_start=cutoff.isoformat(),window_end=now.isoformat(),classification_counts=counts,first_seen_ledger=ledger,note='Rolling seven days. Publication, explicit event and detection dates are distinct. Deal leads remain unverified; missing transaction dates never inferred from SEC filing dates. No notification delivery.')
    print(f'Weekly digest: {len(rows)} records; {counts}')
    return rows

if __name__ == '__main__':
    build()
