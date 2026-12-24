# Copyright (c) 2026 slamat47yacine-boop | AC Machine Diagnostics
"""Time-domain plots and model waveforms, independent of the desktop GUI."""
from __future__ import annotations
import math
import numpy as np
import pandas as pd

TIME='time_s'
PHASE_V=('v_a_V','v_b_V','v_c_V')
PHASE_I=('i_a_A','i_b_A','i_c_A')

def normalize_time_series(frame):
    """Validate time and preserve unknown numeric channels, gaps and source order."""
    d=frame.copy();d.columns=[str(c).strip() for c in d.columns]
    if d.columns.duplicated().any():raise ValueError('Time-series headers must be unique.')
    if TIME not in d:raise ValueError('A time series needs a time_s column in seconds.')
    t=pd.to_numeric(d[TIME],errors='coerce').to_numpy(float)
    if len(t)<2 or not np.isfinite(t).all() or np.any(np.diff(t)<=0):
        raise ValueError('Provide at least two finite, strictly increasing time samples in seconds.')
    out=pd.DataFrame({TIME:t})
    for c in d.columns:
        if c==TIME:continue
        x=pd.to_numeric(d[c],errors='coerce').replace([np.inf,-np.inf],np.nan)
        if x.notna().any():out[c]=x.to_numpy(float)
    if len(out.columns)<2:raise ValueError('No numeric data channels in this time series.')
    return out

def recorded_waveform(t,v,i):
    """Already confirmed synchronous phase voltage/current recordings."""
    t=np.asarray(t,float);v=np.asarray(v,float);i=np.asarray(i,float)
    if v.shape!=(len(t),3) or i.shape!=(len(t),3) or not np.isfinite(v).all() or not np.isfinite(i).all():
        raise ValueError('Need synchronized three-phase voltage and current channels.')
    d=pd.DataFrame({TIME:t,**dict(zip(PHASE_V,v.T)),**dict(zip(PHASE_I,i.T))})
    d['instantaneous_P_W']=np.sum(v*i,axis=1)
    return normalize_time_series(d)

def fundamental_waveform(t,f,v_phase=None,i_phase=None,lag=None,origin=0.,sequence='Direct'):
    """Ideal sinusoidal winding waveforms, always model estimates, not sensor traces.

    lag is passive voltage-current angle (rad); a separate current-only waveform
    can be generated with arbitrary phase origin when angle is unavailable.
    """
    t=np.asarray(t,float)
    if f<=0 or not math.isfinite(f):raise ValueError('Positive frequency required.')
    angles=np.arange(3)*(-2*np.pi/3 if sequence!='Inverse' else 2*np.pi/3)
    omega=2*np.pi*f*(t-t[0])[:,None]+angles+origin
    d=pd.DataFrame({TIME:t})
    if v_phase is not None:
        if v_phase<0:raise ValueError('RMS voltage cannot be negative.')
        d[list(PHASE_V)]=math.sqrt(2)*v_phase*np.cos(omega)
    if i_phase is not None:
        if i_phase<0:raise ValueError('RMS current cannot be negative.')
        # When voltage and current are present but lag is unknown, do not invent
        # a relative current angle (nor instantaneous power).
        if lag is not None or v_phase is None:d[list(PHASE_I)]=math.sqrt(2)*i_phase*np.cos(omega-(lag or 0.))
    if all(k in d for k in (*PHASE_V,*PHASE_I)):
        d['instantaneous_P_W']=(d[list(PHASE_V)].to_numpy()*d[list(PHASE_I)].to_numpy()).sum(axis=1)
    return normalize_time_series(d)

def balanced_operating_estimates(frame,frequency=None,pole_pairs=None,mode='Motor',reactive='Unknown'):
    """Derive additional channels from confirmed simultaneous balanced RMS rows.

    Never overwrites imported columns. Rowwise unknowns stay NaN. No fabricated
    time dynamics are created by these equations.
    """
    d=normalize_time_series(frame);out=pd.DataFrame({TIME:d[TIME]})
    available={k:d[k].astype(float) for k in d if k!=TIME}
    def add(k,v):
        if k not in available:
            s=pd.Series(v,index=d.index,dtype=float).replace([np.inf,-np.inf],np.nan)
            if s.notna().any():available[k]=s;out[k]=s
    def has(*k):return all(x in available for x in k)
    def get(k):return available[k]
    psign=1 if mode=='Motor' else -1 if mode=='Generator' else None
    qsign={'Inductive':1,'Capacitive':-1}.get(reactive)
    for _ in range(4):
        if has('voltage_V','current_A'):add('apparent_VA',math.sqrt(3)*get('voltage_V').where(get('voltage_V')>=0)*get('current_A').where(get('current_A')>=0))
        if has('active_W','reactive_var'):add('apparent_VA',np.hypot(get('active_W'),get('reactive_var')))
        if has('apparent_VA','active_W'):
            S=get('apparent_VA');P=get('active_W')
            add('power_factor',P/S.where(S>0))
            if qsign:add('reactive_var',qsign*np.sqrt((S*S-P*P).where(S*S>=P*P)))
        if has('apparent_VA','pf') and psign:
            pf=get('pf').where(get('pf').between(0,1));add('active_W',psign*get('apparent_VA')*pf)
        if has('apparent_VA','voltage_V'):add('current_A',get('apparent_VA')/(math.sqrt(3)*get('voltage_V').where(get('voltage_V')>0)))
        if has('apparent_VA','current_A'):add('voltage_V',get('apparent_VA')/(math.sqrt(3)*get('current_A').where(get('current_A')>0)))
    if has('speed_rpm') and frequency and pole_pairs and frequency>0 and pole_pairs>0:add('slip',1-get('speed_rpm')/(60*frequency/pole_pairs))
    # Shaft torque is specifically labelled, not electromagnetic torque.
    if has('speed_rpm','shaft_torque_Nm'):add('shaft_W',get('speed_rpm')*get('shaft_torque_Nm')*math.pi/30)
    return out
