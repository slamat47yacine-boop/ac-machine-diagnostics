# Copyright (c) 2026 slamat47yacine-boop | AC Machine Diagnostics
"""Dedicated Live Graphs page: measured/reconstructed time replay and X/Y curves."""
import math,json
import tkinter as tk
from tkinter import ttk,messagebox,simpledialog,filedialog
from pathlib import Path
import numpy as np
import pandas as pd
from .shared.ui import bar,fig_panel,numeric,axis,file_dialog,BLUE,ORANGE
from .core.catalog import read_sheets,DATA
from .core.startup_ai import load_raw
from .core.time_series import TIME,PHASE_V,PHASE_I,normalize_time_series,recorded_waveform,fundamental_waveform,balanced_operating_estimates
from .core.comparison import model_curves

class LiveGraphsPage:
    def live_graphs_page(self,p):
        self.heading(p,'Live graphs','Replay actual time records or equation-based waveforms; compare model characteristics and operating measurements with any compatible X/Y parameters.')
        nb=ttk.Notebook(p);nb.pack(fill='both',expand=True);self.live_nb=nb
        a=ttk.Frame(nb,padding=8);sm=ttk.Frame(nb,padding=8);im=ttk.Frame(nb,padding=8)
        nb.add(a,text='Time series / playback');nb.add(sm,text='Synchronous X/Y');nb.add(im,text='Asynchronous X/Y')
        self._time_frames={};self._time_imported=False;self._time_after=None;self._time_cursor=None;self._time_running=False;self._time_position=0.;self._time_limits=None;self._time_signature=None
        row=ttk.Frame(a);row.pack(fill='x',pady=4)
        ttk.Label(row,text='Parameter / channel').pack(side='left')
        self.time_channel=tk.StringVar(value='');self.time_selector=ttk.Combobox(row,textvariable=self.time_channel,values=[],state='readonly',width=28);self.time_selector.pack(side='left',padx=5)
        self.time_selector.bind('<<ComboboxSelected>>',lambda _e:self.safe(self.draw_time_series))
        self.time_position_label=ttk.Label(row,text='Time: —');self.time_position_label.pack(side='left',padx=10)
        bar(a,[('From main',lambda:self.safe(lambda:self.load_main_time(True))),('Import measurements',lambda:self.safe(lambda:self.import_time_series(False))),('Derive RMS series',lambda:self.safe(self.derive_time_series))])
        bar(a,[('Play',lambda:self.safe(self.play_time_series)),('Pause',self.pause_time_series),('Reset',self.reset_time_series),('Use import in X/Y',lambda:self.safe(self.transfer_time_to_xy)),('Export plotted series',lambda:self.safe(self.export_time_series))])
        self.time_note=ttk.Label(a,text='Import CSV/XLSX with a time_s column, or use an entered case with compatible data.',wraplength=1000);self.time_note.pack(anchor='w',pady=5)
        self.time_fig,self.time_canvas=fig_panel(a)
        self.graph_page(sm,'Synchronous');self.graph_page(im,'Induction')
        self.draw_time_series()

    def open_live_graphs(self):
        self.go('Live graphs')
        self.live_nb.select(2 if self.form['family'].get()=='Asynchronous' else 1)

    def refresh_live_graphs(self):
        # Main-to-graph transfers populate both dedicated diagram and X/Y modules.
        family=self.form['family'].get()
        if family in ('Synchronous','Asynchronous'):
            for i,kind in ((1,'Synchronous'),(2,'Asynchronous')):
                self.live_nb.tab(i,state='normal' if kind==family else 'disabled')
            self.sync_case_graphs(family,True)
        if not self._time_imported:self.load_main_time(False)
        else:self.update_import_reference()

    def load_main_time(self,force=False):
        cm=self.run();d=self.form_data();sig=json.dumps(d,sort_keys=True,default=str)
        if not force and sig==self._time_signature:return
        self._time_signature=sig;self._time_imported=False;self.pause_time_series()
        # Keep independently imported reference only on explicit reference import, not a new main case.
        self._time_frames={};v=cm['values'];f=numeric(d.get('frequency',''))
        if self.wave is not None and self.wave_features_if_matched(d):
            t,vol,cur=self.wave
            self._time_frames['Experimental waveform']=recorded_waveform(t,vol,cur)
            t=np.asarray(t);origin=float(np.angle(self.wave_summary['V'][0]))
            # Reference is phase-aligned to recorded A voltage, not measured healthy.
            note='Original synchronized waveforms; instantaneous P = VaIa + VbIb + VcIc. '
        elif cm['balanced'] and f and not any(x['level']=='Invalid' for x in cm['findings']):
            t=np.linspace(0,5/f,501);origin=0.
            vp,ip=v.get('phase_V'),v.get('phase_I')
            lag=math.atan2(v['reactive_var'],v['active_W']) if 'reactive_var' in v and 'active_W' in v else None
            if vp is not None or ip is not None:
                self._time_frames['Equation-based case waveform']=fundamental_waveform(t,f,vp,ip,lag,origin,d.get('sequence','Direct'))
                if vp is not None and ip is not None and lag is None:
                    self._time_frames['Equation-based current only (independent phase)']=fundamental_waveform(t,f,None,ip,None,0.,d.get('sequence','Direct'))
            note='Five electrical periods reconstructed from the confirmed balanced case, not actual time measurements. Unknown relative current angle is not invented. '
        else:
            t=None;origin=0.;note='Time traces require an imported time record or a confirmed balanced operating case with frequency and RMS values. '
        if t is not None and f:
            # Nameplate is an ideal sinusoidal reference at rated amplitude, not proof of health.
            vf=1/math.sqrt(3) if d['connection']=='Y' else 1.;iff=1. if d['connection']=='Y' else 1/math.sqrt(3)
            vp=v.get('rated_V');ip=v.get('rated_I');rp=cm['rated']
            lag=math.atan2(rp['reactive_var'],-abs(rp['active_W']) if d['mode']=='Generator' else rp['active_W']) if 'active_W' in rp and 'reactive_var' in rp else None
            if vp is not None or ip is not None:
                self._time_frames['Nameplate ideal reference']=fundamental_waveform(t,f,vp*vf if vp is not None else None,ip*iff if ip is not None else None,lag,origin,d.get('sequence','Direct'))
                if vp is not None and ip is not None and lag is None:
                    self._time_frames['Nameplate current reference (independent phase)']=fundamental_waveform(t,f,None,ip*iff,None,0.,d.get('sequence','Direct'))
                note+='Blue model uses nameplate ratings; it is not a measured healthy trace. Independent current-only traces have arbitrary phase origins.'
        self.time_note.configure(text=note);self.update_time_channels()

    def import_time_series(self,reference=False):
        if not self.form['machine_id'].get().strip():raise ValueError('Name the active machine in Main first.')
        if not messagebox.askyesno('Active candidate','Confirm this series belongs to the active machine: '+self.form['machine_id'].get()+' and uses the intended units.'):return
        path=file_dialog('Import time series (time_s + numeric columns)')
        if not path:return
        sheets=read_sheets(path);name=next(iter(sheets))
        if len(sheets)>1:
            name=simpledialog.askstring('Worksheet','Select: '+', '.join(sheets),initialvalue=name)
            if name is None:return
            if name not in sheets:raise ValueError('Unknown worksheet.')
        df=normalize_time_series(sheets[name])
        self.pause_time_series()
        self.run()
        if reference:
            # Independently imported comparisons need comparable units, time origins.
            if not messagebox.askyesno('Reference alignment','Are this reference and the comparison series in compatible units, with aligned time origins? The source is retained as a reference, not certified healthy.'):return
            self._time_frames={k:v for k,v in self._time_frames.items() if 'Reference import' not in k and 'Nameplate ideal reference' not in k}
            self._time_frames['Reference import: '+Path(path).name]=df
        else:
            self._time_frames={k:v for k,v in self._time_frames.items() if k.startswith('Reference import: ')}
            self._time_frames['Measured import: '+Path(path).name]=df
        self._time_imported=True
        self.update_import_reference()

    def update_import_reference(self):
        candidates=[df for k,df in self._time_frames.items() if k.startswith('Measured import:')]
        if not candidates:return
        for k in list(self._time_frames):
            if k.startswith('Equation reference'):del self._time_frames[k]
        cm=self.run();d=self.form_data();v=cm['values'];sample=candidates[0];t=sample[TIME].to_numpy()
        out=pd.DataFrame({TIME:t});nominal,_,_=model_curves(d,cm,self.occ)
        independent='speed_rpm' if d['family']=='Asynchronous' else 'angle_deg'
        # Interpolate calculated steady-state characteristic at actual time-indexed speed/angle.
        if nominal is not None and independent in sample and independent in nominal:
            curve=nominal.sort_values(independent);xx=curve[independent].to_numpy()
            if np.ptp(xx)>0:
                for k in sample:
                    if k in (TIME,independent) or k not in curve:continue
                    yy=curve[k].to_numpy();ok=np.isfinite(xx)&np.isfinite(yy)
                    if ok.sum()>1:out[k]=np.interp(sample[independent],xx[ok],yy[ok],left=np.nan,right=np.nan)
        # When speed/angle trajectory is absent, show only available nominal ratings.
        ratings=dict(cm['rated'])
        if d['mode']=='Generator':
            for k in ('active_W','power_factor'):
                if k in ratings:ratings[k]=-abs(ratings[k])
        for k,val in ratings.items():
            if k in sample and k not in out:out[k]=val
        if len(out.columns)>1:self._time_frames['Equation reference - nominal RMS / characteristic']=out
        f=numeric(d.get('frequency',''))
        if f and any(k in sample for k in (*PHASE_V,*PHASE_I)):
            vf=1/math.sqrt(3) if d['connection']=='Y' else 1.;ipf=1. if d['connection']=='Y' else 1/math.sqrt(3)
            vr=v.get('rated_V');ir=v.get('rated_I')
            lag=math.atan2(ratings['reactive_var'],ratings['active_W']) if 'active_W' in ratings and 'reactive_var' in ratings else None
            if vr is not None or ir is not None:
                waveform=fundamental_waveform(t,f,vr*vf if vr is not None else None,ir*ipf if ir is not None else None,lag,0.,d.get('sequence','Direct'))
                self._time_frames['Equation reference - ideal sinusoid (arbitrary phase origin)']=waveform
                if vr is not None and ir is not None and lag is None:self._time_frames['Equation reference - current only (arbitrary phase origin)']=fundamental_waveform(t,f,None,ir*ipf,None,0.,d.get('sequence','Direct'))
        self.time_note.configure(text='Candidate time samples preserved. Blue reference uses Main ratings or the equation at recorded speed/angle; not measured healthy. Sinusoidal reference phase is arbitrary unless aligned externally.')
        self.update_time_channels()

    def load_bundled_startup(self):
        records=[r for r in self.records if r['family']=='asynchronous']
        if not records:raise ValueError('No bundled startup records.')
        ident=simpledialog.askstring('Startup recording','Available IDs: '+', '.join(r['id'] for r in records),initialvalue=records[0]['id'])
        if ident is None:return
        rec=next((r for r in records if r['id']==ident),None)
        if rec is None:raise ValueError('Unknown startup recording.')
        t,x=load_raw(DATA/rec['path'])
        self._time_frames={'Experimental startup: '+ident:normalize_time_series(pd.DataFrame({TIME:t,'raw_current_channel':x}))}
        self._time_imported=True
        self.time_note.configure(text=rec['source']+' — raw experimental startup; original current-channel scale not independently verified. Source condition: '+rec['label'])
        self.update_time_channels()

    def transfer_time_to_xy(self):
        records=[f for k,f in self._time_frames.items() if k.startswith('Measured import:')]
        if not records:raise ValueError('Import a numerical measurement time series first.')
        family=self.form['family'].get()
        if family not in self._graph_controls:raise ValueError('Choose a machine family in Main.')
        self._graph_controls[family]['load_measured'](records[0])
        self.live_nb.select(2 if family=='Asynchronous' else 1)
        self.status.set('Measured time-series columns are available for X/Y selection. Original time samples and values preserved.')

    def derive_time_series(self):
        candidates=[(k,v) for k,v in self._time_frames.items() if k.startswith('Measured import:')]
        if not candidates:raise ValueError('Import a time series of simultaneous RMS operating-point samples first.')
        if not messagebox.askyesno('Confirm RMS basis','Do the rows represent simultaneous balanced sinusoidal RMS operating measurements, using the headers voltage_V, current_A, active_W, reactive_var, pf, speed_rpm or shaft_torque_Nm and passive signs? Do not use this on instantaneous waveform samples.'):return
        d=self.form_data()
        derived=balanced_operating_estimates(candidates[0][1],numeric(d.get('frequency','')),numeric(d.get('pole_pairs','')),d['mode'],d.get('reactive_direction','Unknown'))
        if len(derived.columns)==1:raise ValueError('No additional quantities are identifiable from these columns.')
        self._time_frames['Calculated RMS channels']=derived;self.update_time_channels()
        self.time_note.configure(text='Calculated series are equation-derived from the confirmed imported RMS rows. Original entries and missing samples remain intact.')

    def update_time_channels(self):
        channels=list(dict.fromkeys(c for df in self._time_frames.values() for c in df if c!=TIME))
        self.time_selector.configure(values=channels)
        if self.time_channel.get() not in channels:self.time_channel.set(channels[0] if channels else '')
        self.draw_time_series()

    def draw_time_series(self):
        self.pause_time_series();self.time_fig.clear();a=self.time_fig.add_subplot(111);k=self.time_channel.get();limits=[]
        for name,d in self._time_frames.items():
            if k not in d:continue
            colour=BLUE if 'reference' in name.lower() else '#159681' if 'Equation' in name or 'Calculated' in name else ORANGE
            style='--' if colour!=ORANGE else '-'
            a.plot(d[TIME],d[k],label=name,color=colour,linestyle=style,lw=1.5)
            limits.extend([float(d[TIME].iloc[0]),float(d[TIME].iloc[-1])])
        if limits:
            start,end=min(limits),max(limits);self._time_limits=(start,end);self._time_position=start
            self._time_cursor=a.axvline(start,color='#283947',lw=1.2,alpha=.8)
            self.time_position_label.configure(text=f'Time: {start:.5g} s')
        else:
            self._time_limits=None;self._time_cursor=None;self.time_position_label.configure(text='Time: —')
            a.text(.5,.5,'No compatible time series. Import a file or load Main.',ha='center',transform=a.transAxes)
        axis(a,'Time (s)',k or 'Parameter');a.set_title('Measured / reference / estimated time traces');self.time_canvas.draw_idle()

    def play_time_series(self):
        if not self._time_limits:raise ValueError('Load an available time series.')
        if self._time_running:return
        self._time_running=True
        if self._time_position>=self._time_limits[1]:self._time_position=self._time_limits[0]
        self._time_tick()

    def _time_tick(self):
        if not self._time_running:return
        start,end=self._time_limits
        self._time_position=min(end,self._time_position+(end-start)/100)
        self._time_cursor.set_xdata([self._time_position,self._time_position]);self.time_position_label.configure(text=f'Time: {self._time_position:.5g} s');self.time_canvas.draw_idle()
        if self._time_position>=end:self._time_running=False;self._time_after=None
        else:self._time_after=self.root.after(70,self._time_tick)

    def pause_time_series(self):
        self._time_running=False
        if getattr(self,'_time_after',None) is not None:
            self.root.after_cancel(self._time_after);self._time_after=None

    def reset_time_series(self):
        self.pause_time_series()
        if self._time_limits and self._time_cursor is not None:
            self._time_position=self._time_limits[0];self._time_cursor.set_xdata([self._time_position,self._time_position]);self.time_position_label.configure(text=f'Time: {self._time_position:.5g} s');self.time_canvas.draw_idle()

    def export_time_series(self):
        k=self.time_channel.get();rows=[]
        for label,df in self._time_frames.items():
            if k in df:rows.append(pd.DataFrame({'series':label,TIME:df[TIME],'parameter':k,'value':df[k]}))
        if not rows:raise ValueError('No selected time series to export.')
        path=filedialog.asksaveasfilename(defaultextension='.csv',filetypes=[('CSV','*.csv')])
        if path:pd.concat(rows,ignore_index=True).to_csv(path,index=False)
