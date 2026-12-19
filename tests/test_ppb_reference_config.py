import json
import tempfile
import unittest
from pathlib import Path

import pandas as pd
from pipeline.ppb_reference import build_assignments, select_reference, variety_key


class TestPPBReferenceSelection(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.root=Path(self.tmp.name)
        self.sorting=self.root/'inputs/sorting';self.sorting.mkdir(parents=True)
        pd.DataFrame({'Variety':['X1'],'PPB':[3.1],'PPB_source':['default_list']}).to_csv(
            self.sorting/'ppb_assignments_2022_verified.csv',index=False)
        for year in [2020,2021,2022,2023]:
            pd.DataFrame({'Variety':['X1'],'County':['Test County'],'#Loads':[5]}).to_csv(
                self.sorting/f'varieties_{year}.csv',index=False)
        self.master=self.root/'master.csv'
        pd.DataFrame({'Variety':['X1'],'final_PPB':[5.66],
                      'final_source':['test_source'],'verification_status':['PENDING_REVIEW']}).to_csv(self.master,index=False)
        self.config=self.root/'config.json'
        self.spec={'mode':'fixed','fixed_reference_year':2022,
                   'allow_pending_review':True,'unmatched_policy':'default','default_ppb':3.1,
                   'references':{'2022':{'master':'master.csv'}}}
        self.save()

    def tearDown(self):
        self.tmp.cleanup()

    def save(self):
        self.config.write_text(json.dumps(self.spec))

    def test_2022_really_uses_new_reference(self):
        d,m=build_assignments(self.root,2022,self.config)
        self.assertEqual(d.iloc[0].PPB,5.66)
        self.assertEqual(d.iloc[0].route,'peeled')
        self.assertEqual(d['#Loads'].sum(),5)
        self.assertEqual(m['loads_with_route_change'],5)

    def test_fixed_reference_applied_to_all_years(self):
        d,m=build_assignments(self.root,2020,self.config)
        self.assertEqual(m['ppb_reference_year'],2022)
        self.assertEqual(d.iloc[0].target_year,2020)
        self.assertTrue(d.iloc[0].cross_year_ppb_reference)

    def test_same_year_fixed_reference_is_not_cross_year(self):
        d,_=build_assignments(self.root,2022,self.config)
        self.assertFalse(d.iloc[0].cross_year_ppb_reference)

    def test_cross_year_fallback_is_labeled_cross_year(self):
        primary=self.root/'primary.csv'
        pd.DataFrame({'Variety':['UNUSED'],'final_PPB':[3.2],
                      'final_source':['same_year']}).to_csv(primary,index=False)
        self.spec['mode']='year_specific_with_fallback'
        self.spec['fallback_reference_year']=2022
        self.spec['references']['2020']={'master':'primary.csv'}
        self.save()
        d,_=build_assignments(self.root,2020,self.config)
        self.assertTrue(d.iloc[0].cross_year_ppb_reference)
        self.assertEqual(d.iloc[0].effective_ppb_reference_year,2022)

    def test_generic_default_has_no_cross_year_guide(self):
        d=pd.read_csv(self.master);d['Variety']='UNUSED';d.to_csv(self.master,index=False)
        result,_=build_assignments(self.root,2020,self.config)
        self.assertFalse(result.iloc[0].cross_year_ppb_reference)
        self.assertTrue(result.iloc[0].defaulted_missing_reference)

    def test_year_specific_selection(self):
        self.spec['mode']='year_specific'
        self.spec['references']['2021']={'master':'master.csv'}
        self.save()
        d,m=build_assignments(self.root,2021,self.config)
        self.assertEqual(m['ppb_reference_year'],2021)
        self.assertFalse(d.iloc[0].cross_year_ppb_reference)

    def test_missing_year_does_not_fall_back_to_2022(self):
        self.spec['mode']='year_specific';self.save()
        with self.assertRaises(FileNotFoundError):
            select_reference(self.root,self.config,2020)

    def test_explicit_mapping(self):
        self.spec['mode']='mapping'
        self.spec['reference_year_by_model_year']={'2020':2022}
        self.save()
        _,_,y,_,_=select_reference(self.root,self.config,2020)
        self.assertEqual(y,2022)
        with self.assertRaises(ValueError):
            select_reference(self.root,self.config,2021)

    def test_duplicate_normalized_keys_rejected(self):
        d=pd.read_csv(self.master)
        e=d.copy();e['Variety']='X 1'
        pd.concat([d,e]).to_csv(self.master,index=False)
        with self.assertRaisesRegex(ValueError,'duplicate normalized'):
            build_assignments(self.root,2022,self.config)

    def test_missing_ppb_is_labeled_default_not_guide(self):
        d=pd.read_csv(self.master);d['Variety']='UNUSED';d.to_csv(self.master,index=False)
        result,meta=build_assignments(self.root,2022,self.config)
        self.assertEqual(result.iloc[0].PPB,3.1)
        self.assertFalse(result.iloc[0].guide_ppb_resolved)
        self.assertTrue(result.iloc[0].defaulted_missing_reference)
        self.assertEqual(meta['guide_reference_load_coverage_pct'],0)
        self.assertEqual(meta['final_assignment_coverage_pct'],100)

    def test_explicit_manual_override_is_retained(self):
        d=pd.read_csv(self.master);d['Variety']='UNUSED';d.to_csv(self.master,index=False)
        pd.DataFrame({'Variety':['X1'],'PPB':[4.86],'PPB_source':['legacy_manual_override'],
                      'assignment_basis':['Retain test override'],'verification_status':['PENDING_EXCEPTION_REVIEW']}).to_csv(self.root/'exceptions.csv',index=False)
        self.spec['references']['2022']['exceptions']='exceptions.csv';self.save()
        result,_=build_assignments(self.root,2022,self.config)
        self.assertEqual(result.iloc[0].PPB,4.86)
        self.assertFalse(result.iloc[0].guide_ppb_resolved)
        self.assertEqual(result.iloc[0].guide_PPB,'')

    def test_pending_reference_requires_explicit_permission(self):
        self.spec['allow_pending_review']=False;self.save()
        with self.assertRaisesRegex(ValueError,'pending review'):
            build_assignments(self.root,2022,self.config)

    def test_cannot_silently_coerce_bad_ppb_to_default(self):
        d=pd.read_csv(self.master);d['final_PPB']='bad';d.to_csv(self.master,index=False)
        with self.assertRaisesRegex(ValueError,'Invalid number'):
            build_assignments(self.root,2022,self.config)

    def test_no_blanket_deletion_of_CO(self):
        self.assertEqual(variety_key('BOS 6848 @'),'BOS6848')
        self.assertEqual(variety_key('BOS6848CO'),'BOS6848CO')


if __name__=='__main__':
    unittest.main()
