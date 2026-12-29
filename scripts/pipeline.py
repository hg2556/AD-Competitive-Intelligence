"""Run the Atlas automation as six services from one manifest.

    python scripts/pipeline.py plan                 choose a mode and print the plan
    python scripts/pipeline.py ingestion            run one service (see SERVICES)
    python scripts/pipeline.py check                offline build used by pull requests
    python scripts/pipeline.py alert                fail when a source has stayed stale

Modes
    full     collect from every source (daily schedule and manual runs)
    rebuild  reuse data that is still fresh; collect only what is stale, failed or changed
    offline  no collection at all

A collection step that fails cannot damage the database: data/ and index.html are
restored to the state before the step, the failure is recorded, and the previous
snapshot stays in use until the next successful run. Builders and checks are
critical: if one fails, nothing is committed or published.
"""
from datetime import datetime, timezone
from pathlib import Path
import argparse, hashlib, json, os, shutil, subprocess, sys, tempfile, time

ROOT = Path(os.getenv('AD_ROOT', Path(__file__).resolve().parents[1]))
HEALTH = 'data/pipeline_health.json'
FRESH_HOURS = 20
SOURCE_HOURS = {'source discovery':48, 'announcements':20, 'company pages':48, 'source coverage':48, 'fda':48, 'finance':48, 'discovery':48}
OUTPUTS = {'trials': ('clinical_trials','trials'), 'pubmed': ('pubmed','articles'), 'fda': ('fda','records'), 'sec': ('sec_filings','filings'), 'finance': ('company_financials','records'), 'deals': ('deal_intelligence','records'), 'filing evidence': ('filing_evidence','records'), 'discovery': ('preclinical_discovery','records'), 'source discovery': ('source_directory','records')}
ALERT_DAYS = 3
MINIMUM_YIELD = 0.5
SERVICES = {
    'ingestion': 'Data ingestion',
    'entities': 'Entity resolution',
    'verification': 'Evidence verification',
    'intelligence': 'Intelligence generation',
    'quality': 'Quality control',
    'publication': 'Publication',
}


def step(service, name, command, critical=True, timeout=600, retries=0, inputs=(), group=None):
    return dict(service=service, name=name, command=command.split(), critical=critical,
                timeout=timeout, retries=retries, inputs=list(inputs), group=group)


def collect(name, command, timeout=600, inputs=(), group=None):
    return step('ingestion', name, command, critical=False, timeout=timeout, retries=1,
                inputs=inputs, group=group)


SOURCES = ['config/company_sources.json', 'config/unified_sources.json', 'config/news_backups.json',
           'config/source_discovery.json', 'config/source_recovery.json']
