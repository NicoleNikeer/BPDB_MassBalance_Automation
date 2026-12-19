import unittest
import numpy as np
import pandas as pd
from pipeline.grading_washing.calculate_stage_Washing_v2 import append_soil_and_washed_columns

class WashingConservation(unittest.TestCase):
    def test_large_tonnage_and_missing_losses(self):
        source=pd.DataFrame({
            'G - Accepted_Overall':[2345678.91,100.,100.],
            'K - PEM_Overall':[12345.67,np.nan,1.],
            'MOT tomatoes (tons)_Overall':[543.21,2.,np.nan],
            'PEM%_Overall':[.53,np.nan,1.]})
        result=append_soil_and_washed_columns(source)
        row=result.iloc[0]
        self.assertAlmostEqual(row['G - Accepted_Overall'],row['K - PEM_Overall']+row['tons_Soil_BPNQ']+row['tons_Overall_L - Washed tomatoes (Calculated)'],places=7)
        self.assertTrue(result['tons_Overall_L - Washed tomatoes (Calculated)'].iloc[1:].isna().all())

if __name__=='__main__': unittest.main()
