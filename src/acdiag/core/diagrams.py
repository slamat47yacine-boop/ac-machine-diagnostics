# Copyright (c) 2026 slamat47yacine-boop | AC Machine Diagnostics
"""Boughrara, AC Electrical Machines, synchronous diagrams section 6,
and asynchronous circle chapter. Per-phase RMS, outward generator current."""
import numpy as np
from scipy.optimize import brentq

def phase(v,i,connection):
    if connection not in ('Y','Delta'): raise ValueError('Choose Y or Delta')
    return (v/np.sqrt(3),i) if connection=='Y' else (v,i/np.sqrt(3))

def circle(v, i0,p0, vsc,isc,psc,rs,connection):
    """Approximate fixed magnetizing current; no-load + blocked-rotor point.
    Scale locked test at fixed frequency, linear impedance, no saturation.
    Solve circle center on imaginary-axis line from no-load point."""
    if min(v,vsc,isc,i0)<=0 or min(p0,psc,rs)<0: raise ValueError('Positive test voltages/currents; nonnegative powers/resistance.')
    vp,i0=phase(v,i0,connection); vb,ib=phase(vsc,isc,connection)
    a0=p0/(3*vp); ab=psc/(3*vb)
    if a0>i0 or ab>ib: raise ValueError('Test active power exceeds apparent power.')
    A=complex(a0,-np.sqrt(i0*i0-a0*a0))
    B=complex(ab,-np.sqrt(ib*ib-ab*ab))*vp/vb
    diff=B-A
    if diff.real<=0 or diff.imag>=0: raise ValueError('Test points incompatible with approximate circle model.')
    radius=abs(diff)**2/(-2*diff.imag); center=A-1j*radius
    xeq=vp/(2*radius); req=vp*(1/diff).real; rr=req-rs
    if rr<=0: raise ValueError('Estimated rotor resistance is non-positive; check test data and resistance.')
    s=np.linspace(0,1,401); J=np.zeros(len(s),complex); J[1:]=vp/(rs+rr/s[1:]+1j*xeq); I=A+J
    P=3*vp*I.real; Q=-3*vp*I.imag; pag=np.zeros(len(s)); pag[1:]=3*abs(J[1:])**2*rr/s[1:]
    converted=pag*(1-s)
    return dict(A=A,B=B,center=center,radius=radius,xeq=xeq,req=req,rr=rr,slip=s,I=I,P=P,Q=Q,pag=pag,converted=converted,
        note='Approximate circuit with fixed no-load branch; constant test voltage scaling at equal frequency. Converted power excludes mechanical/additional loss.')

def monotonic(x,y):
    x=np.asarray(x,float);y=np.asarray(y,float)
    if len(x)<2 or x.shape!=y.shape or not np.isfinite(x).all() or not np.isfinite(y).all() or min(x)<0 or min(y)<0 or np.any(np.diff(x)<=0) or np.any(np.diff(y)<=0):
        raise ValueError('Test curve must have strictly increasing nonnegative excitation and response values.')
    return x,y

def interp(x,y,value):
    if value<x[0]-1e-10 or value>x[-1]+1e-10: raise ValueError('Value outside measured curve; no extrapolation.')
    return float(np.interp(value,x,y))

def synchronous_reactance(occ,scc, excitation,rs):
    a,b=monotonic(*occ); c,d=monotonic(*scc)
    E=interp(a,b,excitation); I=interp(c,d,excitation)
    if I<=0 or E/I<=rs: raise ValueError('Invalid open/short circuit point.')
    return np.sqrt((E/I)**2-rs**2)

