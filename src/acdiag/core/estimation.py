# Copyright (c) 2026 slamat47yacine-boop | AC Machine Diagnostics
"""Shared, auditable electrical case model. Never overwrites entered data."""
from __future__ import annotations
import math
from .diagrams import circle, potier_parameters, phasor
from .electrical import fit_slip, imbalance
from .characteristics import sweep

# Input fields in the experimental and nameplate tabs.
EXTRA_KEYS = ('flux','rated_power_W','rated_power_kind','rated_pf','rated_pf_type','rated_field_A','rated_apparent_VA','rated_efficiency','source','conditions','speed_rpm','apparent_VA','shaft_W','shaft_torque_Nm','field_A','terminal_r','terminal_x','terminal_z','dc_r_line','dc_voltage','dc_current','test_frequency','i0','p0','v0','isc','psc','vsc','occ_E','scc_I','test_excitation','slip_V','slip_I_min','slip_I_max','xs','xd','xq','rr','xr','rm','xm','emf','leakage','alpha','Jd','Vd','Id','parameter_unit','model_role','use_rated_V','use_rated_PF','test_circuit_model','leakage_split')
INFO = {
 'voltage_V':('Representative line voltage','V'), 'current_A':('Representative line current','A'),
 'phase_V':('Winding phase voltage','V'), 'phase_I':('Winding phase current','A'),
 'active_W':('Active power P','W'), 'reactive_var':('Reactive power Q (signed)','var'), 'Q_abs':('Reactive power magnitude |Q|','var'),
 'apparent_VA':('Apparent power S','VA'), 'pf':('Power factor magnitude',''), 'angle_deg':('Passive current lag angle','deg'),
 'terminal_z':('Terminal impedance |Z|','ohm'), 'terminal_r':('Terminal equivalent R','ohm'), 'terminal_x':('Terminal equivalent X','ohm'),
 'rs':('Stator winding resistance Rs','ohm'), 'xs':('Stator / synchronous reactance Xs','ohm'), 'xd':('Direct-axis reactance Xd','ohm'), 'xq':('Quadrature-axis reactance Xq','ohm'),
 'rr':('Referred rotor resistance Rr′','ohm'), 'xr':('Referred rotor reactance Xr′','ohm'), 'rm':('Core-loss branch Rm','ohm'), 'xm':('Magnetizing branch Xm','ohm'),
 'emf':('Internal phase EMF','V'), 'leakage':('Potier leakage reactance','ohm'), 'alpha':('Armature reaction coefficient','A/A'),
 'R_locked':('Locked-rotor equivalent R','ohm'), 'X_locked':('Locked-rotor equivalent X','ohm'), 'Z_locked':('Locked-rotor equivalent |Z|','ohm'),
 'R0':('No-load equivalent parallel R0','ohm'), 'X0':('No-load equivalent parallel X0','ohm'),
 'circle_rr':('Circle-model rotor resistance','ohm'), 'circle_x':('Circle-model series reactance','ohm'),
 'speed_rpm':('Actual / estimated rotor speed','rpm'), 'slip':('Actual / estimated slip',''), 'ns':('Synchronous speed','rpm'),
 'load_angle_deg':('Model rotor angle (motor positive)','deg'), 'stator_loss_W':('Stator copper loss','W'),
 'rotor_loss_W':('Rotor copper loss','W'), 'core_loss_W':('Core / effective no-load branch loss','W'), 'converted_W':('Converted electromagnetic power','W'),
 'torque_Nm':('Electromagnetic torque','N m'), 'shaft_W':('Shaft power (magnitude)','W'), 'shaft_torque_Nm':('Shaft torque (magnitude)','N m'),
 'efficiency':('Efficiency (when shaft power known)','%'), 'field_A':('Field current','A'),
 'rated_S':('Rated apparent power','VA'), 'rated_P':('Rated electrical active power magnitude','W'),
 'rated_Q':('Rated reactive power (signed)','var'), 'rated_I':('Rated line current','A'), 'rated_V':('Rated line voltage','V'), 'rated_pf':('Rated PF magnitude',''), 'base_Z':('Winding impedance base','ohm'),
}
MODEL_PARAMS=('rs','xs','xd','xq','rr','xr','rm','xm','emf','leakage','alpha')
def value(d,k):
    raw=d.get(k)
    if raw is None or str(raw).strip()=='': return None
    s=str(raw).strip()
    if ',' in s and '.' not in s and s.count(',')==1:
        s=s.replace(',','.')
    try:x=float(s)
    except (TypeError,ValueError):raise ValueError(f'{k}: enter a valid number or leave blank.')
    if not math.isfinite(x):raise ValueError(f'{k}: must be finite.')
    return 0.0 if x==0.0 else x

