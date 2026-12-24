# Copyright (c) 2026 slamat47yacine-boop | AC Machine Diagnostics
"""Common case overview, automatic case transfer and configurable X/Y characteristic laboratory."""
import tkinter as tk
from tkinter import ttk,filedialog,simpledialog
import json,math
import numpy as np
import pandas as pd
from matplotlib.figure import Figure
from .ui import inputs,bar,fig_panel,numeric,line,axis,file_dialog,BLUE,ORANGE
from tkinter import messagebox
from ..core.comparison import model_curves, case_scope, number
from ..core.estimation import estimate as estimate_case
from ..core.characteristics import sweep,salient_sweep
from ..core.catalog import read_sheets

AXIS_LABELS={
    'slip':'Slip (pu)','angle_deg':'Load angle (deg)','field_A':'Field current (A)',
    'speed_rpm':'Speed (rpm)','voltage_V':'Line voltage (V)','current_A':'Line current (A)',
    'active_W':'Active power (W)','reactive_var':'Reactive power (var)','apparent_VA':'Apparent power (VA)',
    'power_factor':'Power factor','torque_Nm':'Electromagnetic torque (N m)','converted_W':'Converted power (W)',
    'stator_loss_W':'Stator copper loss (W)','rotor_loss_W':'Rotor copper loss (W)','core_loss_W':'Core loss (W)',
    'shaft_W':'Shaft power (W)','shaft_torque_Nm':'Shaft torque (N m)','terminal_r':'Terminal R (ohm)',
    'terminal_x':'Terminal X (ohm)','terminal_z':'Terminal |Z| (ohm)',
}

