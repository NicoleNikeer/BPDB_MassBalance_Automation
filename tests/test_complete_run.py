import hashlib, json, unittest
from pathlib import Path
import numpy as np
import pandas as pd
from pipeline.ppb_reference import build_assignments, select_reference, LEGACY_COLUMNS
from validation.check_manual_cache import check_manual_cache
ROOT=Path(__file__).resolve().parents[1]
RUN=ROOT/'results/ppb_complete_run'

class CompleteRunTests(unittest.TestCase):
    def test_complete_source_inventory(self):
        d=ROOT/'inputs/sorting/ppb_reference/2022'
        a=pd.read_csv(d/'extracted/agseed_2022_source_rows.csv')
        t=pd.read_csv(d/'extracted/tsl_2022_source_rows.csv')
        m=pd.read_csv(d/'master.csv').set_index('Variety')
        self.assertEqual(len(a),119); self.assertEqual(len(t),117)
        self.assertEqual(set(a.pdf_page),{2,3,4});self.assertEqual(set(t.pdf_page),{1,2})
        self.assertEqual(len(m),149);self.assertTrue(m.final_PPB.notna().all())
        self.assertEqual(m.loc['BOS8131','final_PPB'],3.97)
        self.assertEqual(m.loc['SVTM9034','final_PPB'],5.66)
        self.assertIn('UG1217',m.index);self.assertNotIn('UG11217',m.index)
        self.assertIn('DRI319',m.index);self.assertNotIn('ORI319',m.index)
        self.assertIn('BOS6848',m.index);self.assertNotIn('BOS6848CO',m.index)

    def test_all_year_assignments_and_mass(self):
        for year in (2020,2021,2022,2023):
            a=pd.read_csv(RUN/'downstream'/str(year)/f'ppb_assignments_{year}_FOR_REVIEW.csv')
            raw=pd.read_csv(ROOT/'inputs/sorting'/f'varieties_{year}.csv')
            self.assertEqual(list(a.columns[:29]),LEGACY_COLUMNS)
            self.assertEqual(len(a),len(raw));self.assertEqual(a['#Loads'].sum(),raw['#Loads'].sum())
            self.assertEqual(set(a.ppb_reference_year),{2022})
            self.assertTrue(a.PPB.notna().all())
            self.assertTrue((a.route_after==np.where(a.PPB<4,'paste','peeled')).all())
            p=pd.read_csv(RUN/'downstream'/str(year)/'county_processing_results.csv').set_index('County')
            for c,g in a.groupby('County'):
                self.assertAlmostEqual(g.source_tons.sum(),p.loc[c,'G - Accepted_Overall'],places=7)
            b=pd.read_csv(RUN/'downstream'/str(year)/'county_balance_checks.csv')
            self.assertLess(b.combined_excess.abs().max(),0.061)

    def test_2022_no_effective_ppb_change(self):
        a=pd.read_csv(RUN/'downstream/2022/ppb_assignments_2022_FOR_REVIEW.csv')
        self.assertEqual(int(a.value_changed.sum()),0);self.assertEqual(int(a.route_changed.sum()),0)
        self.assertTrue(a.loc[a.Variety.eq('HM9174'),'PPB'].eq(4.86).all())
        p=pd.read_csv(RUN/'downstream/2022/county_processing_results.csv')
        q=pd.read_csv(RUN/'legacy_downstream/2022/county_processing_results.csv')
        pd.testing.assert_frame_equal(p,q)

    def test_metrics_independent_calculation(self):
        for y in (2020,2021,2022,2023):
            d=RUN/'validation'/str(y)
            c=pd.read_csv(d/'cell_comparison.csv');c=c[c.row_type.eq('county')]
            m=pd.to_numeric(c.manual_value,errors='coerce');a=pd.to_numeric(c.automated_value,errors='coerce')
            mask=np.isfinite(m)&np.isfinite(a)&(m!=0)
            e=np.abs(a[mask]-m[mask])/np.abs(m[mask])
            s=json.loads((d/'overall_summary.json').read_text())
            self.assertEqual(s['validation_scope'],'full_pipeline')
            self.assertEqual(s['nonzero_comparable_cells'],len(e))
            for t in (1,2,5,10):
                self.assertEqual(s[f'within_{t}pct_cells'],int((e<=t/100).sum()))
            self.assertEqual(s['reference_cells'],len(c))

    def test_manual_cache_current(self):
        for y in (2020,2021,2022,2023):
            d=ROOT/'inputs/reference/manual_model'/str(y)
            audit=check_manual_cache(next(d.glob('*.xlsx')),d/'extracted'/f'manual_{y}_reference.csv',y)
            self.assertEqual(audit['cached_value_mismatches'],0)

    def test_year_specific_missing_stops(self):
        with self.assertRaises(FileNotFoundError):
            select_reference(ROOT,ROOT/'config/ppb_year_specific.json',2020)

if __name__=='__main__': unittest.main()