def estimate(d,occ=None,scc=None):
    if d.get('phase_system','Three-phase')!='Three-phase':raise ValueError('Electrical estimation currently requires a three-phase system.')
    family=d.get('family','Asynchronous'); mode=d.get('mode','Motor'); conn=d.get('connection','Y')
    if conn not in ('Y','Delta'):raise ValueError('Select Y or Delta.')
    phase_v_factor=1/math.sqrt(3) if conn=='Y' else 1.
    phase_i_factor=1. if conn=='Y' else 1/math.sqrt(3)
    vv=[value(d,k) for k in ('va','vb','vc')]; ii=[value(d,k) for k in ('ia','ib','ic')]
    f,p=value(d,'frequency'),value(d,'pole_pairs')
    for k in ('rated_voltage','rated_current','rated_power_W','rated_apparent_VA','rated_field_A','field_A','terminal_z','dc_r_line','dc_voltage','dc_current','test_frequency','v0','i0','p0','vsc','isc','psc','occ_E','scc_I','test_excitation','slip_V','slip_I_min','slip_I_max','speed_rpm','shaft_W','shaft_torque_Nm','apparent_VA',*MODEL_PARAMS):
        n=value(d,k)
        if n is not None and n<0:raise ValueError(k+': nonnegative magnitude required.')
    if any(n is not None and n<0 for n in vv+ii):raise ValueError('RMS magnitudes cannot be negative.')
    for k in ('pf','rated_pf','rated_efficiency'):
        n=value(d,k)
        if n is not None and not 0<=n<=1:raise ValueError(k+': use a fraction between 0 and 1.')
    if f is not None and f<=0 or p is not None and (p<1 or int(p)!=p):raise ValueError('Positive frequency and integer pole pairs required.')
    values={};origins={};basis={};findings=[];warnings=set()
    def get(k): return values.get(k)
    def have(*ks):return all(get(k) is not None for k in ks)
    def pos(k):return get(k) is not None and get(k)>0
    def note(level,title,evidence,limitation):
        if title not in warnings:findings.append(dict(level=level,title=title,evidence=evidence,limitation=limitation));warnings.add(title)
    def put(k,v,why,origin='Estimated'):
        if v is None or not math.isfinite(v):return
        v=float(v)
        if v==0.0:v=0.0
        if k not in values:values[k]=v;origins[k]=origin;basis[k]=why
        elif abs(v-values[k])>max(1e-7,.03*max(abs(v),abs(values[k]))):
            # Suppress redundant conflicts from alternate algebra after a primary mismatch.
            if origins[k] in ('Measured','Rated','Entered parameter','Calculated from readings','Test-derived','Illustrative','Recording input','User estimate') and (origin not in ('Rated','Entered parameter') or origin=='Test-derived'):
                note('Invalid',f'Inconsistent {INFO.get(k,(k,))[0]}',f'Entered/derived {values[k]:.5g} versus {v:.5g} from {why}.','3% consistency check; check units and simultaneous operating conditions. Entered value retained.')
    source={'Illustrative example':'Illustrative','Estimated':'User estimate','Experimental recording':'Recording input'}.get(d.get('origin'),'Measured')
    for k in ('active_W','reactive_var','pf','apparent_VA','terminal_r','terminal_x','terminal_z','speed_rpm','shaft_W','shaft_torque_Nm','field_A'):put(k,value(d,k),'User-entered case value',source)
    for k,src in [('rated_V','rated_voltage'),('rated_I','rated_current'),('rated_pf','rated_pf'),('rated_S','rated_apparent_VA')]:put(k,value(d,src),'Nameplate value','Rated')
    rated_p=value(d,'rated_power_W')
    if d.get('rated_power_kind')=='Electrical active power':put('rated_P',rated_p,'Nameplate electrical active power magnitude','Rated')
    elif d.get('rated_power_kind')=='Shaft output (motor)' and mode=='Motor':
        eta=value(d,'rated_efficiency')
        if rated_p is not None and eta and eta>0:put('rated_P',rated_p/eta,'Rated shaft output / rated efficiency','Estimated rated')
    # Rated values are separate from measurements, never used to fill actual V or I.
    for _ in range(3):
        if have('rated_V','rated_I'):put('rated_S',math.sqrt(3)*get('rated_V')*get('rated_I'),'√3 rated Vline × rated Iline','Estimated rated')
        if pos('rated_V') and have('rated_S'):put('rated_I',get('rated_S')/(math.sqrt(3)*get('rated_V')),'Rated S / (√3 rated Vline)','Estimated rated')
        if pos('rated_I') and have('rated_S'):put('rated_V',get('rated_S')/(math.sqrt(3)*get('rated_I')),'Rated S / (√3 rated Iline)','Estimated rated')
        if have('rated_S','rated_pf'):put('rated_P',get('rated_S')*get('rated_pf'),'Rated S × rated PF','Estimated rated')
        if pos('rated_pf') and have('rated_P'):put('rated_S',get('rated_P')/get('rated_pf'),'Rated P / rated PF','Estimated rated')
        if pos('rated_S') and have('rated_P') and get('rated_P')<=get('rated_S'):put('rated_pf',get('rated_P')/get('rated_S'),'Rated P / rated S','Estimated rated')
    if have('rated_S','rated_P') and get('rated_S')>=get('rated_P') and d.get('rated_pf_type') in ('Inductive','Capacitive'):
        put('rated_Q',math.sqrt(max(get('rated_S')**2-get('rated_P')**2,0))*(1 if d['rated_pf_type']=='Inductive' else -1),'Rated S and P, passive reactive direction','Estimated rated')
    if pos('rated_S') and pos('rated_V'):
        put('base_Z',3*(get('rated_V')*phase_v_factor)**2/get('rated_S'),'3 Vphase,rated² / Srated (winding base)','Estimated rated')
    for k in MODEL_PARAMS:
        n=value(d,k)
        if n is None:continue
        if k in ('rs','xs','xd','xq','rr','xr','rm','xm','leakage') and d.get('parameter_unit')=='Per-unit':
            if not pos('base_Z'):note('Info','Per-unit base missing','Enter rated voltage and rated apparent power or rated current.','Per-unit parameters withheld.');continue
            put(k,n*get('base_Z'),'Entered pu × rated winding impedance base','Entered parameter')
        else:put(k,n,'Entered independent parameter (not inferred from terminal impedance)','Entered parameter')
    rdc=value(d,'dc_r_line');udc,idc=value(d,'dc_voltage'),value(d,'dc_current')
    if rdc is None and udc is not None and idc is not None and idc>0:rdc=udc/idc
    if rdc is not None:put('rs',rdc*(.5 if conn=='Y' else 1.5),'DC line-terminal R × '+('1/2 (Y)' if conn=='Y' else '3/2 (Delta)')+'; identical windings, test temperature','Test-derived')
    if f and p:put('ns',60*f/p,'60 f / pole pairs','Calculated')
    if have('ns','speed_rpm') and pos('ns'):
        put('slip',1-get('speed_rpm')/get('ns'),'(ns − n)/ns','Calculated')
        if family=='Synchronous' and abs(get('slip'))>.01:note('Abnormal','Speed not synchronous',f'Speed residual {100*get("slip"):+.2f}% of synchronous speed.','Confirm speed, pole pairs and operating condition.')
        if family=='Asynchronous' and ((mode=='Motor' and get('slip')<0) or (mode=='Generator' and get('slip')>0)):
            note('Abnormal','Slip sign differs from operating mode',f's = {get("slip"):.5g}.','Confirm operation, frequency and speed.')
    elif family=='Synchronous' and have('ns'):put('speed_rpm',get('ns'),'Conditional on rotor synchronism; not a speed reading','Conditional estimate')
    # Confirmed balanced sinusoid; allow partial readings only under user confirmation.
    def representative(a,k):
        nums=[n for n in a if n is not None]
        if nums:
            v=sum(nums)/len(nums)
            put(k,v,'Mean of '+str(len(nums))+' entered RMS channel(s); '+('all channels measured' if len(nums)==3 else 'partial readings'), 'Calculated from readings' if len(nums)==3 else 'Estimated')
    representative(vv,'voltage_V');representative(ii,'current_A')
    def spread(a):
        x=[n for n in a if n is not None]
        return max((abs(n-sum(x)/len(x)) for n in x),default=0)<=.01*max(sum(x)/len(x) if x else 0,1e-10)
    balanced=bool(d.get('balanced')) and spread(vv) and spread(ii)
    if d.get('balanced') and not balanced:note('Invalid','Balanced model contradicts readings','Available RMS magnitudes differ by more than 1% from their group mean.','Balanced circuit estimates withheld. Use waveform evidence or correct the balance setting.')
    if balanced and not have('voltage_V') and d.get('use_rated_V')=='Yes' and pos('rated_V'):
        put('voltage_V',get('rated_V'),'Explicit assumption: operating voltage equals nameplate rating','Assumed rated')
    if balanced and not have('pf') and d.get('use_rated_PF')=='Yes' and have('rated_pf'):
        put('pf',get('rated_pf'),'Explicit assumption: operating PF equals rated PF','Assumed rated')
    testf=value(d,'test_frequency')
    same_freq=f is not None and testf is not None and abs(f-testf)<1e-6
    # Test parameters are at test frequency only, never silently converted.
    v0,i0,p0=[value(d,k) for k in ('v0','i0','p0')]
    vb,ib,pb=[value(d,k) for k in ('vsc','isc','psc')]
    def test_imp(v,i,pow):
        if not(v and i and pow is not None):return None
        vp,ip=v*phase_v_factor,i*phase_i_factor
        z=vp/ip;r=pow/(3*ip*ip)
        if r>z*(1+1e-8):
            note('Invalid','Experiment power inconsistent','Test active power exceeds apparent power.','Check test voltage, current and total three-phase power.');return None
        return vp,ip,z,r,math.sqrt(max(z*z-r*r,0))
    if family=='Asynchronous':
        a=test_imp(v0,i0,p0)
        if a:
            vp,ip,z,r,x=a; iq=math.sqrt(max(ip*ip-(p0/(3*vp))**2,0))
            if p0>0:put('R0',3*vp*vp/p0,'Parallel equivalent of no-load total power; includes rotational/stator losses','Test-derived')
            if iq>0:put('X0',vp/iq,'No-load reactive branch equivalent (not uniquely Xm)','Test-derived')
        b=test_imp(vb,ib,pb)
        if b:
            for k,v in zip(('Z_locked','R_locked','X_locked'),b[2:]):put(k,v,'Locked rotor test at test frequency: Z=Vph/Iph; R=P/(3Iph²); X=√(Z²−R²)','Test-derived')
        if b and have('rs') and same_freq and d.get('test_circuit_model')=='Approximate test circuit':
            r_br,x_br=get('R_locked'),get('X_locked')
            if r_br>get('rs'):
                put('rr',r_br-get('rs'),'Approximate blocked rotor model: R_locked − Rs; magnetizing branch neglected','Test-derived approx.')
            else:note('Invalid','Blocked rotor R below Rs','R_locked must exceed Rs for the approximate rotor branch.','Check units, connection and experiment conditions.')
            ratio=value(d,'leakage_split')
            if ratio is not None and not 0<ratio<1:raise ValueError('Leakage split must be a fraction strictly between 0 and 1.')
            if have('xs') and 0<=get('xs')<x_br:put('xr',x_br-get('xs'),'Approximate X_locked − Xs','Test-derived approx.')
            elif have('xr') and 0<=get('xr')<x_br:put('xs',x_br-get('xr'),'Approximate X_locked − Xr′','Test-derived approx.')
            elif ratio is not None:
                put('xs',ratio*x_br,'Assumed leakage fraction × X_locked','Test-derived approx.')
                put('xr',(1-ratio)*x_br,'Assumed remaining leakage fraction × X_locked','Test-derived approx.')
            if a and have('xs'):
                vp,ip,z,r,x=a;Ia=p0/(3*vp);I=complex(Ia,-math.sqrt(max(ip*ip-Ia*Ia,0)))
                E=vp-complex(get('rs'),get('xs'))*I
                if abs(E)>1e-8:
                    Y=I/E
                    if Y.real>0:put('rm',1/Y.real,'Lumped no-load conductance after stator drop; includes rotational losses','Test-derived approx.')
                    if Y.imag<0:put('xm',-1/Y.imag,'Approximate no-load magnetizing branch after stator drop','Test-derived approx.')
            note('Info','Approximate test circuit enabled','Blocked-rotor branch neglects magnetizing current; no-load branch lumps rotational and core losses.','Leakage split requires an entered fraction or identified reactance. Do not interpret lumped branch as separated physical losses.')
        if a and b and have('rs') and same_freq:
            try:
                c=circle(v0,i0,p0,vb,ib,pb,get('rs'),conn)
                put('circle_rr',c['rr'],'Approximate constant no-load branch, circle model','Test-derived')
                put('circle_x',c['xeq'],'Circle series reactance; does not identify Xs and Xr separately','Test-derived')
            except ValueError as e:note('Info','Circle model unavailable',str(e),'Review no-load and locked test conditions.')
    else:
        e,i=value(d,'occ_E'),value(d,'scc_I')
        if e is not None and i and have('rs') and same_freq:
            z=e/i
            if z>get('rs'):put('xs',math.sqrt(z*z-get('rs')**2),'Matched-excitation OCC/SCC, phase RMS, √((Eoc/Isc)²−Rs²)','Test-derived')
            else:note('Invalid','OCC/SCC incompatible','Eoc/Isc must exceed stator resistance.','Check phase quantities and matched excitation.')
        u,l,h=[value(d,k) for k in ('slip_V','slip_I_min','slip_I_max')]
        if u and l and h and same_freq and have('rs') and h>=l:
            for k,i in [('xd',l),('xq',h)]:
                z=u/i
                if z>get('rs'):put(k,math.sqrt(z*z-get('rs')**2),'Slip test, constant phase voltage and '+('minimum' if k=='xd' else 'maximum')+' phase current','Test-derived')
        zpf=[value(d,k) for k in ('Jd','Vd','Id')]
        if occ is not None and scc is not None and all(x is not None for x in zpf) and same_freq:
            try:
                r=potier_parameters(occ,scc,*zpf)
                put('alpha',r['alpha'],'Potier triangle from OCC/SCC/ZPF','Test-derived')
                put('leakage',r['leakage'],'Potier triangle from OCC/SCC/ZPF','Test-derived')
            except ValueError as e:note('Info','Potier parameters unavailable',str(e),'Review the measured OCC/SCC and zero-PF test.')
    if (testf is not None or any(value(d,k) is not None for k in ('i0','isc','occ_E','scc_I','slip_V'))) and not same_freq:note('Info','Test frequency not matched','Test parameters are not automatically transferred to operating frequency.','Enter the same verified frequency for the experiments and the operating case.')
    psign=1 if mode=='Motor' else -1 if mode=='Generator' else None
    qsign={'Inductive':1,'Capacitive':-1}.get(d.get('reactive_direction'))
    if qsign is None and have('reactive_var'):qsign=1 if get('reactive_var')>=0 else -1
    if have('active_W') and psign and get('active_W')*psign<0:note('Invalid','Active power sign disagrees with mode','Passive P is positive into the machine.','Check sign and selected operation.')
    if qsign and have('reactive_var') and get('reactive_var')*qsign<0:note('Invalid','Reactive direction disagrees with Q','Q is positive for inductive absorption.','Correct sign or reactive direction.')
    def solve():
        # Algebraic closure with independent quantities only.
        for _ in range(6):
            if have('voltage_V'):put('phase_V',get('voltage_V')*phase_v_factor,'Line to winding phase voltage')
            if have('current_A'):put('phase_I',get('current_A')*phase_i_factor,'Line to winding phase current')
            if have('phase_V'):put('voltage_V',get('phase_V')/phase_v_factor,'Winding phase voltage to line')
            if have('phase_I'):put('current_A',get('phase_I')/phase_i_factor,'Winding phase current to line')
            if have('phase_V','phase_I'):put('apparent_VA',3*get('phase_V')*get('phase_I'),'3 Vphase Iphase')
            if pos('phase_I') and have('apparent_VA'):put('phase_V',get('apparent_VA')/(3*get('phase_I')),'S/(3 Iphase)')
            if pos('phase_V') and have('apparent_VA'):put('phase_I',get('apparent_VA')/(3*get('phase_V')),'S/(3 Vphase)')
            if have('active_W','reactive_var'):put('apparent_VA',math.hypot(get('active_W'),get('reactive_var')),'√(P²+Q²)')
            if have('reactive_var'):put('Q_abs',abs(get('reactive_var')),'|Q|')
            if have('apparent_VA','active_W'):
                S,P=get('apparent_VA'),get('active_W')
                if abs(P)>S+1e-7:note('Invalid','P exceeds S','|P| > S.','Check units and balance.')
                elif S>0:
                    put('pf',abs(P)/S,'|P|/S');put('Q_abs',math.sqrt(max(S*S-P*P,0)),'√(S²−P²)')
            if have('apparent_VA','pf') and 0<=get('pf')<=1:
                S,pf=get('apparent_VA'),get('pf')
                if psign:put('active_W',psign*S*pf,'S × PF, passive sign from mode')
                put('Q_abs',S*math.sqrt(max(1-pf*pf,0)),'S √(1−PF²)')
            if have('Q_abs') and (qsign or get('Q_abs')<1e-9):put('reactive_var',get('Q_abs')*(qsign or 1),'|Q| with selected passive reactive direction')
            if have('active_W') and pos('pf'):put('apparent_VA',abs(get('active_W'))/get('pf'),'|P|/PF')
            if have('Q_abs','pf') and 0<=get('pf')<1:put('apparent_VA',get('Q_abs')/math.sqrt(1-get('pf')**2),'|Q|/√(1−PF²)')
            if have('Q_abs','apparent_VA') and get('Q_abs')<=get('apparent_VA') and psign:put('active_W',psign*math.sqrt(max(get('apparent_VA')**2-get('Q_abs')**2,0)),'Signed √(S²−Q²)')
            if pos('phase_I') and have('phase_V'):put('terminal_z',get('phase_V')/get('phase_I'),'Vphase/Iphase; terminal operating impedance')
            if pos('terminal_z') and have('phase_V'):put('phase_I',get('phase_V')/get('terminal_z'),'Vphase/|Z|')
            if have('terminal_z','phase_I'):put('phase_V',get('terminal_z')*get('phase_I'),'|Z| Iphase')
            if have('terminal_r','terminal_x'):put('terminal_z',math.hypot(get('terminal_r'),get('terminal_x')),'√(Rterminal²+Xterminal²)')
            if have('terminal_z','pf') and psign:put('terminal_r',psign*get('terminal_z')*get('pf'),'Signed |Z| PF (not winding Rs)')
            if have('terminal_z','pf') and qsign:put('terminal_x',qsign*get('terminal_z')*math.sqrt(max(1-get('pf')**2,0)),'Signed |Z| √(1−PF²)')
            if pos('phase_I'):
                den=3*get('phase_I')**2
                if have('active_W'):put('terminal_r',get('active_W')/den,'P/(3 Iphase²), equivalent terminal real part, NOT winding Rs')
                if have('reactive_var'):put('terminal_x',get('reactive_var')/den,'Q/(3 Iphase²), equivalent terminal imaginary part')
                if have('terminal_r'):put('active_W',den*get('terminal_r'),'3 Iphase² Rterminal')
                if have('terminal_x'):put('reactive_var',den*get('terminal_x'),'3 Iphase² Xterminal')
            if have('terminal_z','terminal_r') and abs(get('terminal_r'))<=get('terminal_z') and qsign:put('terminal_x',qsign*math.sqrt(max(get('terminal_z')**2-get('terminal_r')**2,0)),'Signed √(|Z|²−Rterminal²)')
            if pos('terminal_z') and have('terminal_r'):put('pf',abs(get('terminal_r'))/get('terminal_z'),'|Rterminal|/|Z|')
            if have('active_W','reactive_var') and math.hypot(get('active_W'),get('reactive_var'))>0:put('angle_deg',math.degrees(math.atan2(get('reactive_var'),get('active_W'))),'atan2(Q,P), passive current lag')
    if balanced:
        solve()
        # At a known slip a fully identified circuit predicts unknown P/Q/I.
        needed=('rs','xs','rr','xr','rm','xm')
        if family=='Asynchronous' and all(pos(k) for k in needed) and f and p and pos('phase_V'):
            if not have('slip') and pos('phase_I') and have('active_W') and get('active_W')!=0:
                try:
                    r=fit_slip(get('phase_V'),get('phase_I'),get('active_W'),*[get(k) for k in needed],f,p,mode)
                    put('slip',r['slip'],f'Equivalent circuit fit; joint I/P residual {100*r["relative_residual"]:.2f}%','Model estimated');put('speed_rpm',r['speed_rpm'],'ns(1−s) from inverse circuit fit','Model estimated')
                except ValueError as e:note('Info','Slip estimation unavailable',str(e),'Known circuit and compatible I/P are required.')
            if have('slip'):
                s=get('slip');r=sweep('Induction',get('voltage_V'),f,p,conn,*[get(k) for k in needed],0,s,s,1).iloc[0]
                for k in ('current_A','active_W','reactive_var','core_loss_W','rotor_loss_W','converted_W','torque_Nm','stator_loss_W'):put(k,float(r[k]),'Entered induction equivalent circuit at measured/estimated slip','Model estimated')
                solve()
        if family=='Synchronous' and d.get('rotor')!='Salient pole' and d.get('saturation')!='Saturated' and have('phase_V','phase_I','active_W','reactive_var','rs','xs'):
            if get('phase_I')>0:
                V=get('phase_V');current=complex(get('active_W'),-get('reactive_var'))/(3*V) if V>0 else 0j
                E=V-complex(get('rs'),get('xs'))*current
                if V>0 and abs(E)>0:
                    put('emf',abs(E),'|V − (Rs+jXs) I|, single-reactance model','Model estimated')
                    put('load_angle_deg',-math.degrees(math.atan2(E.imag,E.real)),'−arg(E) in motor-positive convention','Model estimated')
                    if f and p:
                        pc=3*(E*current.conjugate()).real
                        put('converted_W',pc,'3 Re(E I*) neglecting core/additional losses','Model estimated');put('torque_Nm',pc/(2*math.pi*f/p),'Converted power / synchronous angular speed','Model estimated')
        if family=='Synchronous' and d.get('rotor')=='Salient pole' and d.get('saturation')!='Saturated' and have('phase_V','phase_I','active_W','reactive_var','rs','xd','xq','pf'):
            if get('phase_V')>0 and get('phase_I')>0:
                try:
                    q=get('reactive_var');outward=q<0 if mode=='Generator' else q>=0
                    r=phasor('Kapp',get('voltage_V'),get('current_A'),get('pf'),get('rs'),0,get('xd'),get('xq'),0,0,conn,mode,'Inductive' if outward else 'Capacitive')
                    put('emf',abs(r['E']),'Two-reactance Kapp model at the case operating point','Model estimated')
                    put('load_angle_deg',-r['angle_deg'],'−arg(E), Kapp model','Model estimated')
                    if f and p:
                        pc=get('active_W')-3*get('rs')*get('phase_I')**2
                        put('converted_W',pc,'Terminal P minus stator copper losses; core losses neglected','Model estimated')
                        put('torque_Nm',pc/(2*math.pi*f/p),'Converted power / synchronous angular speed','Model estimated')
                except ValueError as e:note('Info','Kapp model unavailable',str(e),'Check the synchronous parameters.')
        if family=='Synchronous' and d.get('saturation')=='Saturated' and have('phase_V','phase_I','active_W','reactive_var','rs','pf'):
            sal=d.get('rotor')=='Salient pole'
            needed=('leakage','alpha','xq') if sal else ('leakage','alpha')
            if occ is not None and have(*needed) and get('phase_V')>0 and get('phase_I')>0:
                try:
                    q=get('reactive_var');outward=q<0 if mode=='Generator' else q>=0
                    ph=phasor('Blondel' if sal else 'Potier',get('voltage_V'),get('current_A'),get('pf'),get('rs'),0,0,get('xq') or 0,get('leakage'),get('alpha'),conn,mode,'Inductive' if outward else 'Capacitive',occ)
                    put('emf',abs(ph['E']),'Saturation phasor calculation at current operating point','Model estimated')
                    put('load_angle_deg',-ph['angle_deg'],'Minus internal EMF phase angle; saturation phasor','Model estimated')
                except ValueError as exc:note('Info','Saturated phasor estimate unavailable',str(exc),'Review candidate OCC and identified parameters.')
            if f and p and get('phase_I')>=0:
                pc=get('active_W')-3*get('rs')*get('phase_I')**2
                put('converted_W',pc,'Terminal P minus stator copper loss; core and additional losses neglected','Model estimated')
                put('torque_Nm',pc/(2*math.pi*f/p),'Estimated converted power / synchronous angular speed','Model estimated')
        if have('rs','phase_I'):put('stator_loss_W',3*get('rs')*get('phase_I')**2,'3 Rs Iphase²')
    elif conn=='Y' and have('rs') and None not in ii:put('stator_loss_W',get('rs')*sum(i*i for i in ii),'Rs(Ia²+Ib²+Ic²)')
    if have('shaft_torque_Nm','speed_rpm'):put('shaft_W',get('shaft_torque_Nm')*get('speed_rpm')*math.pi/30,'Measured shaft torque × speed in rad/s')
    if have('shaft_W','speed_rpm') and pos('speed_rpm'):put('shaft_torque_Nm',get('shaft_W')/(get('speed_rpm')*math.pi/30),'Shaft power / angular speed')
    if have('shaft_W','active_W'):
        a,b=get('active_W'),get('shaft_W')
        eta=b/a if mode=='Motor' and a>0 else -a/b if mode=='Generator' and b>0 and a<0 else None
        if eta is not None:
            if eta<=1:put('efficiency',100*eta,'Known shaft and terminal powers only; external excitation losses not included')
            else:note('Invalid','Shaft and terminal power inconsistent','Computed efficiency exceeds 100%.','Check units, sign and test conditions.')
    if balanced and have('Q_abs') and not have('reactive_var'):note('Info','Reactive sign unresolved','|Q| is available; select inductive/capacitive or enter signed Q.','Q and X sign cannot be inferred from PF magnitude alone.')
    missing={'active_W':'Enter PF or Q with V/I, or an identified circuit at known slip.','reactive_var':'Enter Q or specify reactive direction when |Q| can be calculated.','rs':'Enter Rs or DC line-resistance/DC voltage-current test.','xs':'Enter identified Xs; SM can use matched OCC/SCC. IM leakage split is not unique.','rr':'Enter identified rotor resistance; circle estimate is shown separately if tests suffice.','xr':'Enter independently identified rotor leakage reactance.','rm':'Enter identified Rm; no-load equivalent R0 includes other losses.','xm':'Enter identified Xm; no-load equivalent X0 is not necessarily Xm.','speed_rpm':'Enter speed or provide valid IM circuit, V, I and P.'}
    keys=list(INFO)
    if family=='Asynchronous':keys=[k for k in keys if k not in ('xd','xq','emf','leakage','alpha','load_angle_deg','field_A')]
    else:keys=[k for k in keys if k not in ('rr','xr','rm','xm','R_locked','X_locked','Z_locked','R0','X0','circle_rr','circle_x','rotor_loss_W')]
    assumed=any(x=='Assumed rated' for x in origins.values())
    if assumed:note('Info','Explicit operating assumption','A missing operating voltage or PF uses a nameplate assumption selected by the user.','Dependent calculations are conditional, not measured.')
    rows=[dict(quantity=INFO[k][0],value=get(k),unit=INFO[k][1],origin=('Conditional estimate' if assumed and origins.get(k)=='Estimated' else origins.get(k,'Unknown')),basis=basis.get(k,missing.get(k,'Insufficient independent information for this quantity.'))+(' (may depend on explicit rated assumption)' if assumed and origins.get(k)=='Estimated' else ''),key=k) for k in keys]
    point={k:get(k) for k in ('voltage_V','current_A','active_W','reactive_var','apparent_VA','speed_rpm','slip','torque_Nm','converted_W','stator_loss_W','rotor_loss_W','core_loss_W','shaft_W','terminal_r','terminal_x','terminal_z') if have(k)}
    if have('pf','active_W'):point['power_factor']=(-1 if get('active_W')<0 else 1)*get('pf')
    if have('load_angle_deg'):point['angle_deg']=get('load_angle_deg')
    rated={k:get(v) for k,v in [('voltage_V','rated_V'),('current_A','rated_I'),('active_W','rated_P'),('apparent_VA','rated_S'),('power_factor','rated_pf')] if have(v)}
    if have('rated_Q'):rated['reactive_var']=get('rated_Q')
    if mode=='Generator':
        for k in ('active_W','power_factor'):
            if k in rated:rated[k]=-rated[k]
    if value(d,'rated_speed') is not None:rated['speed_rpm']=value(d,'rated_speed')
    return dict(values=values,origins=origins,basis=basis,rows=rows,findings=findings,balanced=balanced,point=point,rated=rated)