class GraphWorkspace:
    def case_overview(self,p,family):
        if not hasattr(self,'overviews'):self.overviews={}
        bar(p,[('Refresh from main',lambda:self.safe(lambda:self.sync_case_graphs(family,True))),('Go to Main',lambda:self.go('Main / diagnosis')),('Animated field',lambda:self.safe(self.open_case_field)),('Live X/Y graphs',lambda:self.safe(self.open_live_graphs))])
        note=ttk.Label(p,text='Enter the main operating point first.',wraplength=960);note.pack(anchor='w',pady=4)
        f,canvas=fig_panel(p)
        self.overviews[family]=(f,canvas,note)

    def open_case_field(self):
        self.run();self.go('Engine / fields');self.copy_field()
        self.engine_nb.select(1)

    def draw_case_overview(self,family,cm):
        f,canvas,note=self.overviews[family];f.clear();axes=f.subplots(2,2);d=self.form_data();v=cm['values'];rated=cm['rated']
        for a,keys,title,rk,unit in [(axes[0,0],('va','vb','vc'),'Line voltages','rated_V','V'),(axes[0,1],('ia','ib','ic'),'Line currents','rated_I','A')]:
            vals=[numeric(d[k]) for k in keys];xx=np.arange(3)
            ids=[j for j,z in enumerate(vals) if z is not None]
            if ids:a.bar(ids,[vals[j] for j in ids],width=.48,color=ORANGE,label='Entered / observed')
            if rk in v:a.axhline(v[rk],color=BLUE,ls='--',label='Nameplate rating')
            rep='voltage_V' if rk=='rated_V' else 'current_A'
            if cm['balanced'] and rep in v:
                missing=[i for i in range(3) if vals[i] is None]
                if missing:a.bar(missing,[v[rep]]*len(missing),width=.48,color='#159681',alpha=.6,label='Balance estimate')
            a.set_xticks(xx,['AB','BC','CA'] if rk=='rated_V' else ['A','B','C']);a.set_title(title);axis(a,'',unit)
            if not a.has_data():a.text(.5,.5,'Awaiting readings',ha='center',transform=a.transAxes)
        a=axes[1,0];a.set_title('Power triangle (passive convention)')
        P,Q=v.get('active_W'),v.get('reactive_var')
        if cm['balanced'] and P is not None and Q is not None and not any(a['level']=='Invalid' for a in cm['findings']):
            xx=[0,P,P,0];yy=[0,0,Q,0];a.plot(np.array(xx)/1000,np.array(yy)/1000,'o-',color=BLUE);a.annotate('P',(P/2000,0),xytext=(0,7),textcoords='offset points');a.annotate('Q',(P/1000,Q/2000),xytext=(5,0),textcoords='offset points');a.annotate(f'S={math.hypot(P,Q)/1000:.3g} kVA',(P/2000,Q/2000),xytext=(0,6),textcoords='offset points');a.axhline(0,color='#aab6bd',lw=.7);a.axvline(0,color='#aab6bd',lw=.7)
        else:a.text(.5,.5,'Needs balanced system & signed P and Q',ha='center',transform=a.transAxes,wrap=True)
        axis(a,'Active power (kW)','Reactive power (kvar)')
        a=axes[1,1];a.set_title('Terminal impedance (not winding Rs)')
        if cm['balanced'] and all(k in v for k in ('terminal_r','terminal_x')) and not any(a['level']=='Invalid' for a in cm['findings']):
            R,X=v['terminal_r'],v['terminal_x'];a.plot([0,R,R,0],[0,0,X,0],'o-',color='#159681');a.annotate(f'R={R:.3g} Ω',(R/2,0),xytext=(0,7),textcoords='offset points');a.annotate(f'X={X:.3g} Ω',(R,X/2),xytext=(5,0),textcoords='offset points');a.axhline(0,color='#aab6bd',lw=.7);a.axvline(0,color='#aab6bd',lw=.7)
        elif 'terminal_z' in v:a.text(.5,.5,f"|Z| = {v['terminal_z']:.4g} Ω\nR and X need phase / power information",ha='center',transform=a.transAxes)
        else:a.text(.5,.5,'Needs terminal voltage / current and phase information',ha='center',transform=a.transAxes,wrap=True)
        axis(a,'Real part (Ω)','Imaginary part (Ω)')
        if self.wave_features_if_matched(d) and not cm['balanced']:
            for ax,ph,title,unit in [(axes[1,0],self.wave_summary['V'],'Fundamental phase voltage','V'),(axes[1,1],self.wave_summary['I'],'Fundamental phase current','A')]:
                ax.clear()
                for k,z,c in zip('ABC',ph,(BLUE,ORANGE,'#159681')):
                    ax.annotate('',xy=(z.real,z.imag),xytext=(0,0),arrowprops=dict(arrowstyle='->',color=c,lw=2))
                    ax.scatter(z.real,z.imag,color=c,label=k)
                ax.scatter([0],[0],s=4,color='#aab6bd');ax.set_title(title+' — recorded');ax.set_aspect('equal',adjustable='datalim');ax.margins(.2);axis(ax,'Real ('+unit+')','Imaginary ('+unit+')')
        f.suptitle(f"{d.get('machine_id') or 'Unnamed case'}  •  {family} {d['mode'].lower()}  •  {d['connection']}  •  {d.get('origin')}",fontsize=12)
        canvas.draw_idle();note.configure(text='Orange: entered readings. Blue: nameplate reference, not proven healthy. Green: conditional estimates. Use the next tab for the model-specific diagram, or open Live graphs for X/Y characteristics.')

    def clear_diagrams(self,family,message):
        targets=[]
        if family in self.overviews:
            fig,canvas,_=self.overviews[family];targets.append((fig,canvas))
        if family=='Synchronous':targets.append((self.sync_fig,self.sync_canvas))
        if family=='Asynchronous':targets.append((self.circle_fig,self.circle_canvas))
        g=self._graph_controls.get(family)
        if g:
            g['state'].update(nominal=None,candidate=None,reference=None,point={},rated={},baseline={},message=message,measured=None)
            targets.append((g['figure'],g['canvas']))
        for fig,canvas in targets:
            fig.clear();ax=fig.add_subplot(111);ax.axis('off');ax.text(.5,.5,message,ha='center',va='center',wrap=True,transform=ax.transAxes);canvas.draw_idle()

    def generate_case_graphs(self):
        cm=self.run()
        family=self.form['family'].get();self._graph_signatures.pop(family,None);self.go(family+' graphs')

    def sync_case_graphs(self,family,force=False):
        if self.form['family'].get()!=family:
            self.status.set('Main case is '+self.form['family'].get()+'. Change the machine family in Main to transfer it.');return
        try:cm=self.run()
        except Exception as e:
            self.clear_diagrams(family,'Invalid Main input: '+str(e));self.status.set('Case cannot be transferred: '+str(e));return
        d=self.form_data();v=cm['values'];sig=json.dumps(d,sort_keys=True,default=str)
        if not force and self._graph_signatures.get(family)==sig:return
        self._graph_signatures[family]=sig
        self.draw_case_overview(family,cm)
        def setvars(vs,mapping):
            for k,val in mapping.items():
                if k in vs:vs[k].set('' if val is None else str(val))
        invalid=any(a['level']=='Invalid' for a in cm['findings'])
        if family=='Synchronous':self.populate_synchronous_case(cm,d,invalid,setvars)
        else:self.populate_asynchronous_case(cm,d,invalid,setvars)
        self._graph_controls[family]['load_case'](cm,d)
        self.status.set('Current case linked to all '+family.lower()+' graph tabs. Missing model identification data are listed in each tab.')

    def graph_page(self,p,kind):
        family='Asynchronous' if kind=='Induction' else 'Synchronous'
        defaults=[('voltage','Reference line V (V)',''),('frequency','Frequency (Hz)',''),('poles','Pole pairs',''),('connection','Connection',('Y','Delta')),('rs','Rs (ohm)',''),('xs','Xs (ohm)','')]
        if kind=='Induction':defaults += [('rr',"Rr' (ohm)",''),('xr',"Xr' (ohm)",''),('rm','Rm (ohm)',''),('xm','Xm (ohm)',''),('mode','Range',('Motor','Generator','Plugging'))]
        else:defaults += [('emf','Internal phase EMF (V)',''),('mode','Range',('Motor','Generator')),('xd','Xd (ohm)',''),('xq','Xq (ohm)','')]
        vs={k:tk.StringVar(value='') for k,_,_ in defaults}
        ttk.Label(p,text='All circuit parameters and supply values are linked to Main. Edit them there.').pack(anchor='w')
        ctrl=ttk.Frame(p);ctrl.pack(fill='x',pady=5);x=tk.StringVar(value='current_A');y=tk.StringVar(value='active_W')
        cols=['slip','angle_deg','field_A','speed_rpm','voltage_V','current_A','active_W','reactive_var','apparent_VA','power_factor','torque_Nm','converted_W','stator_loss_W','rotor_loss_W','core_loss_W','shaft_W','terminal_r','terminal_x','terminal_z']
        ttk.Label(ctrl,text='X').pack(side='left');xc=ttk.Combobox(ctrl,values=cols,textvariable=x,width=19,state='readonly');xc.pack(side='left',padx=4);ttk.Label(ctrl,text='Y').pack(side='left');yc=ttk.Combobox(ctrl,values=cols,textvariable=y,width=19,state='readonly');yc.pack(side='left',padx=4)
        state=dict(measured=None,reference=None,candidate=None,point={},rated={},baseline={},nominal=None,owner=None,message='',point_label='Candidate operating point',case_name='')
        note=ttk.Label(p,text='Enter the active machine in Main.',wraplength=830);note.pack(anchor='w')
        def draw():
            ref=state['nominal'];actual_curve=state['candidate'];state['reference']=ref
            f.clear();a=f.add_subplot(111);X,Y=x.get(),y.get()
            for curve,colour,style,label in [(ref,BLUE,'-','Nominal equation reference'),(actual_curve,ORANGE,'--','Candidate equation model')]:
                if curve is not None and X in curve and Y in curve:
                    ok=np.isfinite(curve[X])&np.isfinite(curve[Y])
                    if ok.any():line(a,curve[X][ok],curve[Y][ok],label,colour,linestyle=style,linewidth=2)
            for point,colour,marker,label in [(state['rated'],BLUE,'s','Nameplate point'),(state['baseline'],'#7560a4','D','Matched reference reading'),(state['point'],'#159681','X',state['point_label'])]:
                if X in point and Y in point:
                    a.scatter(point[X],point[Y],s=85,marker=marker,color=colour,edgecolors='white',linewidths=.55,label=label,zorder=5)
            m=state['measured']
            if m is not None and state['owner']==(self._case_generation,case_scope(self.form_data())):
                est=pd.DataFrame(index=m.index);freq=numeric(vs['frequency'].get());poles=numeric(vs['poles'].get())
                if 'speed_rpm' in m and freq and poles:est['slip']=1-m.speed_rpm/(60*freq/poles)
                if {'active_W','reactive_var'}<=set(m):
                    est['apparent_VA']=np.hypot(m.active_W,m.reactive_var);est['power_factor']=m.active_W/est.apparent_VA.replace(0,np.nan)
                # Never label electromagnetic torque as measured shaft torque.
                if {'speed_rpm','shaft_torque_Nm'}<=set(m):est['shaft_W']=m.speed_rpm*m.shaft_torque_Nm*np.pi/30
                if X in m and Y in m:a.scatter(m[X],m[Y],s=25,color=ORANGE,label='Candidate imported readings')
                mixed=m.copy()
                for k in est:
                    if k not in mixed:mixed[k]=est[k]
                if X in mixed and Y in mixed and (X not in m or Y not in m):a.scatter(mixed[X],mixed[Y],marker='x',s=35,color='#20947f',label='Candidate calculated imports')
            if not a.has_data():a.text(.5,.5,'No compatible quantities for these axes.\nEnter missing Main parameters or import readings for this candidate.',ha='center',transform=a.transAxes)
            axis(a,AXIS_LABELS.get(X,X),AXIS_LABELS.get(Y,Y));a.set_title((state['case_name'] or 'Active candidate')+' | operating characteristics');can.draw_idle()
            note.configure(text=state['message']+' One reading is one point; a full measured curve requires multiple operating points.')
        def load_case(cm,d):
            v=cm['values'];owner=(self._case_generation,case_scope(d))
            if state['owner']!=owner:state['measured']=None
            state['owner']=owner;state['case_name']=d.get('machine_id') or '(unnamed candidate)'
            state['point']=dict(cm['point']);state['rated']=dict(cm['rated']);state['baseline']={}
            if d['mode']=='Generator':
                for k in ('active_W','power_factor'):
                    if k in state['rated']:state['rated'][k]=-abs(state['rated'][k])
            state['point_label']='Candidate input / estimates' if d.get('origin')!='Illustrative example' else 'Illustrative candidate point'
            if 'field_A' in v:state['point']['field_A']=v['field_A']
            if 'rated_field_A' in d and number(d.get('rated_field_A')) is not None:state['rated']['field_A']=number(d['rated_field_A'])
            if self.same.get() and self.reference and d.get('machine_id') and all(str(d.get(k))==str(self.reference.get(k)) for k in ('machine_id','family','mode','connection','frequency','pole_pairs','rotor','network','saturation')):
                try:state['baseline']=estimate_case(self.reference)['point']
                except ValueError:pass
            for k in vs:
                val={'voltage':v.get('rated_V') or v.get('voltage_V'),'frequency':d['frequency'],'poles':d['pole_pairs'],'connection':d['connection'],'mode':d['mode']}.get(k,v.get(k))
                vs[k].set('' if val is None else str(val))
            state['nominal'],state['candidate'],state['message']=model_curves(d,cm,self.occ)
            # Preserve explicit axes on same-machine refresh. On a new case pick useful axes.
            if (x.get() not in cols or y.get() not in cols) and state['measured'] is None:
                x.set('current_A');y.set('active_W')
            if not state.get('axes_initialized'):
                for X,Y in [('speed_rpm','current_A'),('current_A','active_W'),('voltage_V','current_A'),('active_W','reactive_var')]:
                    if X in state['point'] and Y in state['point']:x.set(X);y.set(Y);break
                state['axes_initialized']=True
            draw()
        def load_measured(m):
            m=m.apply(pd.to_numeric,errors='coerce').dropna(axis=1,how='all')
            if m.empty:raise ValueError('No numeric operating-point columns.')
            if self.form['family'].get()!=family or not self.form['machine_id'].get().strip():raise ValueError('Name the active machine in Main first.')
            self.sync_case_graphs(family,True)
            state['owner']=(self._case_generation,case_scope(self.form_data()))
            state['measured']=m
            choices=list(dict.fromkeys(cols+list(m.columns)));xc.configure(values=choices);yc.configure(values=choices);draw()
        def load():
            if not messagebox.askyesno('Active candidate','Confirm these operating points belong to '+(self.form['machine_id'].get() or 'the current machine')+' and use the stated units.'):return
            path=file_dialog('Measured operating points')
            if not path:return
            sheets=read_sheets(path);name=next(iter(sheets))
            if len(sheets)>1:
                selected=simpledialog.askstring('Worksheet','Select: '+', '.join(sheets),initialvalue=name)
                if selected is None:return
                if selected not in sheets:raise ValueError('Unknown worksheet.')
                name=selected
            load_measured(sheets[name])
        def export():
            draw()
            if state['reference'] is None:raise ValueError('No identified reference curve to export.')
            path=filedialog.asksaveasfilename(defaultextension='.csv',filetypes=[('CSV','*.csv')])
            if path:state['reference'].to_csv(path,index=False)
        def preset(X,Y):
            x.set(X);y.set(Y);draw()
        bar(p,[('Torque vs speed',lambda:self.safe(lambda:preset('speed_rpm','torque_Nm'))),('Speed vs current',lambda:self.safe(lambda:preset('current_A','speed_rpm'))),('P vs current',lambda:self.safe(lambda:preset('current_A','active_W'))),('Q vs P',lambda:self.safe(lambda:preset('active_W','reactive_var')))])
        bar(p,[('From main',lambda:self.safe(lambda:self.sync_case_graphs(family,True))),('Plot',lambda:self.safe(draw)),('Import measured points',lambda:self.safe(load)),('Export reference',lambda:self.safe(export))]);f,can=fig_panel(p)
        xc.bind('<<ComboboxSelected>>',lambda _e:self.safe(draw));yc.bind('<<ComboboxSelected>>',lambda _e:self.safe(draw))
        self._graph_controls[family]={'load_case':load_case,'load_measured':load_measured,'draw':draw,'state':state,'figure':f,'x':x,'y':y,'canvas':can}
        return vs

