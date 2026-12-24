# Copyright (c) 2026 slamat47yacine-boop | AC Machine Diagnostics
"""Synchronous machine experiments, construction-specific phasors and transfer of the main case."""
from tkinter import ttk
from pathlib import Path
import numpy as np
from .shared.ui import inputs,bar,txt,text_set,fig_panel,file_dialog,axis,numeric,show,BLUE,ORANGE,lock_inputs
from .core.catalog import read_sheets
from .core.diagrams import phasor,potier_parameters,synchronous_reactance

class SynchronousDiagramsPage:
    def sync_page(self,p):
        self.heading(p,'Synchronous representations','Balanced steady-state methods for compatible rotor construction. All electrical inputs come from the active candidate in Main.')
        nb=ttk.Notebook(p);nb.pack(fill='both',expand=True)
        case=ttk.Frame(nb,padding=8);nb.add(case,text='Current case / overview');self.case_overview(case,'Synchronous');self.sync_nb=nb
        f=ttk.Frame(nb,padding=8);nb.add(f,text='Vector diagrams / tests')
        self.sm=inputs(f,[('method','Method',('Behn-Eschenburg','Potier','Kapp','Blondel')),('mode','Operation',('Generator','Motor','Compensator')),('connection','Connection',('Y','Delta')),('reactive','Current relative to V',('Inductive','Capacitive')),('v','Line voltage (V)',''),('i','Line current (A)',''),('pf','Power factor magnitude',''),('rs','Phase resistance (ohm)',''),('xs','Xs (ohm)',''),('xd','Xd (ohm)',''),('xq','Xq (ohm)',''),('leakage','Leakage X (ohm)',''),('alpha','Armature reaction alpha (A/A)',''),('Jd','ZPF excitation (A)',''),('Vd','ZPF phase voltage (V)',''),('Id','ZPF phase current (A)',''),('jtest','Matched OCC/SCC excitation (A)','')],columns=5)
        self.sync_info=txt(f,3);bar(f,[('From main',lambda:self.safe(lambda:self.sync_case_graphs('Synchronous',True))),('Draw phasor',lambda:self.safe(self.sync_draw)),('Edit Main',lambda:self.go('Main / diagnosis')),('Load OCC',lambda:self.safe(lambda:self.load_test('occ'))),('Load SCC',lambda:self.safe(lambda:self.load_test('scc'))),('Identify Xs',lambda:self.safe(self.identify_xs)),('Potier triangle',lambda:self.safe(self.potier_draw))])
        lock_inputs(f,self.sm,('method',))
        self.sync_fig,self.sync_canvas=fig_panel(f)

    def sync_demo(self):
        for k,v in dict(connection='Y',mode='Generator',reactive='Inductive',v=400,i=8,pf=.85,rs=.8,xs=12,xd=16,xq=9,leakage=3,alpha=.2,method='Behn-Eschenburg').items():self.sm[k].set(v)
        self.safe(self.sync_draw);self.status.set('Illustrative phasor parameters, not a measured machine.')

    def load_test(self,kind):
        if self.form['family'].get()!='Synchronous' or not self.form['machine_id'].get().strip():raise ValueError('Name the active synchronous machine in Main first.')
        self.run()
        path=file_dialog('Import '+kind.upper()+' table')
        if not path:return
        d=next(iter(read_sheets(path).values())); y='emf_phase_V' if kind=='occ' else 'current_phase_A'
        if not {'excitation_A',y}<=set(d):raise ValueError('Required exact columns: excitation_A, '+y)
        from .core.diagrams import monotonic
        a=monotonic(d.excitation_A.to_numpy(float),d[y].to_numpy(float));setattr(self,kind,a);self._graph_signatures.clear();self.schedule_run()
        self.sync_fig.clear();ax=self.sync_fig.add_subplot(111);ax.plot(*a,marker='o',color=BLUE,label=kind.upper()+' measured');axis(ax,'Excitation (A)',y);self.sync_canvas.draw();text_set(self.sync_info,kind.upper()+' loaded: '+Path(path).name+'; constant rated speed, phase quantities required.')

    def identify_xs(self):
        if self.occ is None or self.scc is None:raise ValueError('Import both OCC and SCC.')
        x=synchronous_reactance(self.occ,self.scc,numeric(self.sm['jtest'].get(),True),numeric(self.sm['rs'].get(),True));self.sm['xs'].set(str(x));text_set(self.sync_info,f'Identified Xs = {x:.5g} ohm, sqrt((Eoc/Isc)^2 - Rs²), matched excitation; Boughrara section 6.1.')

    def potier_draw(self):
        if self.occ is None or self.scc is None:raise ValueError('Import both OCC and SCC.')
        d=potier_parameters(self.occ,self.scc,*[numeric(self.sm[k].get(),True) for k in ('Jd','Vd','Id')]);self.sm['alpha'].set(str(d['alpha']));self.sm['leakage'].set(str(d['leakage']))
        self.sync_fig.clear();a=self.sync_fig.add_subplot(111);a.plot(*self.occ,marker='o',label='Measured OCC');j=np.linspace(d['N'],d['Jr'],50);a.plot(j,d['Vd']+d['slope']*(j-d['N']),'--',label='Translated air-gap line')
        a.plot([d['Jd'],d['Jr'],d['Jr'],d['Jd']],[d['Vd'],d['Vd'],d['Er'],d['Vd']],color=ORANGE,label='Potier triangle');a.scatter([d['N'],d['Jd'],d['Jr']],[d['Vd'],d['Vd'],d['Er']]);axis(a,'Excitation (A)','Phase EMF (V)');self.sync_canvas.draw();text_set(self.sync_info,f"Leakage reactance {d['leakage']:.4g} ohm, armature reaction coefficient {d['alpha']:.4g}. OCC/SCC/ZPF; small Rs approximation.")

    def sync_draw(self):
        d={k:v.get() for k,v in self.sm.items()}
        required={'v','i','pf','rs'}|({'xs'} if d['method']=='Behn-Eschenburg' else {'xd','xq'} if d['method']=='Kapp' else {'leakage','alpha'}|({'xq'} if d['method']=='Blondel' else set()))
        keys=('v','i','pf','rs','xs','xd','xq','leakage','alpha')
        vals=[numeric(d[k],k in required) if k in required else 0. for k in keys]
        r=phasor(d['method'],*vals,d['connection'],d['mode'],d['reactive'],self.occ)
        self.sync_fig.clear();ax=self.sync_fig.add_subplot(111);colors=[ORANGE,'#a99070','#c67c2e','#744ab1','#26846a'];pts=[0j]
        for n,(name,start,end) in enumerate(r['vectors']):
            ax.annotate('',xy=(end.real,end.imag),xytext=(start.real,start.imag),arrowprops=dict(arrowstyle='->',color=colors[n%5],lw=2))
            mid=(start+end)/2;ax.annotate(name,(mid.real,mid.imag),xytext=(3,5),textcoords='offset points',fontsize=9,color=colors[n%5]);pts.extend((start,end))
        ax.plot([],[],color=ORANGE,label='Candidate phasor (equation)')
        cm=self.case_model;rv=cm['values'] if cm else {};main=self.form_data()
        ref_note='Nominal phasor withheld: nameplate V, I, PF, Q direction and valid model required.'
        if all(k in rv for k in ('rated_V','rated_I','rated_pf','rated_Q')):
            reactive='Inductive' if (rv['rated_Q']<=0 if d['mode']=='Generator' else rv['rated_Q']>=0) else 'Capacitive'
            try:
                nom=phasor(d['method'],rv['rated_V'],rv['rated_I'],rv['rated_pf'],*vals[3:],d['connection'],d['mode'],reactive,self.occ)
                for name,start,end in nom['vectors']:
                    ax.annotate('',xy=(end.real,end.imag),xytext=(start.real,start.imag),arrowprops=dict(arrowstyle='->',color=BLUE,lw=1.5,linestyle='--'))
                    pts.extend((start,end))
                ax.plot([],[],color=BLUE,ls='--',label='Nominal equation phasor');ref_note='Nominal rated phasor uses the same candidate circuit.'
            except ValueError as exc:ref_note='Nominal phasor unavailable: '+str(exc)
        ax.scatter([z.real for z in pts],[z.imag for z in pts],s=10);ax.axhline(0,color='#aaa',lw=.7);ax.axvline(0,color='#aaa',lw=.7);ax.set_aspect('equal',adjustable='datalim');ax.margins(.15);axis(ax,'Real voltage (V)','Imaginary voltage (V)');ax.set_title(main.get('machine_id') or 'Active candidate');self.sync_canvas.draw()
        text_set(self.sync_info,f"{d['method']}  |  Internal EMF={abs(r['E']):.5g} V phase  |  angle={r['angle_deg']:.3g}°  |  excitation={show(r['excitation_A'])} A\nPassive P={r['active_W']:.5g} W; Q={r['reactive_var']:.5g} var. Boughrara section 6; no extrapolation of saturation data. {ref_note}")

    def populate_synchronous_case(self,cm,d,invalid,setvars):
        v=cm["values"]
        sat=d.get('saturation')=='Saturated';sal=d.get('rotor')=='Salient pole'
        method='Blondel' if sat and sal else 'Potier' if sat else 'Kapp' if sal else 'Behn-Eschenburg'
        r=v.get('reactive_var')
        direction='Inductive' if ((r or 0)<0 if d['mode']=='Generator' else (r or 0)>=0) else 'Capacitive'
        setvars(self.sm,dict(method=method,v=v.get('voltage_V'),i=v.get('current_A'),pf=v.get('pf'),mode=d['mode'],connection=d['connection'],reactive=direction,rs=v.get('rs'),xs=v.get('xs'),xd=v.get('xd'),xq=v.get('xq'),leakage=v.get('leakage'),alpha=v.get('alpha'),Jd=d.get('Jd'),Vd=d.get('Vd'),Id=d.get('Id'),jtest=d.get('test_excitation')))
        self.sync_fig.clear()
        req={'v','i','pf','rs'}|({'xs'} if method=='Behn-Eschenburg' else {'xd','xq'} if method=='Kapp' else {'leakage','alpha'}|({'xq'} if method=='Blondel' else set()))
        if cm['balanced'] and not invalid and r is not None and all(self.sm[k].get()!='' for k in req) and (not sat or self.occ is not None):
            try:self.sync_draw()
            except ValueError as e:text_set(self.sync_info,'Model unavailable: '+str(e));self.sync_canvas.draw_idle()
        else:
            missing=[k for k in req if not self.sm[k].get()]
            text_set(self.sync_info,'Main case transferred. '+method+' needs '+(', '.join(missing) if missing else 'consistent confirmed balanced readings')+('; signed Q / direction' if r is None else '')+('; imported OCC' if sat and self.occ is None else '')+'. Terminal charts are available in Current case.')
            self.sync_canvas.draw_idle()