# Execution order. A step may only read files written by the steps above it.
STEPS = [
    collect('trials', 'scripts/update_clinical_trials.py', 900),
    collect('discovery', 'scripts/discover_companies.py', 600, ['config/company_classification_reviews.json']),
    collect('pubmed', 'scripts/update_pubmed.py'),
    collect('FITE full-text evidence', 'scripts/fite_evidence.py', 480, ['config/therapy_comparisons.json']),
    collect('fda', 'scripts/update_fda.py'),
    collect('sec', 'scripts/update_sec.py', 900),
    collect('source discovery', 'scripts/source_coverage.py prepare', 900, SOURCES, 'sources'),
    collect('announcements', 'scripts/update_companies.py', 1500, SOURCES, 'sources'),
    collect('company pages', 'scripts/update_company_pipelines.py', 900, SOURCES, 'sources'),
    collect('source coverage', 'scripts/source_coverage.py report', 300, SOURCES, 'sources'),
    collect('deals', 'scripts/update_deals.py', 900),
    collect('finance', 'scripts/update_financials.py', 1500, ['config/financial_overrides.json']),
    collect('filing evidence', 'scripts/filing_news.py', 600),
    collect('secondary feeds', 'scripts/master_sources.py', 600),

    step('entities', 'financial freshness', 'scripts/update_financials.py --recover', timeout=400),
    step('entities', 'publication date recovery', 'scripts/update_companies.py --repair-dates'),
    step('entities', 'program records', 'scripts/curate_programs.py'),
    step('entities', 'cross-source records', 'scripts/build_unified_intelligence.py'),
    step('entities', 'normalized entities', 'scripts/normalize_entities.py'),

    step('verification', 'program review queue', 'scripts/revalidate_pipeline.py'),
    step('verification', 'registry reconciliation', 'scripts/evidence_review.py', timeout=1200),

    step('intelligence', 'events', 'scripts/classify_intelligence.py', critical=False),
    step('intelligence', 'scientific signals', 'scripts/build_intelligence.py'),
    step('intelligence', 'therapeutic evolution', 'scripts/build_fite.py'),
    step('intelligence', 'drug and trial profiles', 'scripts/build_integrated.py', timeout=1200),
    step('intelligence', 'clinical results', 'scripts/extract_clinical_results.py'),
    step('intelligence', 'mechanism review packets', 'scripts/analyze_moa.py'),
    step('intelligence', 'target network', 'scripts/build_target_network.py'),
    step('intelligence', 'pipeline history', 'scripts/build_history.py'),
    step('intelligence', 'weekly digest', 'scripts/build_weekly_digest.py'),
    step('intelligence', 'ownership and evidence history', 'scripts/continuity.py'),
    step('intelligence', 'company evidence', 'scripts/build_company_profiles.py'),

    step('quality', 'dataset validation', 'scripts/validate_database.py'),
    step('quality', 'coverage snapshot', 'scripts/build_platform.py'),
    step('quality', 'public dataset', 'scripts/master_build.py'),
    step('quality', 'unified database', 'scripts/unified_db.py'),
    step('quality', 'drug record gaps', 'scripts/curate_programs.py --gaps', critical=False),
    step('quality', 'review desk', 'scripts/review_center.py build'),

    step('publication', 'website', 'scripts/launch.py', timeout=1500),
    step('publication', 'installed files', 'scripts/master_check.py --built'),
    step('publication', 'release contents', 'scripts/check_release.py'),
    step('publication', 'links and evidence', 'scripts/check_site.py'),
]
# The checks a pull request can run without collecting anything.
OFFLINE = ['dataset validation', 'coverage snapshot', 'public dataset', 'unified database', 'drug record gaps', 'review desk']


def output_count(name):
    if name not in OUTPUTS:
        return None
    filename, key = OUTPUTS[name]
    try:
        value = json.loads((ROOT / ('data/' + filename + '.json')).read_text())[key]
        return len(value) if isinstance(value, list) else -1
    except (OSError, ValueError, KeyError, TypeError):
        return -1


def answered(name):
    """How many company sources returned something, for the steps that visit many websites."""
    try:
        if name == 'announcements':
            return sum(bool(s.get('items_retrieved')) for s in json.loads((ROOT / 'data/company_news.json').read_text())['source_status'])
        if name == 'company pages':
            rows = json.loads((ROOT / 'data/company_pipeline_monitor.json').read_text())['records']
            return sum(r['status'].startswith(('Page checked', 'Official site checked')) for r in rows)
        if name == 'secondary feeds':
            # A different set of companies each day, so only a complete failure is comparable.
            return int(any(x['status'].startswith('Checked') for x in json.loads((ROOT / 'data/master_feeds.json').read_text())['health']))
    except (OSError, ValueError, KeyError):
        pass
    return None


def now():
    return datetime.now(timezone.utc)


def load():
    try:
        return json.loads((ROOT / HEALTH).read_text())
    except (OSError, ValueError):
        return dict(steps={}, runs=[])


