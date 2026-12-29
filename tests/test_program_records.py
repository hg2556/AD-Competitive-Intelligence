"""Every drug record: known facts stay correct, corrections are safe to repeat, and gaps are reported."""
import copy, json, os, re, sys, unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import curate_programs as cp
from apply_verified_updates import PAT

CONFIG = json.loads((ROOT / cp.CONFIG).read_text(encoding='utf-8'))
SHEET = json.loads(PAT.search((ROOT / 'index.html').read_text(encoding='utf-8'))[2])['AD Pipeline']
LEDGER = ROOT / 'data/verified_update_history.json'
APPROVED = {(r['program_id'], f) for r in (json.loads(LEDGER.read_text())['records'] if LEDGER.exists() else []) for f in r['after']}
TODAY = date.today()


def records():
    rows = copy.deepcopy(SHEET['rows'])
    report = cp.curate(rows, SHEET['headers'], CONFIG, cp.registry(ROOT), APPROVED, TODAY)
    return rows, report


class ProgramRecords(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, cls.report = records()
        cls.by = {r[0]: dict(zip(SHEET['headers'], r)) for r in cls.rows}
        cls.name = {r['Candidate / asset']: r for r in cls.by.values()}

    def value(self, name, field):
        r = self.name[name]
        return None if (r['Program ID'], field) in APPROVED else r[field]

    def expect(self, names, field, pattern):
        for n in names:
            v = self.value(n, field)
            self.assertIsNotNone(v, n+' missing')
            self.assertRegex(v, pattern, n)

    def test_known_facts(self):
        self.expect(['Lecanemab', 'Donanemab', 'Donepezil', 'Memantine', 'Auvelity (AXS-05)', 'Brexpiprazole (Rexulti)', 'Rivastigmine (Exelon)',
                     'Galantamine (Razadyne)', 'Benzgalantamine (Zunveyl)', 'Memantine + donepezil (Namzaric)'], cp.STAGE, '^Approved for AD')
        self.expect(['VY7523', 'Mevidalen', 'MK-1167', 'Posdinemab', 'ION269', 'Solanezumab', 'Gantenerumab', 'Sabirnetug (ACU193)', 'AL101', 'AL002',
                     'Aducanumab (Aduhelm)', 'Simufilam (PTI-125)'], cp.STATUS, '^Discontinued$')
        self.expect(['AR1001', 'Emestedastat (Xanamem)', 'BIIB080 (diranersen)', 'ONO-2020', 'Contraloid acetate'], cp.STATUS, 'missed')
        self.expect(['ACI-24.060', 'JNJ-64042056 (ACI-35.030)'], 'Modality (indicative)', '^Vaccine$')
        self.expect(['LY3954068'], 'Modality (indicative)', '^siRNA$')

    def test_rows_are_complete(self):
        self.assertEqual(len(self.by), len(self.rows))
        for r in self.by.values():
            for f in ('Candidate / asset', 'Developer / company', cp.STAGE, cp.STATUS, cp.WHEN, cp.URL, 'Primary target / pathway', 'Modality (indicative)', 'Mechanism family'):
                self.assertTrue(r[f], r['Program ID'] + ' ' + f)
            self.assertTrue(r[cp.URL].startswith('https://'), r['Program ID'])
            self.assertLessEqual(date.fromisoformat(r[cp.WHEN]), TODAY, r['Program ID'])
            self.assertNotIn('Baseline only', r[cp.STATUS], r['Program ID'])
            self.assertNotEqual('registry', r[cp.STATUS])

    def test_repeat_run_changes_nothing(self):
        again = copy.deepcopy(self.rows)
        report = cp.curate(again, SHEET['headers'], CONFIG, cp.registry(ROOT), APPROVED, TODAY)
        self.assertEqual(again, self.rows)
        self.assertEqual((report['corrected'], report['added'], report['status_fields']), (0, 0, 0))

    def test_later_values_and_approvals_are_kept(self):
        c = next(c for c in CONFIG['corrections'] if cp.STATUS in c['fields'])
        old = c['fields'][cp.STATUS]['expected']
        cfg = dict(CONFIG, corrections=[c], additions=[], registry_status=[])
        i = SHEET['headers'].index(cp.STATUS)
        row = [None] * len(SHEET['headers']); row[0] = c['program']; row[1] = 'Drug'; row[2] = 'Developer'
        for field, change in c['fields'].items():
            row[SHEET['headers'].index(field)] = change['expected']
        newer = list(row); newer[i] = 'Value from a later review'
        rows = [newer]
        report = cp.curate(rows, SHEET['headers'], cfg, {}, set(), TODAY)
        self.assertEqual(rows[0][i], 'Value from a later review')
        self.assertTrue(report['skipped'])
        rows = [list(row)]
        cp.curate(rows, SHEET['headers'], cfg, {}, {(c['program'], cp.STATUS)}, TODAY)
        self.assertEqual(rows[0][i], old)

    def test_registry_wording(self):
        now = date(2026, 12, 29)
        say = lambda *s: cp.trial_status(['A', 'B'], dict(zip('AB', s)), now)[0]
        self.assertEqual(say(('RECRUITING', '2026-12-01')), 'Trial ongoing')
        self.assertEqual(say(('TERMINATED', '2026-12-01'), ('RECRUITING', '2026-01-01')), 'Trial ongoing')
        self.assertEqual(say(('RECRUITING', '2024-12-01')), 'No trial update in over a year')
        self.assertEqual(say(('NOT_YET_RECRUITING', '2026-10-01')), 'Trial registered, not started')
        self.assertEqual(say(('COMPLETED', '2020-10-01')), 'Trial completed; next step not confirmed')
        self.assertEqual(say(('TERMINATED', '2026-10-01')), 'Trial stopped early')
        self.assertIsNone(cp.trial_status(['C'], {}, now))

    def test_stage_combinations_count_in_the_later_phase(self):
        import insights
        self.assertEqual(insights.stage({'stage': 'Phase 2/3'}), 'Phase 3')
        self.assertEqual(insights.stage({'stage': 'Phase 1/2 (stopped)'}), 'Phase 2')
        self.assertEqual(insights.stage({'stage': 'Preclinical'}), 'Preclinical')


if __name__ == '__main__':
    unittest.main()
