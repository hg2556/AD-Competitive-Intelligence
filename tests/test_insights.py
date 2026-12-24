"""Rules behind the drug briefs, landscape, readouts and trial design check."""
from pathlib import Path
import sys, unittest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scripts'))
import hub, insights


def drug(**changes):
    return dict(dict(stage='Phase 2', recorded_status='Active', verification=dict(state='registry_confirmed')), **changes)


class Helpers(unittest.TestCase):
    def test_month_arithmetic_crosses_years(self):
        self.assertEqual(insights.later('2026-12', 18), '2028-06')
        self.assertEqual(insights.months('2026-12-31', '2028-06'), 18)

    def test_combination_needs_every_part(self):
        both = insights.names_drug('Etalanetug + lecanemab')
        self.assertTrue(both('Etalanetug | Lecanemab IV'))
        self.assertFalse(both('Lecanemab IV'))

    def test_short_or_partial_names_never_match(self):
        self.assertFalse(insights.names_drug('J4')('J4'))
        self.assertFalse(insights.names_drug('Memantine')('Dimemantinex'))

    def test_stopped_programs_are_not_counted_as_active(self):
        self.assertTrue(insights.stopped(drug(stage='Phase 2 (stopped)')))
        self.assertTrue(insights.stopped(drug(verification=dict(state='registry_stopped'))))
        self.assertFalse(insights.stopped(drug()))

    def test_cash_line_is_arithmetic_and_capped(self):
        row = dict(company='X', until='2027-06', months=9, url='https://www.sec.gov/x')
        self.assertIn('6 months before', insights.coverage(row, '2027-12-31'))
        self.assertIn('more than three years', insights.coverage(dict(row, months=296), '2027-12-31'))

    def test_outcomes_come_from_the_registered_text(self):
        self.assertEqual(insights.measures(['Change in CDR-SB at week 76']), ['CDR-SB'])
        self.assertEqual(insights.measures(['Something else']), [])

    def test_table_cells_keep_their_heading_on_phones(self):
        self.assertIn('data-label="People"', hub.table(['Study', 'People'], [['a', '5']], 'x'))

    def test_only_https_links(self):
        self.assertNotIn('href', insights.link('javascript:alert(1)', '<b>'))


if __name__ == '__main__':
    unittest.main()