def save(state):
    path = ROOT / HEALTH
    path.parent.mkdir(exist_ok=True)
    temporary = path.with_suffix('.tmp')
    temporary.write_text(json.dumps(state, indent=1, ensure_ascii=False) + '\n')
    temporary.replace(path)


def fingerprint(item):
    """Changes when the step's code or settings change, so an edit triggers a new collection."""
    digest = hashlib.sha256()
    for name in [item['command'][0], *item['inputs']]:
        path = ROOT / name
        digest.update(name.encode())
        digest.update(path.read_bytes() if path.exists() else b'missing')
    return digest.hexdigest()[:16]


def hours_since(stamp):
    try:
        return (now() - datetime.fromisoformat(stamp)).total_seconds() / 3600
    except (TypeError, ValueError):
        return float('inf')


def due(item, state):
    """Why a collection step must run in rebuild mode, or None to reuse its data."""
    past = state['steps'].get(item['name'], {})
    if past.get('status') == 'failed':
        return 'previous attempt failed'
    hours = SOURCE_HOURS.get(item['name'], FRESH_HOURS)
    if hours_since(past.get('last_success')) > hours:
        return 'data older than %s hours' % hours
    if past.get('fingerprint') != fingerprint(item):
        return 'collector or settings changed'


def plan(mode, state):
    reasons = {}
    for item in STEPS:
        if item['service'] != 'ingestion' or mode == 'full':
            reasons[item['name']] = 'scheduled'
        else:
            reasons[item['name']] = None if mode == 'offline' else due(item, state)
    for item in STEPS:
        # Steps that share one collection snapshot run together or not at all.
        if item['group'] and not reasons[item['name']]:
            peers = [reasons[x['name']] for x in STEPS if x['group'] == item['group']]
            reasons[item['name']] = next(filter(None, peers), None)
    return reasons


def choose_mode():
    if os.getenv('AD_MODE'):
        return os.environ['AD_MODE']
    return 'rebuild' if os.getenv('GITHUB_EVENT_NAME') in ('push', 'issues', 'schedule') else 'full'


def snapshot():
    folder = Path(tempfile.mkdtemp(prefix='atlas-'))
    shutil.copytree(ROOT / 'data', folder / 'data')
    shutil.copy2(ROOT / 'index.html', folder / 'index.html')
    return folder


def restore(folder):
    shutil.rmtree(ROOT / 'data')
    shutil.copytree(folder / 'data', ROOT / 'data')
    shutil.copy2(folder / 'index.html', ROOT / 'index.html')


def health_env(state):
    """Collector outcomes for the builders that report them."""
    return json.dumps({k: 'success' if v['status'] in ('ok', 'reused') else 'failure'
                       for k, v in state['steps'].items()})


def execute(item, state, backup=None):
    env = dict(os.environ, AD_STEP_HEALTH=health_env(state), PYTHONUNBUFFERED='1')
    if choose_mode() == 'offline' or os.getenv('GITHUB_EVENT_NAME') in ('push', 'issues') and choose_mode() != 'full':
        env.setdefault('AD_RESULTS_LIMIT', '0')
        env['ATLAS_COLLECT'] = 'no'
    if choose_mode() == 'offline':
        env.update(ATLAS_OFFLINE='1', LAB_OFFLINE='1')
    error = ''
    for attempt in range(1, item['retries'] + 2):
        started = time.monotonic()
        try:
            done = subprocess.run([sys.executable, *item['command']], cwd=ROOT, env=env,
                                  timeout=item['timeout'], stderr=subprocess.PIPE, text=True)
            if done.stderr:
                print(done.stderr, end='', file=sys.stderr)
            if done.returncode == 0:
                return attempt, ''
            lines = done.stderr.strip().splitlines()
            error = (lines[-1] if lines else 'Exit code %s' % done.returncode)[:300]
        except subprocess.TimeoutExpired:
            error = 'Stopped after %s seconds' % item['timeout']
        # A quick failure is usually a refused or dropped connection. A slow one is not worth repeating.
        if attempt <= item['retries'] and time.monotonic() - started < 240:
            if backup:
                restore(backup)
            print('Retrying', item['name'], 'after:', error)
            time.sleep(float(os.getenv('AD_RETRY_DELAY', '20')))
        else:
            break
    return attempt, error


