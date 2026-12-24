# Copyright (c) 2026 slamat47yacine-boop | AC Machine Diagnostics
"""Diagnosis-first electrical calculations. All RMS values are phase quantities
unless explicitly identified as line quantities. Passive sign: P>0 into machine."""
from __future__ import annotations
import math
import numpy as np

def rms(x):
    return np.sqrt(np.mean(np.asarray(x, dtype=float)**2, axis=0))

def imbalance(x):
    a=np.asarray(x,float)
    return float(100*np.max(abs(a-a.mean()))/a.mean()) if len(a)==3 and a.mean()>0 else None

def seq(z):
    a=np.exp(2j*np.pi/3); z=np.asarray(z,complex)
    return np.array([sum(z),z[0]+a*z[1]+a*a*z[2],z[0]+a*a*z[1]+a*z[2]])/3

def fit_phasors(t, values, f):
    """Time-domain least squares, RMS fundamental amplitude; DC allowed."""
    t=np.asarray(t,float); v=np.asarray(values,float)
    if v.ndim!=2 or v.shape!=(len(t),3) or len(t)<12 or not np.isfinite(v).all() or not np.isfinite(t).all() or np.any(np.diff(t)<=0) or f<=0 or t[-1]-t[0]<2/f or np.max(np.diff(t))>=1/(4*f):
        raise ValueError('Need three synchronized channels, increasing timestamps and at least two periods with adequate sampling.')
    a=2*np.pi*f*(t-t[0]); design=np.column_stack((np.cos(a),np.sin(a),np.ones(len(t))))
    c=np.linalg.lstsq(design,v,rcond=None)[0]
    return (c[0]-1j*c[1])/np.sqrt(2)

def waveform_summary(t,v,i,f):
    v=np.asarray(v,float);i=np.asarray(i,float);t=np.asarray(t,float)
    V=fit_phasors(t,v,f); I=fit_phasors(t,i,f); vs=seq(V);ins=seq(I)
    p=float(np.mean(np.sum(v*i,axis=1))); s=float(np.dot(rms(v),rms(i)))
    return dict(V=V,I=I,vrms=rms(v),irms=rms(i),active_W=p,phase_apparent_sum_VA=s,
        pf=p/s if s else None, fundamental_Q_var=float(np.imag(np.sum(V*np.conj(I)))),
        voltage_negative_pct=float(100*abs(vs[2])/abs(vs[1])) if abs(vs[1])>1e-9 else None,
        current_negative_pct=float(100*abs(ins[2])/abs(ins[1])) if abs(ins[1])>1e-9 else None,
        voltage_zero_pct=float(100*abs(vs[0])/abs(vs[1])) if abs(vs[1])>1e-9 else None,
        current_zero_pct=float(100*abs(ins[0])/abs(ins[1])) if abs(ins[1])>1e-9 else None)

