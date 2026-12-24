# Copyright (c) 2026 slamat47yacine-boop | AC Machine Diagnostics
"""Active-candidate equation comparisons; no database rows are model inputs."""
import math
import numpy as np
import pandas as pd
from .characteristics import sweep, salient_sweep
from .diagrams import circle, phasor

def number(x):
    try:
        z=float(x)
        return z if math.isfinite(z) else None
    except (ValueError, TypeError):
        return None

def positive(*xs):
    return all(x is not None and x>0 for x in xs)

def augment(df, connection):
    if df is None: return None
    df=df.copy()
    if {'active_W','reactive_var','current_A'} <= set(df):
        ip=df.current_A if connection=='Y' else df.current_A/np.sqrt(3)
        denominator=3*(ip.where(ip>0)**2)
        df['terminal_r']=df.active_W/denominator
        df['terminal_x']=df.reactive_var/denominator
        df['terminal_z']=np.hypot(df.terminal_r,df.terminal_x)
    return df

def internal_emf(d,v,occ,ideal=False):
    """Open-circuit E from field current, or an identified/estimated case EMF."""
    field=number(d.get('rated_field_A' if ideal else 'field_A'))
    if occ is not None and field is not None and occ[0][0]<=field<=occ[0][-1]:
        return float(np.interp(field,*occ))
    # If nominal excitation is not known, use the active case's EMF.
    if ideal:
        return internal_emf(d,v,occ,False)
    if number(v.get('emf')) is not None:
        return v['emf']
    # Saturated operation: use the appropriate identified phasor to estimate E.
    sal=d.get('rotor')=='Salient pole'
    method='Blondel' if sal else 'Potier'
    required=['voltage_V','current_A','pf','rs','leakage','alpha','reactive_var']+(['xq'] if sal else [])
    if occ is not None and all(number(v.get(k)) is not None for k in required):
        reactive='Inductive' if (v['reactive_var']<=0 if d['mode']=='Generator' else v['reactive_var']>=0) else 'Capacitive'
        try:
            result=phasor(method,v['voltage_V'],v['current_A'],v['pf'],v['rs'],0,0,v.get('xq',0),v['leakage'],v['alpha'],d['connection'],d['mode'],reactive,occ)
            return abs(result['E'])
        except ValueError:
            pass
    return None

def model_curves(d, cm, occ=None):
    """Return nominal balanced reference and candidate parameter-model sweeps.

    Reference uses candidate's rated supply and identified parameters. It is
    not an independently verified healthy model. Candidate uses observed
    voltage and candidate EMF. Both are equations, never measured curves.
    """
    v=cm['values'];family=d.get('family');mode=d.get('mode')
    f=number(d.get('frequency'));p=number(d.get('pole_pairs'));conn=d.get('connection')
    rated=number(v.get('rated_V'));actual=number(v.get('voltage_V'))
    sal=d.get('rotor')=='Salient pole';sat=d.get('saturation')=='Saturated'
    notes=[]
    if not positive(f,p) or int(p)!=p or conn not in ('Y','Delta'):
        return None,None,'Enter frequency, pole pairs and connection in Main.'
    if not cm['balanced'] and not any(v.get(k) is not None for k in ('rs','xs','xd','xq')):
        return None,None,'Enter identified electrical parameters; an unbalanced reading alone cannot identify a model.'
    invalid=any(a['level']=='Invalid' for a in cm['findings'])
    rs=number(v.get('rs'))
    if family=='Asynchronous':
        lo,hi=(-.2,0.) if mode=='Generator' else (0.,1.)
        params=[number(v.get(k)) for k in ('rs','xs','rr','xr','rm','xm')]
        if positive(*params):
            def build(u,ideal):
                return sweep('Induction',u,f,p,conn,*params,0,lo,hi)
        else:
            vals=[number(d.get(k)) for k in ('v0','i0','p0','vsc','isc','psc')]
            tf=number(d.get('test_frequency'))
            if (mode!='Motor' or rs is None or rs<0 or tf!=f or
                    any(x is None for x in vals)):
                return None,None,'A complete induction equivalent circuit or same-frequency motor no-load/blocked-rotor tests and Rs is required.'
            try: c=circle(*vals,rs,conn)
            except ValueError as exc: return None,None,str(exc)
            def build(u,ideal):
                ratio=u/vals[0];slip=c['slip'];P=c['P']*ratio**2;Q=c['Q']*ratio**2;S=np.hypot(P,Q)
                return pd.DataFrame(dict(slip=slip,speed_rpm=60*f/p*(1-slip),voltage_V=u,current_A=np.abs(c['I'])*ratio*(1 if conn=='Y' else np.sqrt(3)),active_W=P,reactive_var=Q,apparent_VA=S,power_factor=np.divide(P,S,out=np.zeros_like(P),where=S>0),torque_Nm=c['pag']*ratio**2/(2*np.pi*f/p),converted_W=c['converted']*ratio**2,rotor_loss_W=c['pag']*slip*ratio**2))
            notes.append('Approximate circle circuit, linear voltage scaling.')
    elif family=='Synchronous':
        if mode not in ('Motor','Generator','Compensator'):
            return None,None,'Select a valid synchronous operating mode.'
        lo,hi=(-90.,0.) if mode=='Generator' else (0.,90.)
        reactances=[number(v.get(k)) for k in (('xd','xq') if sal else ('xs',))]
        if rs is None or rs<0 or not positive(*reactances):
            return None,None,'Enter Rs and the correct identified synchronous reactance(s).'
        e_actual=internal_emf(d,v,occ,False)
        e_rated=internal_emf(d,v,occ,True)
        if e_actual is None and e_rated is None:
            return None,None,'Enter identified phase EMF or field current with compatible OCC; no invented excitation.'
        def build(u,ideal):
            e=e_rated if ideal else e_actual
            if e is None:return None
            if sal:return salient_sweep(u,f,p,conn,rs,*reactances,e,lo,hi)
            if rs<=0: raise ValueError('Single-reactance sweep requires positive Rs.')
            return sweep('Synchronous',u,f,p,conn,rs,reactances[0],1,1,1,1,e,lo,hi)
        if sat:notes.append('Fixed-reactance saturated approximation at fixed excitation, not a nonlinear saturation solution.')
        if number(d.get('rated_field_A')) is None:notes.append('Reference uses case excitation when rated excitation is absent.')
        if mode=='Compensator':notes.append('Angle sweep illustrates the electrical model, not a control simulation.')
    else:
        return None,None,'Choose an active machine family.'
    ref=candidate=None
    if positive(rated):
        try:ref=build(rated,True)
        except (ValueError,ArithmeticError,np.linalg.LinAlgError) as exc:notes.append('Nominal curve unavailable: '+str(exc))
    else:notes.append('Rated voltage absent: nominal curve withheld.')
    if positive(actual) and cm['balanced'] and not invalid:
        try:candidate=build(actual,False)
        except (ValueError,ArithmeticError,np.linalg.LinAlgError) as exc:notes.append('Candidate curve unavailable: '+str(exc))
    else:notes.append('Candidate balanced curve withheld: compatible operating voltage/balance required.')
    notes.append('Blue = rated-supply equation reference; orange dashed = active-candidate equation model. Both use candidate circuit, not database or measured healthy curves.')
    return augment(ref,conn),augment(candidate,conn),' '.join(notes)

def case_scope(d):
    return tuple(str(d.get(k,'')) for k in ('machine_id','family','mode','connection','frequency','pole_pairs','rotor','network','saturation','phase_system','sequence'))