def run_step(item, state):
    past = state['steps'].get(item['name'], {})
    backup = None if item['critical'] else snapshot()
    print('::group::%s · %s' % (SERVICES[item['service']], item['name']), flush=True)
    clock = time.monotonic()
    before = answered(item['name'])
    previous_count = output_count(item['name'])
    try:
        attempts, error = execute(item, state, backup)
        count = output_count(item['name'])
        if not error and count is not None and (count < 0 or (previous_count is not None and previous_count > 0 and count < previous_count * MINIMUM_YIELD)):
            error = 'Missing, invalid or unexpectedly depleted collection output'
        after = answered(item['name'])
        if not error and before and after is not None and after < before * MINIMUM_YIELD:
            # The script finished, but most websites did not answer. Treat it as an outage, not as news.
            error = 'No source answered' if not after else 'Only %d sources answered, %d last time' % (after, before)
        if error and backup:
            restore(backup)
    finally:
        if backup:
            shutil.rmtree(backup)
        print('::endgroup::', flush=True)
    result = dict(service=item['service'], status='failed' if error else 'ok',
                  finished=now().isoformat(timespec='seconds'), seconds=round(time.monotonic() - clock, 1),
                  attempts=attempts, last_success=past.get('last_success'),
                  fingerprint=past.get('fingerprint'))
    if error:
        result['error'] = error
        result['rollback'] = 'snapshot restored' if not item['critical'] else 'publication blocked'
        print('::%s::%s failed: %s' % ('error' if item['critical'] else 'warning', item['name'], error))
    else:
        result.update(last_success=result['finished'], fingerprint=fingerprint(item))
    state['steps'][item['name']] = result
    save(state)
    return not error


def skip(item, state, reason):
    past = state['steps'].get(item['name'], {})
    state['steps'][item['name']] = dict(service=item['service'], status='failed', error=reason, finished=now().isoformat(timespec='seconds'),
                                        seconds=0, attempts=0, last_success=past.get('last_success'), fingerprint=past.get('fingerprint'))
    save(state)


def summary(lines):
    print('\n'.join(lines))
    if os.getenv('GITHUB_STEP_SUMMARY'):
        with open(os.environ['GITHUB_STEP_SUMMARY'], 'a') as handle:
            handle.write('\n'.join(lines) + '\n\n')


def run_service(service, mode, only=None):
    state = load()
    known = {s['name'] for s in STEPS}
    state['steps'] = {k: v for k, v in state['steps'].items() if k in known}
    reasons = plan(mode, state)
    lines = ['### ' + SERVICES[service], '| Step | Result | Seconds |', '|---|---|---|']
    ok = True
    group = {}  # shared snapshot, earlier step results and the step that broke the group
    for item in STEPS:
        name = item['name']
        if item['service'] != service or only and name not in only:
            continue
        if not reasons[name]:
            if name in state['steps']:
                state['steps'][name].update(status='reused')
                save(state)
            lines.append('| %s | Reused, last collected %s | |' % (
                name, state['steps'].get(name, {}).get('last_success') or 'date not recorded'))
            continue
        if item['group'] and item['group'] not in group:
            group[item['group']] = dict(folder=snapshot(), past={}, broken='')
        shared = group.get(item['group'])
        if shared:
            shared['past'][name] = dict(state['steps'].get(name, {}))
        if shared and shared['broken']:
            good = False
            skip(item, state, 'Not run because %s failed' % shared['broken'])
        else:
            good = run_step(item, state)
            if shared and not good:
                # These files describe one collection. Go back to the previous complete set.
                shared['broken'] = name
                restore(shared['folder'])
                for done in list(shared['past'])[:-1]:
                    state['steps'][done] = dict(shared['past'][done])
                    skip(next(s for s in STEPS if s['name'] == done), state, 'Set aside because %s failed' % name)
                    state['steps'][done]['rollback']='group snapshot restored'
                state['steps'][name]['rollback']='group snapshot restored'
                save(state)
        entry = state['steps'][name]
        lines.append('| %s | %s | %s |' % (
            name, 'Complete' if good else 'Failed: ' + entry['error'].replace('|', '/') +
            ('' if item['critical'] else ' (previous data kept)'), entry['seconds']))
        if not good and item['critical']:
            ok = False
            break
    for shared in group.values():
        shutil.rmtree(shared['folder'])
    summary(lines)
    return ok


