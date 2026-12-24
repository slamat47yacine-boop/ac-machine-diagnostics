import math,unittest
import numpy as np
from acdiag.core.estimation import estimate
from acdiag.core.characteristics import sweep,salient_sweep
from acdiag.core.diagrams import phasor

class CaseEstimates(unittest.TestCase):
    def test_partial_balanced(self):
        r=estimate(dict(balanced=True,va=400,ia=10,pf=.8,reactive_direction='Inductive',frequency=50,pole_pairs=2,dc_voltage=10,dc_current=5))
        v=r['values'];self.assertAlmostEqual(v['active_W'],math.sqrt(3)*400*10*.8)
        self.assertAlmostEqual(v['reactive_var'],math.sqrt(3)*400*10*.6)
        self.assertAlmostEqual(v['rs'],1);self.assertAlmostEqual(v['terminal_r'],v['active_W']/300)
        self.assertAlmostEqual(v['terminal_x'],v['reactive_var']/300)
        self.assertNotEqual(v['terminal_r'],v['rs'])
        self.assertEqual(r['findings'],[])
    def test_no_unjustified_fills(self):
        v=estimate(dict(va=400,ia=10,pf=.8,rated_pf=.9))['values']
        self.assertNotIn('active_W',v);self.assertNotIn('rs',v)
        v=estimate(dict(balanced=True,va=400,ia=10))['values']
        self.assertIn('apparent_VA',v);self.assertNotIn('active_W',v);self.assertNotIn('rs',v)
    def test_generator_sign(self):
        v=estimate(dict(family='Synchronous',mode='Generator',balanced=True,va=400,ia=10,pf=.8,reactive_direction='Capacitive'))['values']
        self.assertLess(v['active_W'],0);self.assertLess(v['reactive_var'],0);self.assertLess(v['terminal_r'],0);self.assertLess(v['terminal_x'],0)
    def test_missing_current_from_power(self):
        v=estimate(dict(balanced=True,va=400,active_W=3000,reactive_var=4000))['values']
        self.assertAlmostEqual(v['current_A'],5000/(math.sqrt(3)*400))
        self.assertAlmostEqual(v['pf'],.6)
    def test_pf_unknown_reactive_sign(self):
        r=estimate(dict(balanced=True,va=400,ia=10,pf=.8))
        self.assertIn('Q_abs',r['values']);self.assertNotIn('reactive_var',r['values'])
    def test_inconsistent(self):
        r=estimate(dict(balanced=True,va=400,ia=10,pf=.8,active_W=10000))
        self.assertTrue(any(a['level']=='Invalid' for a in r['findings']))
        self.assertEqual(r['values']['active_W'],10000)
    def test_unbalanced(self):
        r=estimate(dict(balanced=True,va=400,vb=380,vc=420,ia=10,pf=.8))
        self.assertFalse(r['balanced']);self.assertNotIn('active_W',r['values'])
    def test_nameplate_assumptions(self):
        d=dict(balanced=True,ia=10,rated_voltage=400,rated_pf=.8)
        v=estimate(d)['values'];self.assertNotIn('active_W',v);self.assertNotIn('voltage_V',v)
        r=estimate(d|dict(use_rated_V='Yes',use_rated_PF='Yes',reactive_direction='Inductive'))
        self.assertAlmostEqual(r['values']['active_W'],math.sqrt(3)*400*10*.8)
        self.assertEqual(r['origins']['pf'],'Assumed rated')
    def test_per_unit_delta(self):
        v=estimate(dict(connection='Delta',parameter_unit='Per-unit',rated_voltage=400,rated_current=24,rs=.02,xd=1.2))['values']
        base=3*400**2/(math.sqrt(3)*400*24)
        self.assertAlmostEqual(v['rs'],.02*base);self.assertAlmostEqual(v['xd'],1.2*base)
        self.assertAlmostEqual(estimate(dict(connection='Delta',dc_r_line=2))['values']['rs'],3)
    def test_experiments(self):
        vp=400/math.sqrt(3);A=.5-2j;B=A+vp/complex(3,4);ratio=.3
        d=dict(family='Asynchronous',connection='Y',frequency=50,test_frequency=50,pole_pairs=2,dc_r_line=2,v0=400,i0=abs(A),p0=3*vp*A.real,vsc=400*ratio,isc=abs(B)*ratio,psc=3*vp*B.real*ratio**2)
        v=estimate(d)['values']
        self.assertAlmostEqual(v['circle_rr'],2);self.assertAlmostEqual(v['circle_x'],4)
        self.assertIn('R_locked',v);self.assertNotIn('xs',v)
        a=estimate(d|dict(test_circuit_model='Approximate test circuit',leakage_split=.5))['values']
        self.assertAlmostEqual(a['xs']+a['xr'],a['X_locked']);self.assertIn('rm',a);self.assertIn('xm',a)
        self.assertNotIn('circle_rr',estimate(d|dict(test_frequency=60))['values'])
    def test_synchronous_tests(self):
        d=dict(family='Synchronous',frequency=50,test_frequency=50,dc_r_line=2,occ_E=200,scc_I=10,slip_V=100,slip_I_min=5,slip_I_max=10)
        v=estimate(d)['values']
        self.assertAlmostEqual(v['xs'],math.sqrt(399));self.assertAlmostEqual(v['xd'],math.sqrt(399));self.assertAlmostEqual(v['xq'],math.sqrt(99))
        occ=([0,1,2,3,4,5,6],[0,100,200,280,330,360,380]);scc=([0,1,2,3,4,5],[0,10,20,30,40,50])
        v=estimate(d|dict(Jd=4.5,Vd=220,Id=20),occ,scc)['values']
        self.assertAlmostEqual(v['leakage'],3.5);self.assertGreater(v['alpha'],0)
    def test_slip_and_model_point(self):
        x=sweep('Induction',400,50,2,'Y',1,2,1,2,500,40,0,.04,.04,1).iloc[0]
        d=dict(balanced=True,va=400,ia=x.current_A,active_W=x.active_W,frequency=50,pole_pairs=2,rs=1,xs=2,rr=1,xr=2,rm=500,xm=40,reactive_direction='Inductive')
        v=estimate(d)['values'];self.assertAlmostEqual(v['slip'],.04,places=5);self.assertAlmostEqual(v['speed_rpm'],1440,places=1)
        self.assertAlmostEqual(v['reactive_var'],x.reactive_var,places=4)
    def test_salient_sweep_matches_kapp(self):
        d=dict(family='Synchronous',rotor='Salient pole',saturation='Unsaturated',mode='Generator',balanced=True,va=400,ia=24,pf=.95,reactive_direction='Inductive',frequency=60,pole_pairs=2,rated_voltage=400,rated_current=24,parameter_unit='Per-unit',xd=1.2,xq=.7,rs=.02)
        v=estimate(d)['values']
        z=salient_sweep(400,60,2,'Y',v['rs'],v['xd'],v['xq'],v['emf'],v['load_angle_deg'],v['load_angle_deg'],1).iloc[0]
        self.assertAlmostEqual(z.current_A,24,places=6)
        self.assertAlmostEqual(z.active_W,v['active_W'],places=5)
        self.assertAlmostEqual(z.reactive_var,v['reactive_var'],places=5)

if __name__=='__main__':unittest.main()
