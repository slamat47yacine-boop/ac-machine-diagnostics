import unittest,tempfile
from pathlib import Path
import numpy as np
import pandas as pd
from acdiag.core.electrical import diagnose,seq,waveform_summary,fit_slip
from acdiag.core.diagrams import circle,phasor,potier_parameters,synchronous_reactance,field_mmf
from acdiag.core.characteristics import sweep
from acdiag.core.catalog import Catalog,recording_index
from acdiag.core.startup_ai import train,predict,load_raw,DATA,FEATURES

class Electrical(unittest.TestCase):
    def test_waveform(self):
        f=50;t=np.arange(4000)/10000
        ph=np.arange(3)*(-2*np.pi/3)
        v=230*np.sqrt(2)*np.cos(2*np.pi*f*t[:,None]+ph)
        i=10*np.sqrt(2)*np.cos(2*np.pi*f*t[:,None]+ph-np.pi/6)
        r=waveform_summary(t,v,i,f)
        self.assertAlmostEqual(r['active_W'],3*230*10*np.cos(np.pi/6),places=7)
        self.assertAlmostEqual(r['fundamental_Q_var'],3450,places=7)
        self.assertLess(r['voltage_negative_pct'],1e-9)
        self.assertAlmostEqual(abs(seq(r['V'])[1]),230,places=7)
    def test_missing(self):
        rows,findings=diagnose({})
        self.assertTrue(any(f['title']=='Insufficient electrical data' for f in findings))
        self.assertIsNone(next(r['value'] for r in rows if r['quantity']=='Actual slip'))
    def test_unbalanced(self):
        rows,f=diagnose(dict(va=400,vb=400,vc=400,ia=10,ib=12,ic=8,rs=1,balanced=True))
        self.assertTrue(any(x['title']=='Current magnitude imbalance' for x in f))
        self.assertEqual(next(x['value'] for x in rows if x['quantity']=='Stator copper loss'),308)
        self.assertFalse(any(x['quantity']=='Apparent power' for x in rows))
    def test_slip_fit(self):
        v=230; s=.04;rs,xs,rr,xr,rm,xm=1,2,1,2,500,40
        z=1/(1/rm+1/(1j*xm)+1/complex(rr/s,xr))
        i=v/(complex(rs,xs)+z)
        r=fit_slip(v,abs(i),3*v*i.real,rs,xs,rr,xr,rm,xm,50,2)
        self.assertAlmostEqual(r['slip'],s,places=5)
    def test_generator_sign(self):
        d=sweep('Induction',400,50,2,'Y',1,2,1,2,500,40,0,-.10,-.03)
        self.assertLess(d.active_W.iloc[0],0)
        self.assertGreater(d.rotor_loss_W.iloc[0],0)
        self.assertTrue(np.allclose(d.active_W,d.stator_loss_W+d.rotor_loss_W+d.core_loss_W+d.converted_W))
    def test_threephase_power(self):
        rows,_=diagnose(dict(va=400,vb=400,vc=400,ia=10,ib=10,ic=10,balanced=True,pf=.8,reactive_direction='Inductive'))
        d={r['quantity']:r['value'] for r in rows}
        self.assertAlmostEqual(d['Active power'],np.sqrt(3)*400*10*.8)
        self.assertAlmostEqual(d['Reactive power'],np.sqrt(3)*400*10*.6)

class Models(unittest.TestCase):
    def test_circle(self):
        v=400;vp=v/np.sqrt(3);A=.5-2j;B=A+vp/complex(3,4);ratio=.3
        r=circle(v,abs(A),3*vp*A.real,v*ratio,abs(B)*ratio,3*vp*B.real*ratio**2,1,'Y')
        self.assertAlmostEqual(r['rr'],2);self.assertAlmostEqual(r['xeq'],4)
        self.assertAlmostEqual(abs(r['I'][-1]-B),0)
        self.assertTrue(np.allclose(abs(r['I']-r['center']),r['radius']))
    def test_phasor(self):
        args=(400,10,.8,1,10,10,10,0,0,'Y','Generator','Inductive')
        be=phasor('Behn-Eschenburg',*args);kp=phasor('Kapp',*args)
        self.assertAlmostEqual(abs(be['E']-kp['E']),0)
        self.assertLess(be['active_W'],0)
    def test_potier(self):
        occ=([0,1,2,3,4,5,6],[0,100,200,280,330,360,380]);scc=([0,1,2,3,4,5],[0,10,20,30,40,50])
        r=potier_parameters(occ,scc,4.5,220,20)
        self.assertAlmostEqual(r['Jr'],3.2);self.assertAlmostEqual(r['leakage'],3.5)
        self.assertGreater(r['alpha'],0)
        self.assertAlmostEqual(synchronous_reactance(occ,scc,2,0),10)
        with self.assertRaises(ValueError):synchronous_reactance(occ,scc,7,1)
        q=phasor('Potier',200,4,.9,0,0,0,0,r['leakage'],r['alpha'],'Y','Generator','Inductive',occ)
        self.assertGreater(q['excitation_A'],0)
        q=phasor('Blondel',200,4,.9,0,0,0,6,r['leakage'],r['alpha'],'Y','Generator','Inductive',occ)
        self.assertGreater(q['excitation_A'],0)
    def test_field(self):
        th=np.linspace(0,2*np.pi,100);phi=.7
        self.assertTrue(np.allclose(field_mmf(th,phi,2,[1,1,1]),np.cos(2*th-phi)))
    def test_synchronous_balance(self):
        d=sweep('Synchronous',400,50,2,'Y',1,12,1,1,1,1,230,0,90)
        self.assertTrue(np.allclose(d.active_W,d.converted_W+d.stator_loss_W))

class Data(unittest.TestCase):
    def test_catalog(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp=Path(tmp);db=Catalog(tmp/'test.sqlite')
            self.assertGreater(len(db.rows()),3500)
            with pd.ExcelWriter(tmp/'new.xlsx') as w:
                pd.DataFrame({'current_A':[3]}).to_excel(w,sheet_name='A',index=False)
                pd.DataFrame({'voltage_V':[400]}).to_excel(w,sheet_name='B',index=False)
            self.assertEqual(db.import_file(tmp/'new.xlsx','synchronous','reference'),2)
            self.assertEqual(db.import_file(tmp/'new.xlsx','synchronous','reference'),0)
            db.close();db=Catalog(tmp/'test.sqlite')
            self.assertEqual(len(db.rows('synchronous','new.xlsx')),2)
            db.export(tmp/'export.csv');self.assertGreater((tmp/'export.csv').stat().st_size,10000);db.close()
    def test_original_recordings(self):
        r=recording_index()
        self.assertEqual(sum(x['family']=='asynchronous' for x in r),43)
        self.assertEqual(sum(x['family']=='synchronous' for x in r),3)
    def test_ml(self):
        m,df,metrics=train()
        self.assertEqual(len(df),43)
        self.assertEqual(len(metrics['labels']),4)
        self.assertFalse(metrics['validated'])
        for x in metrics['metrics'].values():self.assertEqual(np.array(x['confusion']).sum(),43)
        row=next(r for r in recording_index() if r['family']=='asynchronous')
        t,x=load_raw(DATA/row['path'])
        pred,features=predict(m,df,t,x,row['test_voltage_V'])
        self.assertIn(pred,metrics['labels'])
        self.assertEqual(len(features),len(FEATURES))
        with self.assertRaises(ValueError):predict(m,df,t,x,100000)

if __name__=='__main__':unittest.main()