def record_run(mode):
    state = load()
    state['runs'] = [dict(id=os.getenv('GITHUB_RUN_ID', 'local'), event=os.getenv('GITHUB_EVENT_NAME', 'local'),
                          mode=mode, started=now().isoformat(timespec='seconds'))] + state.get('runs', [])[:29]
    state['updated'] = state['runs'][0]['started']
    save(state)
    return state


def alert():
    """GitHub emails the owner when a scheduled run fails, so a long outage ends in a failed run."""
    state = load()
    stale = [(s['name'], state['steps'].get(s['name'], {})) for s in STEPS if s['service'] == 'ingestion']
    stale = [(n, p) for n, p in stale if p and hours_since(p.get('last_success')) > ALERT_DAYS * 24]
    for name, past in stale:
        print('::error::%s has not updated since %s: %s' % (name, past.get('last_success') or 'records began', past.get('error')))
    return not stale


def curated_changed():
    """True when the curated table no longer matches the files built from it."""
    import re
    try:
        page = (ROOT / 'index.html').read_text(encoding='utf-8')
        sheet = json.loads(re.search(r'<script\b[^>]*\bid=["\']dataset["\'][^>]*>(.*?)</script', page, re.S)[1])['AD Pipeline']
        rows = [dict(zip(sheet['headers'], r)) for r in sheet['rows']]
        built = json.loads((ROOT / 'data/scientific_assessments.json').read_text())['records']
        key = lambda r: (r['program'], r['asset'], r['company'], r['stage'], r['original_status'], r['trials'], r['curated_evidence'])
        return {(r['Program ID'], r['Candidate / asset'], r['Developer / company'], r['Latest documented stage'], r['Program status'],
                 ', '.join(sorted(set(re.findall(r'NCT[0-9]{8}', str(r['NCT IDs']))))), r['Stage evidence URL']) for r in rows} != {key(r) for r in built}
    except (OSError, ValueError, KeyError, TypeError):
        return True


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('task', choices=['plan', 'check', 'alert', *SERVICES])
    task = parser.parse_args(argv).task
    mode = choose_mode()
    if task == 'alert':
        return alert()
    if task == 'check':
        os.environ['AD_MODE']='offline'
        return run_service('entities', 'offline', ['financial freshness','publication date recovery','program records']) and (not curated_changed() or all(run_service(s,'offline') for s in ('entities','verification','intelligence'))) and run_service('quality', 'offline', OFFLINE) and run_service('publication', 'offline')
    if task == 'plan':
        reasons = plan(mode, record_run(mode))
        if os.getenv('GITHUB_ENV'):
            with open(os.environ['GITHUB_ENV'], 'a') as handle:
                handle.write('AD_MODE=%s\n' % mode)
        collected = [s['name'] for s in STEPS if s['service'] == 'ingestion']
        summary(['### Plan', 'Mode: **%s**. Collecting %d of %d sources.' % (
            mode, sum(bool(reasons[n]) for n in collected), len(collected))])
        return True
    return run_service(task, mode)


if __name__ == '__main__':
    sys.exit(0 if main() else 1)