def diagnose(d):
    """Returns transparent screening observations and calculations, never a unique
    physical fault from insufficient evidence. None means unavailable."""
    def val(k):
        v=d.get(k)
        if v in ('',None): return None
        s=str(v).strip()
        if not s: return None
        if ',' in s and '.' not in s and s.count(',')==1:
            s=s.replace(',','.')
        x=float(s)
        if not math.isfinite(x): raise ValueError(k+' must be finite')
        return x
    if d.get('phase_system','Three-phase')!='Three-phase': raise ValueError('This version calculates three-phase systems only; single/two-phase classes are metadata.')
    f,p=val('frequency'),val('pole_pairs'); rn,ri=val('rated_voltage'),val('rated_current')
    v=[val(k) for k in ('va','vb','vc')]; i=[val(k) for k in ('ia','ib','ic')]
    if any(x is not None and x<0 for x in v+i+[rn,ri]): raise ValueError('RMS magnitudes must be nonnegative')
    if f is not None and f<=0: raise ValueError('Frequency must be positive')
    if p is not None and (p<1 or int(p)!=p): raise ValueError('Pole pairs must be a positive integer')
    family=d.get('family','Asynchronous'); mode=d.get('mode','Motor'); conn=d.get('connection','Y')
    if family not in ('Asynchronous','Synchronous') or mode not in ('Motor','Generator','Compensator') or conn not in ('Y','Delta'): raise ValueError('Unknown machine configuration.')
    if family=='Asynchronous' and mode=='Compensator': raise ValueError('Compensator requires a synchronous machine.')
    threshold=val('threshold')
    if threshold is None: threshold=5.
    if threshold<=0 or threshold>100: raise ValueError('Screening threshold must be in (0,100].')
    results=[]; findings=[]
    def add(name,value,unit,formula,status='Calculated'):
        if value is not None and not np.isfinite(value): value=None
        results.append(dict(quantity=name,value=None if value is None else float(value),unit=unit,origin=status if value is not None else 'Unknown',basis=formula))
    def note(level,title,evidence,alternative):
        findings.append(dict(level=level,title=title,evidence=evidence,limitation=alternative))
    ns=60*f/p if f is not None and p is not None else None
    add('Synchronous speed',ns,'rpm','60 f / pole pairs')
    vm=float(np.mean(v)) if None not in v else None; im=float(np.mean(i)) if None not in i else None
    vu=imbalance(v) if vm is not None else None; iu=imbalance(i) if im is not None else None
    add('Voltage magnitude imbalance',vu,'%','100 max |V - mean(V)| / mean(V)')
    add('Current magnitude imbalance',iu,'%','100 max |I - mean(I)| / mean(I)')
    if vu is not None and vu>threshold: note('Abnormal','Supply voltage magnitude imbalance',f'{vu:.2f}% exceeds screening limit {threshold:g}%.','Line voltage magnitudes do not establish phase sequence.')
    if iu is not None and iu>threshold:
        phase='ABC'[int(np.argmax(np.abs(np.array(i)-im)))]; note('Abnormal','Current magnitude imbalance',f'{iu:.2f}% (largest deviation: phase {phase}).','Possible supply, winding or connection asymmetry; inter-turn fault not uniquely identified.')
    if im and min(i)<=.05*max(i): note('Abnormal','Near-zero current in one phase','Minimum phase current <= 5% of maximum.','Possible open phase, sensor issue or connection issue; not confirmed.')
    if rn and vm is not None:
        dev=100*(vm-rn)/rn;add('Mean line voltage deviation',dev,'%','100 (mean V - nameplate V)/nameplate V')
        if abs(dev)>threshold: note('Abnormal','Voltage differs from nameplate',f'{dev:+.2f}%','Nameplate is not a matched operating reference.')
    if ri and im is not None:
        dev=100*(im-ri)/ri;add('Mean line current deviation',dev,'%','100 (mean I - nameplate I)/nameplate I')
        if max(i)>ri*(1+threshold/100): note('Abnormal','Current above nameplate',f'Peak phase RMS {max(i):.3g} A vs rated {ri:g} A.','Load, voltage and duty may explain this; fault severity not determined.')
    balanced=bool(d.get('balanced')) and vm is not None and im is not None and vu is not None and iu is not None and vu<1e-6 and iu<1e-6
    P=val('active_W'); pf=val('pf'); Q=val('reactive_var'); R=val('rs')
    if pf is not None and not 0<=pf<=1: raise ValueError('Power factor magnitude must be between 0 and 1')
    if R is not None and R<0: raise ValueError('Resistance cannot be negative')
    if balanced:
        vp=vm/math.sqrt(3) if conn=='Y' else vm; ip=im if conn=='Y' else im/math.sqrt(3)
        S=math.sqrt(3)*vm*im
        add('Phase voltage',vp,'V','Y: Vline/sqrt(3); Delta: Vline');add('Phase current',ip,'A','Y: Iline; Delta: Iline/sqrt(3)')
        add('Apparent power',S,'VA','sqrt(3) Vline Iline, balanced sinusoidal')
        if ip>0: add('Impedance magnitude',vp/ip,'ohm','Vphase/Iphase')
        if P is None and pf is not None and mode in ('Motor','Generator'):
            P=S*pf*(1 if mode=='Motor' else -1)
            add('Active power',P,'W','S times PF, sign by selected operation')
        elif P is not None: add('Active power',P,'W','User reading, passive sign','Measured')
        if P is not None and S>0:
            if abs(P)>S*(1+1e-8): note('Invalid','Power inconsistent with apparent power',f'|P|={abs(P):g} W > S={S:g} VA','Check units and simultaneous readings.')
            else:
                add('Power factor magnitude',abs(P)/S,'','|P|/S')
                if Q is None and d.get('reactive_direction') in ('Inductive','Capacitive'):
                    Q=math.sqrt(max(S*S-P*P,0))*(1 if d['reactive_direction']=='Inductive' else -1)
                    add('Reactive power',Q,'var','Signed sqrt(S² - P²) under stated balance')
        if R is not None: add('Stator copper loss',3*R*ip*ip,'W','3 Rs Iphase²')
    else:
        if R is not None and im is not None and conn=='Y': add('Stator copper loss',R*sum(a*a for a in i),'W','Rs (Ia² + Ib² + Ic²), same phase resistance')
        if P is not None: add('Active power',P,'W','User reading, passive sign','Measured')
        if vm is not None and im is not None: note('Info','Balanced formulas withheld','Balanced sinusoidal operation must be confirmed and phase magnitudes equal.','Use synchronized phase voltage/current recordings for unbalanced power.')
    if P is not None and ((mode=='Motor' and P<0) or (mode=='Generator' and P>0)):
        note('Invalid','Active power sign disagrees with mode',f'Passive sign P={P:g} W, mode={mode}.','Check current sensor direction and operating mode.')
    if Q is not None and val('reactive_var') is not None: add('Reactive power',Q,'var','User reading, passive sign','Measured')
    for k,label in [('voltage_negative_pct','Voltage negative sequence'),('current_negative_pct','Current negative sequence')]:
        a=val(k);add(label,a,'%','100 |negative sequence| / |positive sequence|')
        if a is not None and a>threshold: note('Abnormal',label,f'{a:.2f}% > screening limit {threshold:g}%.','Supports asymmetry; does not uniquely locate a fault.')
    if family=='Synchronous':
        add('Speed if synchronized',ns,'rpm','60 f / pole pairs; conditional on rotor synchronism','Estimated')
    if family=='Asynchronous':
        add('Actual slip',None,'','Requires speed or identifiable electrical circuit fit')
        if ns and val('rated_speed') is not None: add('Nameplate slip',1-val('rated_speed')/ns,'','(ns - rated speed)/ns; not actual slip')
    if vm is None or im is None:
        note('Info','Insufficient electrical data','Complete three line voltage and three line current RMS readings for magnitude screening.','Unentered values are unknown, never assumed healthy.')
    elif not any(x['level'] in ('Abnormal','Invalid') for x in findings):
        note('Info','No abnormality established','Available indicators have not exceeded the selected screening limit.','Not proof of healthy operation; data may be insufficient.')
    return results,findings