def potier_parameters(occ,scc,Jd,Vd,Id):
    """ZPF generator construction: find positive intersection with air-gap line
    translated through (Jd-Jcc,Vd). Rs neglected for parameter identification."""
    J,E=monotonic(*occ); K,I=monotonic(*scc)
    if min(Jd,Vd,Id)<=0: raise ValueError('Positive ZPF test values required.')
    Jcc=interp(I,K,Id); slope=(E[1]-E[0])/(J[1]-J[0]); N=Jd-Jcc
    def g(j): return np.interp(j,J,E)-Vd-slope*(j-N)
    lo=max(J[0],N);hi=min(J[-1],Jd)
    if hi<=lo: raise ValueError('ZPF construction outside OCC range.')
    grid=np.unique(np.r_[lo,J[(J>lo)&(J<hi)],hi]); roots=[]
    for l,h in zip(grid[:-1],grid[1:]):
        if g(l)*g(h)<0: roots.append(brentq(g,l,h))
        elif abs(g(l))<1e-8: roots.append(l)
    if abs(g(hi))<1e-8: roots.append(hi)
    roots=[r for r in sorted(set(roots)) if 0<Jd-r and interp(J,E,r)>Vd]
    if len(roots)!=1: raise ValueError('No unique physical Potier intersection; verify OCC linear segment and ZPF/SCC tests.')
    jr=roots[0]; er=interp(J,E,jr)
    return dict(alpha=(Jd-jr)/Id,leakage=(er-Vd)/Id,Jcc=Jcc,Jr=jr,Er=er,Jd=Jd,Vd=Vd,N=N,slope=slope)

def phasor(method,v,i,pf,rs,xs,xd,xq,leakage,alpha,connection,mode,reactive='Inductive',occ=None):
    """I is outward generator current or inward motor current converted to
    outward. Reactive describes selected mode voltage-current lag or lead."""
    if mode not in ('Motor','Generator','Compensator') or reactive not in ('Inductive','Capacitive') or v<=0: raise ValueError('Positive voltage, valid operating mode and current angle required.')
    if min(v,i,rs,xs,xd,xq,leakage,alpha)<0 or not 0<=pf<=1: raise ValueError('Nonnegative magnitudes and PF in [0,1].')
    V,I=phase(v,i,connection); V=complex(V)
    I=I*np.exp((-1 if reactive=='Inductive' else 1)*1j*np.arccos(pf))
    if mode in ('Motor','Compensator'): I=-I
    A=V+rs*I
    vectors=[('V',0j,V),('Rs I',V,A)]
    excitation=None
    if method=='Behn-Eschenburg':
        E=A+1j*xs*I;vectors.append(('jXs I',A,E))
    elif method=='Kapp':
        T=A+1j*xq*I
        if abs(T)<1e-10: raise ValueError('Undefined direct axis.')
        u=T/abs(T); Id=-float((I/u).imag); E=T+(xd-xq)*Id*u
        if (E/u).real<=0: raise ValueError('Operating point incompatible with direct-axis solution.')
        vectors.extend([('jXq I',A,T),('(Xd-Xq) Id',T,E)])
    elif method in ('Potier','Blondel'):
        if occ is None: raise ValueError('Import OCC: excitation_A, emf_phase_V, measured at constant rated speed.')
        J,C=monotonic(*occ); Er=A+1j*leakage*I;vectors.append(('jXl I',A,Er))
        if method=='Potier':
            if abs(Er)<1e-10: raise ValueError('Undefined resultant EMF direction.')
            Jr=interp(C,J,abs(Er))*Er/abs(Er); Jvec=Jr+1j*alpha*I
            excitation=abs(Jvec); E=interp(J,C,excitation)*Jvec/abs(Jvec) if excitation else 0j
        else:
            T=A+1j*xq*I
            if xq<leakage or abs(T)<1e-10: raise ValueError('Require Xq >= leakage reactance and a defined EMF axis.')
            u=T/abs(T); Id=-float((I/u).imag); elr=float((Er/u).real)
            excitation=interp(C,J,elr)+alpha*Id
            E=interp(J,C,excitation)*u;vectors.append(('Longitudinal resultant',0j,elr*u))
    else: raise ValueError('Unsupported method')
    vectors.append(('E (internal)',0j,E))
    return dict(E=E,I=I,V=V,excitation_A=excitation,angle_deg=float(np.degrees(np.angle(E))),vectors=vectors,
                active_W=float(-3*(V*np.conj(I)).real),reactive_var=float(-3*(V*np.conj(I)).imag))

def field_mmf(theta,angle,p,amps,phases=(0,-120,-240), rotor=0., rotor_angle=0.):
    """Dimensionless fundamental winding-function stator + optional rotor contribution.
    amps normalized to common reference current. Rotor amplitude is a user assumption."""
    theta=np.asarray(theta,float);k=np.arange(3)*2*np.pi/3
    amps=np.asarray(amps,float)
    return (2/3)*np.sum(amps[:,None]*np.cos(angle+np.deg2rad(phases))[:,None]*np.cos(p*theta[None,:]-k[:,None]),axis=0)+rotor*np.cos(p*theta-rotor_angle)
