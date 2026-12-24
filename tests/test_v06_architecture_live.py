import unittest,math
from pathlib import Path
import numpy as np
import pandas as pd
from acdiag.main import App
from acdiag.core.time_series import normalize_time_series,recorded_waveform,fundamental_waveform,balanced_operating_estimates
from acdiag.core.catalog import DATA,recording_index

class Architecture(unittest.TestCase):
    def test_page_boundaries(self):
        expected={'main_page':'main','asynchronous_db_page':'asynchronous_db',
            'synchronous_db_page':'synchronous_db','engine_page':'engine',
            'sync_page':'synchronous_diagrams','asyn_page':'asynchronous_diagrams',
            'live_graphs_page':'live_graphs','ai_page':'ai'}
        for method,module in expected.items():
            self.assertEqual(getattr(App,method).__module__,'acdiag.'+module)
        self.assertTrue((DATA/'unified.xlsx').exists())
        self.assertEqual(len(recording_index()),46)

class TimeGraphs(unittest.TestCase):
    def test_original_time_and_arbitrary_channels(self):
        x=normalize_time_series(pd.DataFrame({'time_s':[0,.1,.2],'speed_rpm':[0,900,1450],'torque_Nm':[2,8,10],'note':['a','b','c']}))
        self.assertEqual(list(x.columns),['time_s','speed_rpm','torque_Nm'])
        self.assertEqual(x.iloc[-1].speed_rpm,1450)
        with self.assertRaises(ValueError):normalize_time_series(pd.DataFrame({'time_s':[0,0],'i':[1,2]}))
    def test_recorded_power(self):
        t=np.arange(1000)/10000;phase=np.arange(3)*(-2*np.pi/3)
        v=230*np.sqrt(2)*np.cos(2*np.pi*50*t[:,None]+phase)
        i=10*np.sqrt(2)*np.cos(2*np.pi*50*t[:,None]+phase-.3)
        x=recorded_waveform(t,v,i)
        self.assertTrue(np.allclose(x.instantaneous_P_W,3*230*10*np.cos(.3)))
        self.assertTrue(np.array_equal(x.v_a_V,v[:,0]))
    def test_fundamental_waveform(self):
        t=np.arange(500)/10000
        x=fundamental_waveform(t,50,230,10,math.acos(.8))
        self.assertTrue(np.allclose(x.instantaneous_P_W,5520))
        self.assertEqual(len(x),len(t))
        y=fundamental_waveform(t,50,230,10,None)
        self.assertNotIn('i_a_A',y);self.assertNotIn('instantaneous_P_W',y)
        z=fundamental_waveform(t,50,None,10,None)
        self.assertIn('i_a_A',z);self.assertNotIn('instantaneous_P_W',z)
    def test_derived_operating_channels(self):
        d=pd.DataFrame({'time_s':[0,1,2],'voltage_V':[400,400,400],'current_A':[5,10,15],'pf':[.8,.8,.8],'speed_rpm':[1470,1440,1410]})
        x=balanced_operating_estimates(d,50,2,'Motor','Inductive')
        self.assertTrue(np.allclose(x.active_W,np.sqrt(3)*d.voltage_V*d.current_A*.8))
        self.assertTrue(np.allclose(x.slip,[.02,.04,.06]))
        self.assertNotIn('speed_rpm',x)
        self.assertNotIn('active_W',d)
    def test_generator_sign_and_missing(self):
        d=pd.DataFrame({'time_s':[0,1],'voltage_V':[400,400],'current_A':[10,10],'pf':[.8,np.nan]})
        x=balanced_operating_estimates(d,50,2,'Generator','Capacitive')
        self.assertLess(x.active_W.iloc[0],0)
        self.assertLess(x.reactive_var.iloc[0],0)
        self.assertTrue(np.isnan(x.active_W.iloc[1]))
