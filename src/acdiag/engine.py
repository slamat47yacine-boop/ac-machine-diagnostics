# Copyright (c) 2026 slamat47yacine-boop | AC Machine Diagnostics
"""Electrical case engine interface and the estimation/animated field workspace."""
import tkinter as tk
from tkinter import ttk
import numpy as np
from .shared.ui import inputs,bar,txt,text_set,fig_panel,numeric,lock_inputs
from .core.electrical import diagnose,waveform_summary,fit_slip
from .core.estimation import estimate as estimate_case
from .core.diagrams import field_mmf

class EnginePage:
    def engine_page(self,p):
        self.heading(p,'Electrical estimation & fields','Estimate slip from compatible electrical measurements and visualize the fundamental winding MMF without mechanical dimensions.')
        nb=ttk.Notebook(p);nb.pack(fill='both',expand=True);self.engine_nb=nb;a=ttk.Frame(nb,padding=8);b=ttk.Frame(nb,padding=8);nb.add(a,text='Electrical parameter estimation');nb.add(b,text='Animated MMF comparison')
        self.fit_inputs=inputs(a,[('v','Phase voltage RMS (V)',''),('i','Phase current RMS (A)',''),('power','Total passive active power (W)',''),('f','Frequency (Hz)',''),('p','Pole pairs',''),('rs','Rs (ohm)',''),('xs','Xs (ohm)',''),('rr',"Rr' (ohm)",''),('xr',"Xr' (ohm)",''),('rm','Rm (ohm)',''),('xm','Xm (ohm)',''),('mode','Operation',('Motor','Generator'))],columns=4)
        lock_inputs(a,self.fit_inputs)
        self.fit_text=txt(a,7)
        def estimate():
            d={k:v.get() for k,v in self.fit_inputs.items()};r=fit_slip(*[numeric(d[k],True) for k in ('v','i','power','rs','xs','rr','xr','rm','xm','f','p')],d['mode'])
            text_set(self.fit_text,f"Estimated slip: {r['slip']:.5g}\nEstimated speed: {r['speed_rpm']:.4g} rpm\nCombined normalized electrical residual: {r['relative_residual']*100:.3g}%\n\nModel: balanced sinusoidal, known equivalent-circuit parameters. Fits |I| and total active power. Estimates depend on circuit identification; they are not measured speed or fault severity.")
        def use_main():
            cm=self.run();d=self.form_data();v=cm['values']
            if d['family']!='Asynchronous' or not cm['balanced']:raise ValueError('Select asynchronous machine and confirm balanced operation.')
            for k,val in dict(v=v.get('phase_V'),i=v.get('phase_I'),power=v.get('active_W'),f=d['frequency'],p=d['pole_pairs'],rs=v.get('rs'),xs=v.get('xs'),rr=v.get('rr'),xr=v.get('xr'),rm=v.get('rm'),xm=v.get('xm'),mode=d['mode']).items():self.fit_inputs[k].set('' if val is None else str(val))
            self.status.set('Main inputs and identifiable estimates copied.')
        bar(a,[('Copy Main readings',lambda:self.safe(use_main)),('Estimate slip / speed',lambda:self.safe(estimate))])
        text_set(self.fit_text,'No mechanical sensor required when a compatible, independently identified circuit and sufficient electrical observations are available. Missing circuit values cannot be uniquely determined from a single nameplate.')
        self.field_vars=inputs(b,[('p','Pole pairs','2'),('ref','Reference phase current (A)','10'),('ia','Measured phase A (A)','10'),('ib','Measured phase B (A)','10'),('ic','Measured phase C (A)','10'),('phia','Phase A angle (deg)','0'),('phib','Phase B angle (deg)','-120'),('phic','Phase C angle (deg)','-240'),('rate','Playback electrical cycles/s','0.6')],columns=5)
        lock_inputs(b,self.field_vars,('rate',))
        self.field_note=ttk.Label(b,text='Normalized stator MMF; axial view repeats the same ideal uniform-stack model, not axial leakage flux. Default values are illustrative.',wraplength=980);self.field_note.pack(anchor='w')
        bar(b,[('Copy Main currents',lambda:self.safe(self.copy_field)),('Apply',lambda:self.safe(self.draw_field)),('Play',self.play),('Pause',self.pause)])
        self.field_fig,self.field_canvas=fig_panel(b,False)
        self.field_fig.set_size_inches(8,5.8,forward=True)
        self.field_canvas.get_tk_widget().configure(height=560)
        self.field_axes=self.field_fig.subplots(3,2,gridspec_kw={'height_ratios':[1,0.68,0.75]});self.field_lines=[]
        self.field_config=None
        self.clear_field('Enter an active candidate in Main.')

    def clear_field(self,message):
        self.pause()
        self.field_config=None
        for k,var in self.field_vars.items():
            if k!='rate':var.set('')
        self.field_note.configure(text=message)
        for ax in self.field_axes.flat:
            ax.clear();ax.axis('off')
        self.field_axes[0,0].text(.5,.5,message,ha='center',va='center',wrap=True,transform=self.field_axes[0,0].transAxes)
        self.field_canvas.draw_idle()

    def refresh_engine(self):
        cm=self.run();d=self.form_data();v=cm['values']
        mapping=dict(v=v.get('phase_V'),i=v.get('phase_I'),power=v.get('active_W'),f=d['frequency'],p=d['pole_pairs'],rs=v.get('rs'),xs=v.get('xs'),rr=v.get('rr'),xr=v.get('xr'),rm=v.get('rm'),xm=v.get('xm'),mode=d['mode'])
        for k,var in self.fit_inputs.items():var.set('' if mapping.get(k) is None else str(mapping[k]))
        if d['family']=='Asynchronous':
            text_set(self.fit_text,'Active candidate: '+(d.get('machine_id') or '(unnamed)')+'; '+('Estimated slip: '+str(v.get('slip'))+'; speed: '+str(v.get('speed_rpm'))+' rpm' if 'slip' in v else 'Slip requires compatible electrical data.'))
        else:text_set(self.fit_text,'Synchronous active candidate: estimated synchronous speed '+str(v.get('ns','unknown'))+' rpm; induction slip fit does not apply.')
        try:self.copy_field(cm)
        except ValueError as exc:self.clear_field(str(exc))

    def copy_field(self,cm=None):
        cm=cm if cm is not None else self.run();d=self.form_data();v=cm['values'];factor=1 if d['connection']=='Y' else 1/np.sqrt(3)
        if d['connection']=='Delta' and not cm['balanced']:raise ValueError('For unbalanced Delta, winding phase currents cannot be inferred from line magnitudes.')
        if self.same.get() and self.reference and d.get('machine_id') and all(str(d.get(k))==str(self.reference.get(k)) for k in ('machine_id','family','mode','connection','frequency','pole_pairs','rotor','network','saturation')):
            ref=float(np.mean([numeric(self.reference[k],True) for k in ('ia','ib','ic')]))*factor;caption='Matched healthy reference'
        else:
            if v.get('rated_I'):
                ref=v['rated_I']*factor;caption='Balanced rated-current equation reference, not measured healthy'
            elif v.get('current_A'):
                ref=v['current_A']*factor;caption='Balanced equal-current shape reference at candidate mean RMS (rated current missing)'
            else:raise ValueError('Enter rated current and/or candidate currents in Main.')
        currents=[]
        for k in ('ia','ib','ic'):
            n=numeric(d[k])
            if n is None and cm['balanced']:n=v.get('current_A')
            if n is None:raise ValueError('Enter all current readings or confirm balance for partial estimates.')
            currents.append(n*factor)
        pole=numeric(d['pole_pairs'])
        if pole is None or pole<1:raise ValueError('Enter valid pole pairs in Main.')
        for k,val in dict(p=pole,ref=ref,ia=currents[0],ib=currents[1],ic=currents[2]).items():self.field_vars[k].set(val)
        if self.wave_features_if_matched(d):
            for k,val in zip(('phia','phib','phic'),np.angle(self.wave_summary['I'],deg=True)):self.field_vars[k].set(val)
            caption+='; waveform fundamental phase angles'
        else:
            for k,val in zip(('phia','phib','phic'),(0,120,240) if d.get('sequence')=='Inverse' else (0,-120,-240)):self.field_vars[k].set(val)
            caption+='; assumed ABC winding current angles'
        self.field_note.config(text=caption+'. Same active machine; normalized stator MMF, axial view is a uniform-stack schematic.')
        self.draw_field()

    def draw_field(self):
        d={k:numeric(v.get(),True) for k,v in self.field_vars.items()}
        if d['p']<1 or d['p']!=int(d['p']) or d['p']>60 or d['ref']<=0 or min(d['ia'],d['ib'],d['ic'])<0 or not 0<d['rate']<=5:raise ValueError('Valid pole pairs 1–60, positive reference, nonnegative current, playback 0–5 cycles/s.')
        self.field_config=d;self.render_field()

    def render_field(self):
        d=self.field_config;edges=np.linspace(0,2*np.pi,241);th=(edges[1:]+edges[:-1])/2;phase=self.field_angle
        h=field_mmf(th,phase,d['p'],[1,1,1]);m=field_mmf(th,phase,d['p'],np.array([d['ia'],d['ib'],d['ic']])/d['ref'],[d['phia'],d['phib'],d['phic']]);limit=max(1.,2/3*(d['ia']+d['ib']+d['ic'])/d['ref'])
        for j,(arr,title) in enumerate([(h,'Balanced reference'),(m,'Measurement-driven estimate')]):
            a=self.field_axes[0,j];a.clear();r=np.linspace(.62,1,16);X=r[:,None]*np.cos(edges);Y=r[:,None]*np.sin(edges);Z=np.tile(arr,(len(r)-1,1));a.pcolormesh(X,Y,Z,cmap='coolwarm',vmin=-limit,vmax=limit,shading='flat');a.set_aspect('equal');a.set(xlim=(-1.05,1.05),ylim=(-1.05,1.05),title=title+' — radial MMF');a.set_axis_off()
            a=self.field_axes[1,j];a.clear();a.imshow(np.tile(arr,(20,1)),extent=[0,360,0,1],origin='lower',aspect='auto',cmap='coolwarm',vmin=-limit,vmax=limit);a.set(xlabel='Mechanical angle (deg)',ylabel='Normalized axial position',title='Uniform axial development')
        self.field_axes[2,0].clear();self.field_axes[2,1].clear()
        degrees=np.degrees(th)
        self.field_axes[2,0].plot(degrees,h,color='#2779b7',label='Balanced equation reference')
        self.field_axes[2,0].plot(degrees,m,color='#c87b2a',ls='--',label='Candidate estimate')
        self.field_axes[2,0].set(xlabel='Mechanical angle (deg)',ylabel='Normalized MMF',title='Same-axis comparison',ylim=(-limit,limit))
        self.field_axes[2,0].legend(fontsize=7)
        self.field_axes[2,1].plot(degrees,m-h,color='#159681')
        self.field_axes[2,1].set(xlabel='Mechanical angle (deg)',ylabel='Difference',title='Candidate minus reference',ylim=(-2*limit,2*limit))
        self.field_fig.suptitle(f'Normalized MMF   |   common color range ±{limit:.2f}   |   angle {np.degrees(phase)%360:.0f}°',fontsize=10)
        self.field_canvas.draw_idle()

    def play(self):
        if self.ani_running or self.field_config is None:return
        self.ani_running=True;self.tick()

    def pause(self):
        self.ani_running=False
        aid=getattr(self,'_field_after',None)
        if aid is not None:
            try:self.root.after_cancel(aid)
            except Exception:pass
            self._field_after=None

    def tick(self):
        if not self.ani_running:
            self._field_after=None;return
        self.field_angle=(self.field_angle+2*np.pi*self.field_config['rate']*.15)%(2*np.pi)
        self.render_field();self._field_after=self.root.after(150,self.tick)

