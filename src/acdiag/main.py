# Copyright (c) 2026 slamat47yacine-boop | AC Machine Diagnostics
"""Application shell, main electrical case, nameplate, measurements, experiments and live diagnosis."""
import tkinter as tk
from tkinter import ttk,filedialog,messagebox,simpledialog
from pathlib import Path
import os,json
import numpy as np
import pandas as pd
from .shared.ui import BG,NAV,INK,ACCENT,inputs,bar,numeric,show,text_set,table,fill,file_dialog
from .shared.database_browser import DatabaseBrowser
from .shared.graph_workspace import GraphWorkspace
from .synchronous_db import SynchronousDatabasePage
from .synchronous_diagrams import SynchronousDiagramsPage
from .asynchronous_db import AsynchronousDatabasePage
from .asynchronous_diagrams import AsynchronousDiagramsPage
from .engine import EnginePage,diagnose,waveform_summary,estimate_case
from .ai import AIPage
from .live_graphs import LiveGraphsPage
from .core.catalog import Catalog,recording_index,read_sheets
from .core.characteristics import sweep
from .core.comparison import case_scope
from .core.fault_localizer import localize_fault
from .shared.scroll_page import ScrollPage

from .studio import Studio
from .references09 import ReferenceDesk
class App(ReferenceDesk,Studio,SynchronousDatabasePage,SynchronousDiagramsPage,AsynchronousDatabasePage,AsynchronousDiagramsPage,DatabaseBrowser,GraphWorkspace,EnginePage,LiveGraphsPage,AIPage):
    def __init__(self,root):
        self.root=root;root.title('AC Machine Diagnostics  |  Electrical study');root.geometry(f'{min(1250,root.winfo_screenwidth()-60)}x{min(790,root.winfo_screenheight()-100)}');root.minsize(860,520);root.configure(bg=BG)
        s=ttk.Style(root);s.theme_use('clam');s.configure('.',font=('Segoe UI',9),background=BG,foreground=INK)
        s.configure('TFrame',background=BG);s.configure('TLabel',background=BG,foreground=INK);s.configure('TButton',padding=(7,4),background='#d9e7ef',foreground=INK);s.map('TButton',background=[('active','#c0dce6')])
        s.configure('Treeview',rowheight=24,fieldbackground='white',background='white',foreground=INK);s.configure('Treeview.Heading',background='#d8e5ed',foreground=INK,font=('Segoe UI',9,'bold'))
        s.configure('TNotebook.Tab',padding=(8,4));s.configure('Title.TLabel',font=('Segoe UI',18,'bold'))
        data_home=Path(os.getenv('LOCALAPPDATA',str(Path.home()/'.local/share')))/'ACDiagnostics';data_home.mkdir(parents=True,exist_ok=True)
        self.catalog=Catalog(data_home/'catalog.sqlite');self.home=data_home;self.records=recording_index()
        self.machine_metadata={};self.last=None;self.case_model=None;self._after_run=None;self._field_after=None;self._graph_signatures={};self._graph_controls={};self.wave_snapshot={};self.wave=None;self.wave_path=None;self.wave_summary=None;self.reference=None;self.model=None;self.training=None;self.metrics=None;self.occ=None;self.scc=None;self.curve_data=None;self.ani_running=False;self.field_angle=0.
        # A persisted healthy reference is intentionally user-confirmed rather than inferred.
        if (data_home/'baseline.json').exists():
            try:self.reference=json.loads((data_home/'baseline.json').read_text())
            except Exception:pass
        left=tk.Frame(root,bg=NAV,width=180);left.pack(side='left',fill='y');left.pack_propagate(False)
        tk.Label(left,text='AC  DIAGNOSTICS',fg='#b7e6f0',bg=NAV,font=('Segoe UI',12,'bold'),anchor='w').pack(fill='x',padx=12,pady=(15,3))
        tk.Label(left,text='Electrical machine laboratory',fg='#91b3c5',bg=NAV,font=('Segoe UI',9),anchor='w').pack(fill='x',padx=12,pady=(0,16))
        self.content=ttk.Frame(root,padding=(10,8,10,14));self.content.pack(side='left',fill='both',expand=True)
        self.active_title=tk.StringVar(value='Active candidate: unnamed')
        ttk.Label(self.content,textvariable=self.active_title,font=('Segoe UI',10,'bold'),foreground=ACCENT).pack(side='top',fill='x',pady=(0,6))
        self._active_scope=None
        self._db_refresh={}
        self._case_generation=0
        self._candidate_ml=None
        self.localization=None
        self.pages={};self.nav={}
        names=[
            ('Main / diagnosis','Main',self.main_page),
            ('Evidence','Evidence & data',self.evidence_page),
            ('Asynchronous DB','AS DB',self.asynchronous_db_page),
            ('Synchronous DB','S DB',self.synchronous_db_page),
            ('Engine / fields','Engine / fields',self.engine_page),
            ('Synchronous graphs','S diagrams',self.sync_page),
            ('Asynchronous graphs','AS diagrams',self.asyn_page),
            ('Live graphs','Live graphs',self.live_graphs_page),
            ('AI / experiments','AI / experiments',self.ai_page),
        ]
        for name,title,builder in names:
            b=tk.Button(left,text=title,command=lambda n=name:self.go(n),bg=NAV,fg='white',activebackground='#27506a',activeforeground='white',relief='flat',anchor='w',font=('Segoe UI',10),padx=12,pady=9);b.pack(fill='x');self.nav[name]=b
            p=ScrollPage(self.content);self.pages[name]=p;builder(p.page)
        self.status=tk.StringVar(value='Ready. Enter electrical measurements or load a clearly labelled example.')
        ttk.Label(self.content,textvariable=self.status,wraplength=900).pack(side='bottom',fill='x',pady=(6,0))
        self.install_live_updates();self.refresh_live();self.resume_work();self.go('Main / diagnosis');root.protocol('WM_DELETE_WINDOW',self.close)
        root.bind_all('<MouseWheel>',self.scroll_active,add='+')
        root.bind_all('<Button-4>',self.scroll_active,add='+')
        root.bind_all('<Button-5>',self.scroll_active,add='+')

    def close(self):
        self.keep_work()
        self.pause();self.pause_time_series()
        if self._after_run is not None:self.root.after_cancel(self._after_run)
        self.catalog.close();self.root.destroy()

    def scroll_active(self,event):
        page=self.pages.get(getattr(self,'current_page',''))
        if page:return page.scroll(event)

    def reset_case_views(self):
        """Discard old case imports/cache, never store a candidate as healthy."""
        self._case_generation+=1
        self._candidate_ml=None
        self.localization=None
        self._active_scope=None
        self._graph_signatures.clear()
        for g in self._graph_controls.values():
            g['state']['measured']=None
            g['state']['owner']=None
            g['state']['reference']=None
            g['state']['axes_initialized']=False
        self._time_frames={};self._time_imported=False;self._time_signature=None
        self.pause_time_series()
        self.circle_data=None
        self.pause()

    def link_case_scope(self,d):
        scope=case_scope(d)
        if self._active_scope is not None and scope!=self._active_scope:
            # Do not carry another machine's recordings or imported test curves.
            old=self._active_scope
            self.reset_case_views()
            if old[0] or old[1:]!=scope[1:]:
                self.occ=None;self.scc=None
                self.wave=None;self.wave_summary=None;self.wave_snapshot={};self.wave_path=None
        self._active_scope=scope
        self.active_title.set('Active candidate: '+(d.get('machine_id') or '(unnamed)')+'  |  '+str(d.get('family',''))+' / '+str(d.get('mode','')))

    def new_candidate(self):
        if not messagebox.askyesno('New candidate','Clear the current unsaved form and its attached experiments? Saved files and the database will not be deleted.'):return
        self.reset_case_views();self.occ=None;self.scc=None;self.wave=None;self.wave_summary=None;self.wave_snapshot={};self.wave_path=None
        defaults=dict(family='Asynchronous',mode='Motor',connection='Y',rotor='Unknown',network='Unknown',saturation='Unknown',flux='Unknown',origin='User measured',threshold='5',parameter_unit='Ohm',model_role='Entered case model',rated_power_kind='Unspecified',rated_pf_type='Unknown',reactive_direction='Unknown',use_rated_V='No',use_rated_PF='No',test_circuit_model='Circle only')
        for k,var in self.form.items():var.set(defaults.get(k,''))
        self.machine_metadata={};self.balanced.set(False);self.same.set(False)
        self.run();self.main_tabs.select(0)

    def go(self,name):
        if self._after_run is not None:
            self.root.after_cancel(self._after_run);self.refresh_live()
        family=self.form['family'].get()
        requested=name
        if name in ('Synchronous graphs','Asynchronous graphs') and family in ('Asynchronous','Synchronous'):
            name=family+' graphs'
        for n,p in self.pages.items():p.pack_forget();self.nav[n].configure(bg=NAV)
        self.pages[name].pack(fill='both',expand=True);self.nav[name].configure(bg='#245b71')
        self.current_page=name
        if name!='Live graphs':self.pause_time_series()
        if name!='Engine / fields':self.pause()
        if name in ('Synchronous graphs','Asynchronous graphs'):
            self.safe(lambda:self.sync_case_graphs(family,True))
        if name=='Engine / fields':self.safe(self.refresh_engine)
        if name=='Live graphs':
            self.safe(self.refresh_live_graphs)
        if name=='Evidence':self.refresh_live()
        if name=='AI / experiments':self.safe(self.refresh_ai_candidate)
        if name in self._db_refresh:self._db_refresh[name]()
        if requested!=name:self.status.set('Opened the diagram family of the active candidate: '+family+'.')
        self.pages[name].schedule()

    def heading(self,p,title,summary):
        ttk.Label(p,text=title,style='Title.TLabel').pack(anchor='w');ttk.Label(p,text=summary,wraplength=830).pack(anchor='w',pady=(2,6))

    def safe(self,fn):
        try: return fn()
        except Exception as e: messagebox.showerror('Input / calculation',str(e));return None

    def main_page(self,p):
        self.studio_bar(p)
        self.heading(p,'Machine diagnosis','One shared case — enter the nameplate, actual measurements and experiments. Results update automatically.')
        n=ttk.Notebook(p);n.pack(fill='x');self.main_tabs=n
        a=ttk.Frame(n,padding=(8,2));b=ttk.Frame(n,padding=(8,2));c=ttk.Frame(n,padding=(8,2))
        n.add(a,text='Nameplate / classification');n.add(b,text='Actual measurements');n.add(c,text='Experiments / electrical parameters')
        self.form=inputs(a,[('machine_id','Machine name / ID',''),('family','Machine family',('Asynchronous','Synchronous')),('mode','Operating mode',('Motor','Generator','Compensator')),('flux','Flux construction',('Unknown','Radial','Axial')),('connection','Connection',('Y','Delta')),('rotor','Rotor construction',('Squirrel cage','Wound rotor','Cylindrical','Salient pole','Permanent magnet','Unknown')),('network','Network',('Unknown','Infinite grid','Isolated')),('saturation','Magnetic model',('Unknown','Unsaturated','Saturated')),('frequency','Frequency (Hz)',''),('pole_pairs','Pole pairs (p)',''),('rated_voltage','Rated line voltage (V)',''),('rated_current','Rated line current (A)',''),('rated_power_W','Rated power (W)',''),('rated_power_kind','Power on nameplate',('Shaft output (motor)','Electrical active power','Unspecified')),('rated_apparent_VA','Rated apparent power (VA)',''),('rated_pf','Rated PF magnitude',''),('rated_pf_type','Rated passive Q direction',('Unknown','Inductive','Capacitive')),('rated_field_A','Rated field current (A DC)',''),('rated_speed','Rated speed (rpm)',''),('rated_efficiency','Rated efficiency (0–1)','')],columns=5)
        row=ttk.Frame(a);row.pack(fill='x');ttk.Button(row,text='More machine classes',command=self.config_dialog).pack(side='left');ttk.Button(row,text='Save nameplate only',command=lambda:self.safe(self.save_nameplate)).pack(side='left',padx=5);ttk.Button(row,text='Load nameplate',command=lambda:self.safe(self.load_nameplate)).pack(side='left')
        self.form.update(inputs(b,[('origin','Measurement provenance',('User measured','Experimental recording','Illustrative example','Estimated')),('source','Instrument / source',''),('conditions','Conditions / load',''),('threshold','Screening limit (%)','5'),('reactive_direction','Passive Q direction',('Unknown','Inductive','Capacitive')),('va','Line voltage AB (V)',''),('vb','Line voltage BC (V)',''),('vc','Line voltage CA (V)',''),('ia','Line current A (A)',''),('ib','Line current B (A)',''),('ic','Line current C (A)',''),('active_W','Active power P (W)',''),('reactive_var','Reactive power Q (var)',''),('apparent_VA','Apparent power (VA)',''),('pf','PF magnitude (0–1)',''),('speed_rpm','Measured speed (rpm)',''),('field_A','Measured field current (A)',''),('shaft_W','Shaft power (W, optional)',''),('shaft_torque_Nm','Shaft torque (Nm, optional)',''),('use_rated_V','Assume rated V if absent',('No','Yes')),('use_rated_PF','Assume rated PF if absent',('No','Yes'))],columns=5))
        self.balanced=tk.BooleanVar();ttk.Checkbutton(b,text='Confirm balanced sinusoidal operation (permits estimating from partial RMS readings)',variable=self.balanced).pack(anchor='w')
        nb=ttk.Notebook(c);nb.pack(fill='x');c1=ttk.Frame(nb);c2=ttk.Frame(nb);c3=ttk.Frame(nb);nb.add(c1,text='DC & circuit');nb.add(c2,text='Induction experiments');nb.add(c3,text='Synchronous experiments')
        self.form.update(inputs(c1,[('parameter_unit','Circuit impedance units',('Ohm','Per-unit')),('model_role','Model provenance',('Entered case model','Verified healthy reference')),('rs','Stator Rs',''),('xs','Stator / synchronous Xs',''),('xd','SM Xd',''),('xq','SM Xq',''),('rr','IM referred Rr′',''),('xr','IM referred Xr′',''),('rm','IM Rm',''),('xm','IM Xm',''),('emf','Phase internal EMF (V)',''),('leakage','Potier leakage X',''),('alpha','Potier alpha (A/A)',''),('dc_r_line','DC line-terminal R (ohm)',''),('dc_voltage','DC test voltage (V)',''),('dc_current','DC test current (A)',''),('terminal_r','Terminal equivalent R (ohm)',''),('terminal_x','Terminal equivalent X (ohm)',''),('terminal_z','Terminal |Z| (ohm)','')],columns=5))
        # A single test frequency for all same-frequency AC experiments.
        frame=ttk.Frame(c);frame.pack(fill='x');ttk.Label(frame,text='AC experiment frequency (Hz)').pack(side='left',padx=5);self.form['test_frequency']=tk.StringVar();ttk.Entry(frame,textvariable=self.form['test_frequency'],width=10).pack(side='left');ttk.Button(frame,text='Use operating frequency',command=lambda:self.form['test_frequency'].set(self.form['frequency'].get())).pack(side='left',padx=5)
        self.form.update(inputs(c2,[('v0','No-load line V (V)',''),('i0','No-load line I (A)',''),('p0','No-load total P (W)',''),('vsc','Blocked rotor line V (V)',''),('isc','Blocked rotor line I (A)',''),('psc','Blocked rotor total P (W)',''),('test_circuit_model','Test circuit model',('Circle only','Approximate test circuit')),('leakage_split','Optional Xs / total leakage','')],columns=3))
        ttk.Label(c2,text='Essai à vide + rotor bloqué. Use the same AC frequency. For approximate circuit identification, enter Rs and an Xs fraction (e.g. 0.5 only if you accept equal leakage).',wraplength=950).pack(anchor='w')
        self.form.update(inputs(c3,[('occ_E','OCC phase EMF (V)',''),('scc_I','SCC phase current (A)',''),('test_excitation','Matched excitation (A)',''),('slip_V','Slip-test phase voltage (V)',''),('slip_I_min','Slip-test phase I min (A)',''),('slip_I_max','Slip-test phase I max (A)',''),('Jd','ZPF excitation Jd (A)',''),('Vd','ZPF phase Vd (V)',''),('Id','ZPF phase Id (A)','')],columns=3))
        bar(c3,[('Import OCC curve',lambda:self.safe(lambda:self.load_test('occ'))),('Import SCC curve',lambda:self.safe(lambda:self.load_test('scc')))])
        self.same=tk.BooleanVar();ttk.Checkbutton(p,text='Compare to saved healthy baseline at matched load, supply and excitation',variable=self.same).pack(anchor='w')
        bar(p,[('Run diagnosis',lambda:self.safe(self.run)),('Generate case graphs',lambda:self.safe(self.generate_case_graphs)),('Import waveform',lambda:self.safe(self.import_wave)),('Healthy reference',lambda:self.safe(self.capture)),('Save case + DB',lambda:self.safe(self.save_case)),('Open case',lambda:self.safe(self.open_case)),('Saved candidates',lambda:self.safe(self.open_saved_candidate))])
        row=ttk.Frame(p);row.pack(fill='x');ttk.Button(row,text='New candidate',command=lambda:self.safe(self.new_candidate)).pack(side='left',padx=(0,5));ttk.Button(row,text='Save to DB',command=lambda:self.safe(self.save_candidate_only)).pack(side='left',padx=(0,5));ttk.Button(row,text='Balanced example',command=lambda:self.demo(True)).pack(side='left');ttk.Button(row,text='Unbalanced example',command=lambda:self.demo(False)).pack(side='left',padx=5);ttk.Button(row,text='Live graphs',command=lambda:self.safe(self.open_live_graphs)).pack(side='left',padx=5); self.live_label=tk.Label(row,text='Waiting for electrical readings',bg=BG,fg=ACCENT,font=('Segoe UI',11,'bold'),anchor='w');self.live_label.pack(side='left',fill='x',expand=True,padx=12)
        split=ttk.Panedwindow(p,orient='horizontal');split.pack(fill='both',expand=True)
        a=ttk.Frame(split);b=ttk.Frame(split);split.add(a,weight=2);split.add(b,weight=3)
        ttk.Label(a,text='Diagnostic evidence',font=('Segoe UI',12,'bold')).pack(anchor='w');ef=ttk.Frame(a);ef.pack(fill='both',expand=True);self.evidence=tk.Text(ef,wrap='word',font=('Segoe UI',10),bg='white',fg=INK,relief='flat',padx=8,pady=5,state='disabled',height=5);es=ttk.Scrollbar(ef,command=self.evidence.yview);self.evidence.configure(yscrollcommand=es.set);es.pack(side='right',fill='y');self.evidence.pack(side='left',fill='both',expand=True)
        ttk.Label(b,text='Electrical values & estimates',font=('Segoe UI',12,'bold')).pack(anchor='w');self.result=table(b,['Quantity','Value','Unit','Origin','Equation / basis'],[150,80,50,95,215])
        self.result.tag_configure('unknown',foreground='#8c9aa4');self.result.tag_configure('estimated',foreground='#087985')
        self.result.bind('<Double-1>',self.explain_estimate)
        text_set(self.evidence,'No calculation yet.')

    def explain_estimate(self,event=None):
        selection=self.result.selection()
        if selection:
            v=self.result.item(selection[0],'values')
            if v:messagebox.showinfo(str(v[0]),f'{v[1]} {v[2]}  |  {v[3]}\n\n{v[4]}')

    def install_live_updates(self):
        for v in [*self.form.values(),self.balanced,self.same]:v.trace_add('write',self.schedule_run)

    def schedule_run(self,*_):
        if self._after_run is not None:self.root.after_cancel(self._after_run)
        for ghost in self.ghosts.values():ghost.place_forget()
        self.live_label.config(text='Updating…',fg=ACCENT)
        self._after_run=self.root.after(350,self.refresh_live)

    def refresh_live(self):
        self._after_run=None
        try:
            self.run()
            if getattr(self,'current_page','')=='Evidence':self.draw_bank()
            page=getattr(self,'current_page','')
            if page=='Engine / fields':self.refresh_engine()
            elif page=='Live graphs':self.refresh_live_graphs()
            elif page in ('Synchronous graphs','Asynchronous graphs'):self.sync_case_graphs(self.form['family'].get(),True)
        except (ValueError,TypeError,ArithmeticError) as e:
            self.bankfig.clear();self.bankcanvas.draw_idle();text_set(self.bankinfo,str(e))
            self.display_auto({}, {}, str(e));self.last=None;self.case_model=None;fill(self.result,[])
            for family in ('Synchronous','Asynchronous'):self.clear_diagrams(family,'Correct the active Main input.')
            self.clear_field('Correct the active Main input.')
            self._time_frames={};self._time_imported=False;self._time_signature=None;self.update_time_channels()
            self.live_label.config(text='Input needs attention',fg='#b04d30')
            text_set(self.evidence,'Enter valid values or leave the field blank.\n\n'+str(e));self.status.set('Previous results cleared. Correct incomplete or invalid input.')

    def save_nameplate(self):
        d=self.form_data();ident=d.get('machine_id','').strip()
        if not ident:raise ValueError('Enter a machine ID first.')
        keys=('machine_id','family','mode','flux','connection','rotor','network','saturation','frequency','pole_pairs','rated_voltage','rated_current','rated_power_W','rated_power_kind','rated_apparent_VA','rated_pf','rated_pf_type','rated_field_A','rated_speed','rated_efficiency')
        path=self.home/'nameplates.json';saved=json.loads(path.read_text()) if path.exists() else {}
        saved[ident]={k:d.get(k,'') for k in keys};path.write_text(json.dumps(saved,indent=2));self.status.set('Nameplate saved locally: '+ident)

    def load_nameplate(self):
        path=self.home/'nameplates.json'
        if not path.exists():raise ValueError('No saved nameplates.')
        saved=json.loads(path.read_text());key=simpledialog.askstring('Nameplate','Machine ID: '+', '.join(saved))
        if key is None:return
        if key not in saved:raise ValueError('Unknown ID.')
        self.reset_case_views()
        # Prevent a new machine inheriting another machine’s observations/tests.
        for k in self.form:
            if k not in saved[key] and k not in ('origin','threshold','reactive_direction','parameter_unit','model_role'):self.form[k].set('')
        for k,v in saved[key].items():self.form[k].set(v)
        self.machine_metadata={};self.same.set(False);self.balanced.set(False);self.wave_summary=None;self.wave=None;self.occ=None;self.scc=None
        self.run();self.status.set('Nameplate loaded. Enter new measurements and tests.')

    def config_dialog(self):
        win=tk.Toplevel(self.root);win.title('Additional machine classification');win.geometry('720x480')
        ttk.Label(win,text='Optional classification only — single/two-phase models and transient starting/braking are not implemented.',wraplength=690).pack(anchor='w',padx=10,pady=8)
        options=[('phase_system','Electrical phase system',('Three-phase','Two-phase','Single-phase')),('sequence','Sequence',('Unknown','Direct','Inverse','Unbalanced')),('winding','Winding type',('Unknown','Concentric','Interlaced')),('pole_winding','Pole winding',('Unknown','Per pole','Consequent pole')),('armature','SM armature',('Unknown','Fixed armature','Rotating armature')),('excitation','SM excitation',('Unknown','Brush-ring external','DC exciter','AC exciter / rectifier','Two exciters','Permanent magnet')),('rotor_circuit','IM rotor circuit',('Unknown','Open wound rotor','Shorted wound rotor','Cage')),('starting','IM starting type',('Unknown','Direct','Stator resistance','Star-delta','Secondary rheostat')),('braking','IM braking type',('Unknown','Counter-current','Rheostatic','Generator operation','DC injection'))]
        vs=inputs(win,options,columns=3)
        for k,v in vs.items():v.set(self.machine_metadata.get(k,v.get()))
        def save():
            self.machine_metadata={k:v.get() for k,v in vs.items()};win.destroy();self.schedule_run()
        ttk.Button(win,text='Apply classification',command=save).pack(pady=8)

    def form_data(self):
        d={k:v.get() for k,v in self.form.items()};d['balanced']=self.balanced.get();d.update(self.machine_metadata);return d

    def demo(self,balanced=False):
        self.reset_case_views()
        for k,v in self.form.items():v.set('')
        for k,v in dict(machine_id='EXAMPLE',origin='Illustrative example',flux='Radial',network='Unknown',saturation='Unsaturated',family='Asynchronous',mode='Motor',connection='Y',rotor='Squirrel cage',frequency=50,pole_pairs=2,rated_voltage=400,rated_current=10,rated_speed=1450,rated_pf=.85,rated_power_kind='Shaft output (motor)',rated_power_W=5500,parameter_unit='Ohm',model_role='Entered case model',reactive_direction='Inductive',threshold=5,test_frequency=50).items():self.form[k].set(v)
        if balanced:
            # Exact synthetic circuit point: user can reproduce the numerical case.
            from .core.characteristics import sweep,salient_sweep
            r=sweep('Induction',400,50,2,'Y',1,2,1,2,500,40,0,.04,.04,1).iloc[0]
            for k,v in dict(va=400,vb=400,vc=400,ia=r.current_A,ib=r.current_A,ic=r.current_A,pf=abs(r.power_factor),speed_rpm=r.speed_rpm,dc_r_line=2,xs=2,rr=1,xr=2,rm=500,xm=40).items():self.form[k].set(v)
            r0=sweep('Induction',400,50,2,'Y',1,2,1,2,500,40,0,0,0,1).iloc[0];rb=sweep('Induction',120,50,2,'Y',1,2,1,2,500,40,0,1,1,1).iloc[0]
            for k,v in dict(v0=400,i0=r0.current_A,p0=r0.active_W,vsc=120,isc=rb.current_A,psc=rb.active_W).items():self.form[k].set(v)
        else:
            for k,v in dict(va=400,vb=399,vc=401,ia=10.2,ib=13.5,ic=9.8,rs=1).items():self.form[k].set(v)
        self.machine_metadata={};self.balanced.set(balanced);self.wave_summary=None;self.wave=None;self.wave_path=None;self.occ=None;self.scc=None;self.same.set(False);self.main_tabs.select(1);self.run();self.status.set('Illustrative inputs only; not an experimental fault case.')

    def run(self):
        d=self.form_data();self.link_case_scope(d);d.update(self.wave_features_if_matched(d))
        # SCC/OCC curve interpolation is scoped to this case; never replace entered measurements.
        if self.occ is not None and self.scc is not None and numeric(d.get('test_excitation','')) is not None:
            j=numeric(d['test_excitation'])
            if all(a[0][0]<=j<=a[0][-1] for a in (self.occ,self.scc)):
                if not d.get('occ_E'):d['occ_E']=str(float(np.interp(j,*self.occ)))
                if not d.get('scc_I'):d['scc_I']=str(float(np.interp(j,*self.scc)))
        self.case_model=cm=estimate_case(d,self.occ,self.scc)
        # Legacy screening uses raw observations, never inferred replacement currents.
        raw=d.copy()
        raw['rs']='';raw['balanced']=False
        base_rows,findings=diagnose(raw)
        keep=('Voltage magnitude imbalance','Current magnitude imbalance','Mean line voltage deviation','Mean line current deviation','Voltage negative sequence','Current negative sequence','Nameplate slip')
        rows=cm['rows']+[r for r in base_rows if r['quantity'] in keep]
        findings=[x for x in findings if x['title'] not in ('No abnormality established','Insufficient electrical data','Balanced formulas withheld','Active power sign disagrees with mode')]
        findings.extend(cm['findings'])
        v=cm['values'];threshold=numeric(d['threshold'])
        if threshold is None:threshold=5.0
        if threshold<=0 or threshold>100:raise ValueError('Screening threshold must be in (0,100].')
        if v.get('rated_I') and any(numeric(d[k]) is not None for k in ('ia','ib','ic')):
            for k in ('ia','ib','ic'):
                x=numeric(d[k])
                if x is not None and x>v['rated_I']*(1+threshold/100):
                    findings.append(dict(level='Abnormal',title=f'Current above rated: {k[-1].upper()}',evidence=f'{x:.4g} A versus rated {v["rated_I"]:.4g} A (+{100*(x/v["rated_I"]-1):.1f}%).',limitation='Load, supply and machine condition can contribute. Not a fault severity estimate.'))
        if d['rotor']!='Unknown' and d['rotor'] not in (('Squirrel cage','Wound rotor') if d['family']=='Asynchronous' else ('Cylindrical','Salient pole','Permanent magnet')):
            findings.append(dict(level='Info',title='Rotor classification mismatch',evidence='Selected rotor does not match machine family.',limitation='Select a compatible rotor.'))
        if self.wave_summary and 'voltage_negative_pct' in d:
            for q,key,unit in [('Waveform active power','active_W','W'),('Fundamental reactive power','fundamental_Q_var','var'),('RMS phase apparent-power sum','phase_apparent_sum_VA','VA'),('P / phase apparent-power sum','pf','')]:
                rows.append(dict(quantity=q,value=self.wave_summary[key],unit=unit,origin='Calculated',basis='Synchronized instantaneous phase waveforms'))
            if v.get('rs') is not None and (numeric(d['frequency']) or 0)>0:
                psi=np.abs(self.wave_summary['V']-v['rs']*self.wave_summary['I'])/(2*np.pi*numeric(d['frequency']))
                for phase,z in zip('ABC',psi):rows.append(dict(quantity='Fundamental flux linkage '+phase,value=float(z),unit='Wb-turn RMS',origin='Estimated',basis='|Vphase - Rs Iphase|/(2 pi f)'))
        matched=self.same.get() and self.reference and d.get('machine_id') and all(str(d.get(k))==str(self.reference.get(k)) for k in ('machine_id','family','mode','connection','frequency','pole_pairs','rotor','network','saturation'))
        if matched:
            for k in ('va','vb','vc','ia','ib','ic','active_W','reactive_var','speed_rpm'):
                x,r=numeric(d.get(k,'')),numeric(self.reference.get(k,''))
                if x is not None and r is not None and abs(r)>1e-10:
                    residual=100*(x-r)/abs(r)
                    if abs(residual)>threshold:findings.append(dict(level='Abnormal',title='Matched baseline residual: '+k,evidence=f'{residual:+.2f}% difference.',limitation='Deviation is not a fault severity.'))
                    rows.append(dict(quantity='Baseline residual '+k,value=residual,unit='%',origin='Calculated',basis='100 (measured − matched healthy) / |healthy|'))
        elif self.same.get():findings.append(dict(level='Info',title='No matching healthy reference',evidence='Save a verified baseline with the same machine configuration.',limitation='Nameplate is not an operating-point baseline.'))
        findings.extend(self.reference_check(d))
        findings.extend(self.catalog.diagnostic_context(d,findings))
        if self._candidate_ml and self._candidate_ml['scope']==case_scope(d):
            findings.append(dict(level='Info',title='Candidate startup AI hypothesis: '+self._candidate_ml['prediction'],evidence=self._candidate_ml['note'],limitation='Not a confirmed fault.'))
        ml_scoped=self._candidate_ml if (self._candidate_ml and self._candidate_ml['scope']==case_scope(d)) else None
        self.localization=loc=localize_fault(d,cm,findings,distances=getattr(self,'distances',None),resids=getattr(self,'resids',None),ml_result=ml_scoped)
        # A changing, specific summary even when readings stay within limits.
        complete=all(numeric(d[k]) is not None for k in ('va','vb','vc','ia','ib','ic'))
        alerts=[x for x in findings if x['level'] in ('Abnormal','Invalid')]
        nobs=sum(numeric(d[k]) is not None for k in ('va','vb','vc','ia','ib','ic','active_W','reactive_var','pf','speed_rpm'))
        available=[f'{label}: {show(v[k])} {unit}' for k,label,unit in [('voltage_V','Mean/representative V','V'),('current_A','Mean/representative I','A'),('active_W','P','W'),('reactive_var','Q','var'),('pf','PF',''),('slip','Slip','')] if k in v]
        if alerts:headline=f'{len(alerts)} electrical warning(s)'
        elif complete:headline='No screened deviation above limit'
        elif nobs:headline=f'Partial evidence — {nobs} reading(s)'
        else:headline='Awaiting operating measurements'
        self.live_label.config(text=headline,fg='#b04d30' if alerts else ACCENT)
        detail='; '.join(available) or 'No operating readings yet.'
        summary=f'{headline}\n{detail}\nScreening limit: {threshold:g}%. Measured channels: {sum(numeric(d[k]) is not None for k in ("va","vb","vc","ia","ib","ic"))}/6.\n'
        if not complete:summary+='Partial readings cannot prove phase balance or healthy operation.\n'
        if not cm['balanced']:summary+='Balanced power/impedance equations are disabled until balance is confirmed or compatible waveforms are used.\n'
        self.last=dict(inputs=self.form_data(),results=rows,findings=findings,localization=loc,curves={k:[x.tolist() for x in getattr(self,k)] for k in ('occ','scc') if getattr(self,k) is not None})
        self.result.delete(*self.result.get_children())
        # Known results first, followed by explicit unresolved values and their prerequisites.
        for j,r in enumerate(sorted(rows,key=lambda r:r['value'] is None)):
            tag='unknown' if r['value'] is None else 'estimated' if 'estimat' in r['origin'].lower() or 'Test-derived' in r['origin'] or 'Assumed' in r['origin'] else 'odd' if j%2 else ''
            self.result.insert('','end',values=[show(r.get(k)) for k in ('quantity','value','unit','origin','basis')],tags=(tag,) if tag else ())
        loc_block=f"FAULT LOCALIZATION (heuristic evidence fusion, coverage {loc['coverage_pct']:.0f}%)\n{loc['status']}"
        if loc['next_tests']:loc_block+="\nNext test to fill gap: "+loc['next_tests'][0]
        text_set(self.evidence,summary+'\n'+loc_block+'\n\n'+'\n\n'.join(f"{x['level'].upper()}  {x['title']}\n{x['evidence']}\n{x['limitation']}" for x in findings)+'\n\n'+loc['disclaimer'])
        self.status.set(f'Live diagnosis • {len(v)} known or derived values • {len(alerts)} warning(s). Double-click a result for its equation.')
        self.update_studio(d,cm,alerts)
        return cm

    def wave_features_if_matched(self,d):
        if self.wave_summary is not None and self.wave_snapshot and all(str(d.get(k))==str(v) for k,v in self.wave_snapshot.items()):
            return {k:self.wave_summary[k] for k in ('voltage_negative_pct','current_negative_pct')}
        return {}

    def capture(self):
        if not messagebox.askyesno('Healthy reference','Do you independently know this exact machine and operating condition to be healthy?'):return
        d=self.form_data()
        if not d['machine_id'].strip() or d['origin'] not in ('User measured','Experimental recording'):raise ValueError('A verified real baseline needs a physical machine ID and measured provenance.')
        if any(numeric(d[k]) is None for k in ('va','vb','vc','ia','ib','ic')):raise ValueError('Complete all six RMS readings.')
        self.reference=d;(self.home/'baseline.json').write_text(json.dumps(d,indent=2));self.run();self.status.set('Healthy reference saved locally. Match operating conditions before comparison.')

    def save_candidate_only(self):
        self.run()
        record=self.catalog.save_candidate(self.last)
        for refresh in self._db_refresh.values():refresh()
        self.status.set('Candidate saved to its family database: '+record+' (not a healthy reference).')
        return record

    def save_case(self):
        self.run()
        if not self.form['machine_id'].get().strip():raise ValueError('Enter a machine ID before saving.')
        path=filedialog.asksaveasfilename(defaultextension='.json',filetypes=[('Case JSON','*.json')])
        if path:
            Path(path).write_text(json.dumps(self.last,indent=2,allow_nan=False),encoding='utf-8')
            self.save_candidate_only()

    def open_case(self):
        p=filedialog.askopenfilename(filetypes=[('Case JSON','*.json')])
        if p:
            self.load_candidate_snapshot(json.loads(Path(p).read_text(encoding='utf-8-sig')))

    def load_candidate_snapshot(self,saved):
        d=saved['inputs']
        defaults={'parameter_unit':'Ohm','model_role':'Entered case model','rated_power_kind':'Unspecified','rated_pf_type':'Unknown','flux':'Unknown','origin':'User measured','threshold':'5','reactive_direction':'Unknown','network':'Unknown','saturation':'Unknown','rotor':'Unknown','use_rated_V':'No','use_rated_PF':'No','test_circuit_model':'Circle only'}
        from .core.diagrams import monotonic
        curves={k:monotonic(*curve) for k,curve in saved.get('curves',{}).items() if k in ('occ','scc')}
        self.reset_case_views()
        for k,v in self.form.items():v.set(d.get(k,defaults.get(k,'')))
        self.occ=curves.get('occ');self.scc=curves.get('scc')
        self.machine_metadata={k:d[k] for k in ('phase_system','sequence','winding','pole_winding','armature','excitation','rotor_circuit','starting','braking') if k in d}
        self.balanced.set(bool(d.get('balanced')));self.same.set(False)
        self.wave_summary=None;self.wave=None;self.wave_path=None;self.wave_snapshot={}
        self.run();self.go('Main / diagnosis')

    def open_saved_candidate(self):
        candidates=self.catalog.list_candidates()
        if not candidates:raise ValueError('No locally saved candidates.')
        win=tk.Toplevel(self.root);win.title('Choose saved candidate');win.geometry('720x380')
        ttk.Label(win,text='Explicitly load a saved candidate into Main. References and other records are not loaded.').pack(anchor='w',padx=8,pady=7)
        t=table(win,['Record','Machine','Family','Provenance'],[210,170,115,150])
        for row in candidates:t.insert('','end',values=row)
        def load():
            sel=t.selection()
            if not sel:return
            record=t.item(sel[0],'values')[0]
            self.load_candidate_snapshot(self.catalog.load_candidate(record));win.destroy()
        ttk.Button(win,text='Load selected candidate',command=lambda:self.safe(load)).pack(pady=8)

    def import_wave(self,path=None,headerless=False):
        path=path or file_dialog('Synchronized waveform CSV / XLSX')
        if not path:return
        if headerless:
            d=pd.read_csv(path,header=None)
            messagebox.showinfo('Confirm mapping','The supplied generator files have no headers. Confirm column indices (1-based), units, phase-neutral voltage and current direction from documentation; defaults are NOT verified.')
            mapping=simpledialog.askstring('Column indices','Enter 7 indices in order: time(s), Va,Vb,Vc (phase V), Ia,Ib,Ic (phase A), e.g. 1,2,3,4,6,7,8')
            if not mapping:return
            inds=[int(x)-1 for x in mapping.split(',')]
            if len(inds)!=7 or len(set(inds))!=7 or min(inds)<0 or max(inds)>=d.shape[1]:raise ValueError('Invalid distinct column indices.')
            d=d.iloc[:,inds];d.columns=['time_s','va','vb','vc','ia','ib','ic']
            if not messagebox.askyesno('Confirm units','Have you confirmed the selected channels are time in seconds, phase-to-neutral voltages in volts, and phase currents in amps? Current must be inward-positive. Choose No to stop.'):return
        else:
            sheets=read_sheets(path);name=next(iter(sheets))
            if len(sheets)>1:
                name=simpledialog.askstring('Worksheet','Select: '+', '.join(sheets),initialvalue=name)
                if name is None:return
                if name not in sheets:raise ValueError('Unknown worksheet.')
            d=sheets[name];d.columns=[str(c).strip().lower() for c in d.columns]
        required=['time_s','va','vb','vc','ia','ib','ic']
        if not set(required)<=set(d.columns):raise ValueError('Expected columns: '+', '.join(required)+' (phase-neutral voltages; inward-positive winding phase currents).')
        if self.machine_metadata.get('phase_system','Three-phase')!='Three-phase':raise ValueError('Waveform analysis requires three phases.')
        if self.form['connection'].get()!='Y':raise ValueError('Waveform-to-line RMS import currently supports Y connections only.')
        f=numeric(self.form['frequency'].get(),True)
        if not headerless and not messagebox.askyesno('Confirm basis','Are the voltages phase-to-neutral volts and current channels inward-positive phase amps, synchronized in seconds?'):return
        t=d.time_s.to_numpy(float);v=d[['va','vb','vc']].to_numpy(float);i=d[['ia','ib','ic']].to_numpy(float)
        if self.form['mode'].get()=='Generator':
            # mapping confirmation explicitly asks for inward-positive data
            pass
        self.link_case_scope(self.form_data())
        self.wave_summary=waveform_summary(t,v,i,f);s=self.wave_summary
        vl=v-np.roll(v,-1,axis=1)
        for k,n in zip(('va','vb','vc','ia','ib','ic'),np.r_[np.sqrt(np.mean(vl*vl,axis=0)),s['irms']]):self.form[k].set(str(float(n)))
        self.form['origin'].set('Experimental recording');self.form['active_W'].set(str(s['active_W']));self.form['reactive_var'].set('');self.form['pf'].set('')
        self.balanced.set(False);self.wave=(t,v,i);self.wave_path=str(path)
        self.wave_snapshot={k:self.form[k].get() for k in ('machine_id','frequency','connection','va','vb','vc','ia','ib','ic','active_W','family','mode')}
        self.run();self.go('Main / diagnosis');self.status.set('Waveform imported. Sequence and power estimates use direct time-domain calculations.')


def main():
    root=tk.Tk()
    App(root)
    root.mainloop()

if __name__=="__main__":
    main()
