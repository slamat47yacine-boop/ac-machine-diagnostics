# Copyright (c) 2026 slamat47yacine-boop | AC Machine Diagnostics
"""Balanced steady-state characteristics; passive electrical sign convention."""
import math
import numpy as np
import pandas as pd

EQUATIONS = 'ns=60f/p; s=(ns-n)/ns; S=3 V I*; Pag=3|Ir|² Rr/s; Tem=Pag/omega_s; Pconv=(1-s)Pag; synchronous I=(V-E exp(-j delta))/(Rs+jXs); Tconv=Pconv/omega_s.'

def sweep(kind, voltage, frequency, poles, connection, rs, xs, rr, xr, rm, xm, emf, start, stop, count=201):
    if min(voltage,frequency,poles,rs,xs)<=0 or poles!=int(poles): raise ValueError('Positive voltage, frequency, integer pole pairs and impedances required')
    if kind=='Induction' and min(rr,xr,rm,xm)<=0: raise ValueError('Positive induction circuit parameters required')
    if kind=='Synchronous' and emf<0: raise ValueError('EMF must be nonnegative')
    ns=60*frequency/poles; omega=ns*math.pi/30; v=voltage/math.sqrt(3) if connection=='Y' else voltage
    rows=[]
    for x in np.linspace(start,stop,count):
        if kind=='Induction':
            s=x; n=ns*(1-s); zm=1/(1/rm+1/(1j*xm)); zr=complex(rr/s,xr) if s else None
            zp=1/(1/zm+1/zr) if zr else zm; i=v/(complex(rs,xs)+zp); gap=v-i*complex(rs,xs); ir=gap/zr if zr else 0j
            pag=3*abs(ir)**2*rr/s if s else 0.; conv=(1-s)*pag; core=3*abs(gap)**2/rm; rotor=s*pag; torque=pag/omega; delta=np.nan
        else:
            delta=x; s=0.; n=ns; e=emf*np.exp(-1j*np.deg2rad(delta)); i=(v-e)/complex(rs,xs); conv=3*(e*i.conjugate()).real; torque=conv/omega; core=np.nan; rotor=np.nan
        power=3*v*i.conjugate(); apparent=abs(power); copper=3*rs*abs(i)**2
        rows.append(dict(slip=s,angle_deg=delta,speed_rpm=n,voltage_V=voltage,current_A=abs(i)*(math.sqrt(3) if connection!='Y' else 1),active_W=power.real,reactive_var=power.imag,apparent_VA=apparent,power_factor=power.real/apparent if apparent else np.nan,torque_Nm=torque,converted_W=conv,stator_loss_W=copper,rotor_loss_W=rotor,core_loss_W=core))
    return pd.DataFrame(rows)

def measured(path, frequency, poles):
    d=pd.read_excel(path) if str(path).lower().endswith('.xlsx') else pd.read_csv(path)
    d=d.apply(pd.to_numeric,errors='coerce'); estimated=pd.DataFrame(index=d.index)
    if 'speed_rpm' in d: estimated['slip']=1-d.speed_rpm/(60*frequency/poles)
    if {'active_W','reactive_var'}<=set(d):
        estimated['apparent_VA']=np.hypot(d.active_W,d.reactive_var); estimated['power_factor']=d.active_W/estimated.apparent_VA.replace(0,np.nan)
    if {'torque_Nm','speed_rpm'}<=set(d): estimated['shaft_W']=d.torque_Nm*d.speed_rpm*math.pi/30
    return d,estimated

def salient_sweep(voltage,frequency,poles,connection,rs,xd,xq,emf,start,stop,count=201):
    """Unsaturated salient-pole two-reactance model; passive current."""
    if min(voltage,frequency,poles,xd,xq)<=0 or rs<0 or emf<0:raise ValueError('Positive voltage, frequency and reactances required.')
    v=voltage/math.sqrt(3) if connection=='Y' else voltage
    ns=60*frequency/poles;omega=ns*math.pi/30
    rows=[]
    for delta in np.linspace(start,stop,count):
        u=np.exp(-1j*np.deg2rad(delta))
        w=v/u-emf
        a,b=np.linalg.solve([[rs,-xd],[xq,rs]],[w.real,w.imag])
        i=(a+1j*b)*u;S=3*v*np.conj(i);loss=3*rs*abs(i)**2;conv=S.real-loss
        rows.append(dict(angle_deg=delta,slip=0.,speed_rpm=ns,voltage_V=voltage,current_A=abs(i)*(1 if connection=='Y' else math.sqrt(3)),active_W=S.real,reactive_var=S.imag,apparent_VA=abs(S),power_factor=S.real/abs(S) if abs(S) else np.nan,stator_loss_W=loss,converted_W=conv,torque_Nm=conv/omega))
    return pd.DataFrame(rows)