def fit_slip(v_phase, i_phase, active_W, rs,xs,rr,xr,rm,xm,f,p,mode='Motor'):
    from scipy.optimize import minimize_scalar
    if mode not in ('Motor','Generator') or p!=int(p): raise ValueError('Motor or generator and integer pole pairs required.')
    if min(v_phase,i_phase,f,p,rs,xs,rr,xr,rm,xm)<=0: raise ValueError('Positive circuit parameters and measured voltage/current required.')
    if (mode=='Motor' and active_W<=0) or (mode=='Generator' and active_W>=0): raise ValueError('Active power sign conflicts with operation.')
    def point(s):
        zm=1/(1/rm+1/(1j*xm)); zr=complex(rr/s,xr) if s else None
        zp=1/(1/zm+1/zr) if zr else zm; I=v_phase/(complex(rs,xs)+zp); return abs(I),3*v_phase*I.real
    def obj(s):
        a,b=point(s);return ((a-i_phase)/i_phase)**2+((b-active_W)/abs(active_W))**2
    bounds=(-1.,-1e-7) if mode=='Generator' else (1e-7,1.)
    grid=np.linspace(*bounds,1001); y=np.array([obj(s) for s in grid]); k=int(y.argmin())
    if k==0 or k==len(grid)-1: raise ValueError('Best slip is at search boundary; estimation withheld.')
    fit=minimize_scalar(obj,bounds=(grid[k-1],grid[k+1]),method='bounded')
    if not fit.success or fit.fun>.01: raise ValueError('Circuit does not explain the electrical readings within 10% combined residual.')
    alternatives=grid[(y<fit.fun+.001)&(abs(grid-fit.x)>.05)]
    if len(alternatives): raise ValueError('Slip is not well identified by these measurements.')
    return dict(slip=float(fit.x),speed_rpm=60*f/p*(1-fit.x),relative_residual=float(np.sqrt(fit.fun)))
