# Copyright (c) 2026 slamat47yacine-boop | AC Machine Diagnostics
"""Machine learning workspace, training and evaluation of the experimental startup recordings."""
import tkinter as tk
from tkinter import ttk,messagebox,simpledialog
import json,threading,queue
import numpy as np
from .shared.ui import txt,text_set,fig_panel,line,axis,file_dialog
from .core.catalog import DATA
from .core.comparison import case_scope
from pathlib import Path
from .core.startup_ai import train,predict,load_raw,load_bundle

class AIPage:
    def ai_page(self,p):
        self.heading(p,'Experimental machine learning & fault localization','Multi-evidence fault localization fuses physics, test estimates, DB/Excel evidence and optional startup ML. The startup classifier remains exploratory (1 motor per class).')
        self.ai_nb=ttk.Notebook(p);self.ai_nb.pack(fill='both',expand=True)
        loc_tab=ttk.Frame(self.ai_nb,padding=7);candidate=ttk.Frame(self.ai_nb,padding=7);research=ttk.Frame(self.ai_nb,padding=7)
        self.ai_nb.add(loc_tab,text='Fault localization & gaps');self.ai_nb.add(candidate,text='Startup ML (candidate)');self.ai_nb.add(research,text='Reference model validation')
        ttk.Button(loc_tab,text='Refresh localization from active candidate',command=lambda:self.safe(self.refresh_ai_candidate)).pack(anchor='w',pady=4)
        self.loc_info=txt(loc_tab,10);self.loc_fig,self.loc_canvas=fig_panel(loc_tab)
        text_set(self.loc_info,'Enter an active candidate in Main to localize candidate fault subsystems and see missing tests.')
        ttk.Button(candidate,text='Classify active candidate startup',command=lambda:self.safe(self.predict_file)).pack(anchor='w',pady=5)
        self.candidate_ai_info=txt(candidate,7);self.candidate_ai_fig,self.candidate_ai_canvas=fig_panel(candidate)
        text_set(self.candidate_ai_info,'Enter an active candidate in Main.')
        p=research
        row=ttk.Frame(p);row.pack(fill='x',pady=4);self.ai_select=tk.StringVar(value=next(r['id'] for r in self.records if r['family']=='asynchronous'));ttk.Combobox(row,textvariable=self.ai_select,values=[r['id'] for r in self.records if r['family']=='asynchronous'],state='readonly',width=15).pack(side='left')
        ttk.Button(row,text='View recording',command=lambda:self.safe(self.plot_startup)).pack(side='left',padx=5)
        ttk.Button(row,text='Train + evaluate',command=lambda:self.safe(self.train_async)).pack(side='left',padx=5)
        ttk.Button(row,text='Classify selection',command=lambda:self.safe(self.predict_selection)).pack(side='left',padx=5)
        self.ai_info=txt(p,6);self.ai_fig,self.ai_canvas=fig_panel(p);text_set(self.ai_info,'Train models to reproduce the recording-level experiment. Results are exploratory because each rotor condition is tied to a physical motor. Model output is a hypothesis, not confirmed failure or severity.')
        if (DATA/'startup_model.json').exists():
            try:self.model,self.training,self.metrics=load_bundle();self.plot_metrics()
            except Exception as e:text_set(self.ai_info,'Packaged model could not be loaded; use Train + evaluate. '+str(e))

    def plot_startup(self):
        r=next(x for x in self.records if x['id']==self.ai_select.get());t,x=load_raw(DATA/r['path']);self.ai_fig.clear();ax=self.ai_fig.add_subplot(111);line(ax,t,x,'Original current channel');axis(ax,'Time (s)','Original signal scale (unit unverified)');self.ai_canvas.draw();text_set(self.ai_info,f"{r['id']} | Label: {r['label']} | Test voltage: {r['test_voltage_V']} V | Samples: {r['samples']}\n{r['source']}\nLabel is supplied by the recording source, not predicted.")

    def train_async(self):
        if getattr(self,'training_busy',False):return
        self.training_busy=True;text_set(self.ai_info,'Training both classifiers on original startup records. Evaluating held-out recordings...')
        q=queue.Queue()
        def worker():
            try:q.put((True,train()))
            except Exception as e:q.put((False,str(e)))
        threading.Thread(target=worker,daemon=True).start()
        def check():
            try:ok,r=q.get_nowait()
            except queue.Empty:self.root.after(150,check);return
            self.training_busy=False
            if not ok:text_set(self.ai_info,r);return
            self.model,self.training,self.metrics=r
            (self.home/'exploratory_metrics.json').write_text(json.dumps(self.metrics,indent=2));self.plot_metrics()
        self.root.after(150,check)

    def plot_metrics(self):
        m=self.metrics;self.ai_fig.clear();axes=self.ai_fig.subplots(1,2)
        for ax,(name,data) in zip(axes,m['metrics'].items()):
            mat=np.array(data['confusion']);ax.imshow(mat,cmap='Blues',vmin=0,vmax=max(mat.max(),1))
            for (i,j),v in np.ndenumerate(mat):ax.text(j,i,str(v),ha='center',va='center',color='white' if v>mat.max()*.6 else '#163347')
            ax.set_xticks(range(len(m['labels'])),m['labels'],rotation=35,ha='right',fontsize=8);ax.set_yticks(range(len(m['labels'])),m['labels'],fontsize=8);ax.set(xlabel='Predicted',ylabel='Source label',title=f"{name}\nAccuracy {data['report']['accuracy']:.1%}")
        self.ai_canvas.draw()
        text_set(self.ai_info,f"{len(self.training)} usable recordings; {len(m['excluded'])} excluded; {m['folds']}-fold stratified recording CV.\n"+'\n'.join(f"{n}: accuracy={v['report']['accuracy']:.1%}, macro F1={v['report']['macro avg']['f1-score']:.1%}, macro precision={v['report']['macro avg']['precision']:.1%}, macro recall={v['report']['macro avg']['recall']:.1%}" for n,v in m['metrics'].items())+'\n'+m['limitation'])

    def predict_selection(self):
        if self.model is None:raise ValueError('Train models first.')
        r=next(x for x in self.records if x['id']==self.ai_select.get());t,x=load_raw(DATA/r['path']);pred,features=predict(self.model,self.training,t,x,r['test_voltage_V']);self.plot_startup()
        text_set(self.ai_info,f"Exploratory fitted-model prediction: {pred}\nSource label: {r['label']}\nThis recording was included in training the final model; prediction is NOT a held-out test.\nNo fault confidence or transferable severity asserted.")

    def draw_localization(self):
        loc=getattr(self,'localization',None)
        self.loc_fig.clear()
        if not loc:
            ax=self.loc_fig.add_subplot(111);ax.axis('off')
            ax.text(.5,.5,'No active localization yet. Enter readings in Main.',ha='center',transform=ax.transAxes)
            self.loc_canvas.draw_idle();return
        d=self.form_data();ident=d.get('machine_id') or '(unnamed)'
        hyps=loc['hypotheses']
        ax=self.loc_fig.add_subplot(111)
        labels=[f"{h['location']} [{h['subsystem']}]" for h in hyps][::-1]
        scores=[h['score'] for h in hyps][::-1]
        colors=['#b04d30' if s>=60 else '#c87b2a' if s>=30 else '#6f90a2' for s in scores]
        ax.barh(range(len(labels)),scores,color=colors)
        ax.set_yticks(range(len(labels)),labels,fontsize=8)
        ax.set(xlim=(0,105),xlabel='Heuristic evidence support (0–100, NOT probability)',title=f"{ident}  |  Evidence coverage {loc['coverage_pct']:.0f}%")
        ax.grid(axis='x',alpha=.2)
        for i,s in enumerate(scores):
            ax.text(min(s+1.5,101),i,f"{s:.0f}",va='center',fontsize=8)
        self.loc_canvas.draw_idle()
        lines=[f"Active candidate: {ident} ({d.get('family','')}, {d.get('mode','')})",
               f"Status: {loc['status']}  |  Evidence coverage: {loc['coverage_pct']:.0f}%",'']
        for i,h in enumerate(hyps[:4],1):
            lines.append(f"{i}. {h['location']} — score {h['score']:.0f}/100 ({h['subsystem']})")
            for s in h['supporting']:lines.append("   + "+s)
            for s in h['contradicting']:lines.append("   - "+s)
            for s in h['missing']:lines.append("   ? Gap: "+s)
        if loc['next_tests']:
            lines.append('')
            lines.append('Recommended next tests to fill gaps:')
            for i,t in enumerate(loc['next_tests'],1):lines.append(f"  {i}. {t}")
        lines.extend(['',loc['disclaimer']])
        text_set(self.loc_info,'\n'.join(lines))

    def refresh_ai_candidate(self):
        self.run()
        d=self.form_data();ident=d.get('machine_id') or '(unnamed)'
        self.ai_nb.select(0)
        self.draw_localization()
        if getattr(self,'_candidate_ml',None) and self._candidate_ml['scope']==case_scope(d):
            text_set(self.candidate_ai_info,'Active candidate: '+ident+'\nExploratory startup hypothesis: '+self._candidate_ml['prediction']+'\n'+self._candidate_ml['note'])
        else:
            self.candidate_ai_fig.clear();ax=self.candidate_ai_fig.add_subplot(111);ax.axis('off')
            ax.text(.5,.5,'No compatible startup recording attached to this candidate.',ha='center',transform=ax.transAxes);self.candidate_ai_canvas.draw_idle()
            if d['family']!='Asynchronous':
                note='No validated synchronous classifier is available. Main electrical diagnosis remains active.'
            else:note='Attach a reduced-voltage startup recording from this machine only. Steady-state RMS values alone cannot be classified by the existing model.'
            text_set(self.candidate_ai_info,'Active candidate: '+ident+'\n'+note)

    def predict_file(self):
        self.run();d=self.form_data()
        if not d.get('machine_id') or d['family']!='Asynchronous':
            raise ValueError('Select and name an asynchronous candidate in Main first.')
        if self.model is None:raise ValueError('Train models in Reference model validation first.')
        p=file_dialog('Candidate startup .dat or CSV (time_s,signal)')
        if not p:return
        if not messagebox.askyesno('Domain confirmation','Confirm this is the active candidate '+d['machine_id']+' and a reduced-voltage startup recording with the same acquisition scale, protocol and sample rate as the training data. If unknown, stop.'):return
        voltage=simpledialog.askfloat('Test voltage','Applied test voltage (V)',minvalue=1)
        if voltage is None:return
        t,x=load_raw(p);prediction,_=predict(self.model,self.training,t,x,voltage)
        note='Source: '+Path(p).name+'; test voltage '+str(voltage)+' V. Exploratory reference model, no independent-machine validation or calibrated probabilities.'
        self._candidate_ml={'scope':case_scope(d),'prediction':prediction,'note':note}
        self.candidate_ai_fig.clear();ax=self.candidate_ai_fig.add_subplot(111)
        line(ax,t,x,'Active candidate startup signal');axis(ax,'Time (s)','Original channel scale')
        self.candidate_ai_canvas.draw();self.run();self.draw_localization()
        text_set(self.candidate_ai_info,'Active candidate: '+d['machine_id']+'\nExploratory model hypothesis: '+prediction+'\n'+note)
