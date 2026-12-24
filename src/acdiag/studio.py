# Copyright (c) 2026 slamat47yacine-boop | AC Machine Diagnostics
import tkinter as tk
from tkinter import ttk,messagebox,filedialog
import json,datetime,shutil,subprocess,unicodedata
from pathlib import Path
from .shared.ui import show,numeric
from .core.estimation import INFO
from .core.catalog import read_sheets
from .core.comparison import model_curves
from .engine import estimate_case

names=['AS | No load + locked rotor','AS | Loaded (mixed estimates)','SM | Zero PF + OCC / SCC','SM | Linear simulation','AS | Healthy half load','AS | Phase A open']
def samples():
    return json.loads(Path(__file__).with_name('examples08.json').read_text(encoding='utf8'))
def hints(d,cm):
    v=cm['values']
    out={}
    for k in d:
        key={'rated_voltage':'rated_V','rated_current':'rated_I','rated_apparent_VA':'rated_S'}.get(k,k)
        if k=='rated_power_W' and d.get('rated_power_kind')=='Electrical active power':key='rated_P'
        if k in ('occ_E','scc_I') and d[k]!='':out[k]=numeric(d[k])
        if key in INFO and key in v and k not in ('ia','ib','ic','va','vb','vc'):
            if d.get('parameter_unit')=='Per-unit' and k in 'rs xs xd xq rr xr xm rm leakage'.split():continue
            out[k]=v[key]
    return out

class Studio:
    def studio_bar(self,p):
        self.ghosts={}
        row=ttk.Frame(p);row.pack(fill='x',pady=3)
        self.pick=ttk.Combobox(row,values=names,state='readonly',width=30);self.pick.current(0);self.pick.pack(side='left')
        for title,fn in [('Load test',self.load_sample),('Import data',self.load_table),('Saved cases',self.open_saved_candidate),('LaTeX + PDF',self.export_study)]:
            ttk.Button(row,text=title,command=lambda f=fn:self.safe(f)).pack(side='left',padx=3)
        self.notice=tk.Label(p,anchor='w',justify='left',wraplength=800,padx=7,pady=5)
        self.notice.pack(fill='x')
    def load_sample(self):
        if self.form['machine_id'].get() or any(self.form[k].get() for k in ('ia','va','frequency','rs','active_W')):
            if not messagebox.askyesno('Load test','Replace current inputs and attachments? Save your case first to keep it.'):return
        self.load_candidate_snapshot(samples()[self.pick.current()])
    def keep_work(self):
        try:
            data={'inputs':self.form_data(),'curves':{k:[x.tolist() for x in getattr(self,k)] for k in ('occ','scc') if getattr(self,k) is not None},'external':bool(self.wave_path or self._candidate_ml)}
            tmp=self.home/'last08.tmp';tmp.write_text(json.dumps(data),encoding='utf8');tmp.replace(self.home/'last08.json')
        except Exception as e:messagebox.showwarning('Session could not be saved',str(e))
    def resume_work(self):
        p=self.home/'last08.json'
        if p.exists():
            try:
                data=json.loads(p.read_text(encoding='utf8'));self.load_candidate_snapshot(data)
                if data.get('external'):messagebox.showinfo('Session restored','Reattach external waveform or AI recordings to repeat those analyses.')
            except Exception as e:self.refresh_live();self.status.set('Check restored session: '+str(e))
    def load_table(self):
        path=filedialog.askopenfilename(filetypes=[('Candidate rows','*.csv *.xlsx')])
        if not path:return
        records=[]
        for sheet,df in read_sheets(path).items():
            for i,row in df.fillna('').iterrows():
                d={str(k).strip():str(x).strip() for k,x in row.items() if str(x).strip()}
                if not d.get('machine_id'):continue
                records.append((sheet,i+2,d))
        if not records:raise ValueError('Use machine_id and Main field names as headers. See candidate_template.csv in the project folder.')
        win=tk.Toplevel(self.root);win.title('Select candidate • replaces current form')
        choices=ttk.Combobox(win,width=60,state='readonly',values=[f"{s} / row {i} / {d['machine_id']}" for s,i,d in records]);choices.current(0);choices.pack(padx=12,pady=10)
        def apply():
            s,i,d=records[choices.current()];d=d.copy()
            unknown=set(d)-set(self.form)-{'balanced','phase_system','sequence'}
            if unknown:raise ValueError('Unknown headers: '+', '.join(sorted(unknown)))
            if d.get('family') not in ('Asynchronous','Synchronous') or d.get('mode') not in ('Generator','Motor','Compensator') or d.get('connection') not in ('Y','Delta'):raise ValueError('Specify family, mode and connection as shown in Main.')
            d['balanced']=d.get('balanced','').lower() in ('yes','true','1')
            d.setdefault('source',f'{Path(path).name} / {s} / {i}');d.setdefault('origin','Estimated')
            estimate_case(d)
            self.load_candidate_snapshot({'inputs':d});win.destroy()
        ttk.Button(win,text='Replace form with selected row',command=lambda:self.safe(apply)).pack(pady=8)
    def display_auto(self,vals,d,msg,warn=True):
        self.notice.configure(text=msg,fg='#882d19' if warn else '#075b59',bg='#ffeadb' if warn else '#d5f0ee')
        for w in self.ghosts.values():w.place_forget()
        for k,x in vals.items():
            var=self.form.get(k);entry=getattr(var,'entry_widget',None)
            if entry is None or str(var.get()).strip():continue
            if k not in self.ghosts:
                w=self.ghosts[k]=tk.Label(entry,bg='#e2f6f3',fg='#04645e',anchor='w',font=('Segoe UI',9))
                w.bind('<Button-1>',lambda e,w=w,t=entry:(w.place_forget(),t.focus_set()))
                entry.bind('<FocusIn>',lambda e,w=w:w.place_forget(),add='+')
                entry.bind('<FocusOut>',self.schedule_run,add='+')
            w=self.ghosts[k];w.configure(text=' Auto  '+show(x))
            if not hasattr(self.root.tk,'call') or str(self.root.tk.call('focus'))!=str(entry):w.place(x=2,y=2,relwidth=1,width=-4,relheight=1,height=-4)
    def update_studio(self,d,cm,alerts):
        v=cm['values'];tips=[]
        if self.bookerror:tips.append(self.bookerror)
        if alerts:tips.append(alerts[0]['title']+' • '+alerts[0]['evidence'])
        if not d['machine_id']:tips.append('Name the candidate.')
        if not d['frequency'] or not d['pole_pairs']:tips.append('Enter Hz and pole pairs (4 poles = 2 pairs).')
        if not cm['balanced']:tips.append('Balanced model off. Confirm balance only when justified.')
        if 'Q_abs' in v and 'reactive_var' not in v:tips.append('Select passive Q direction to sign reactive power.')
        if any(d.get(k) for k in ('v0','vsc','occ_E','scc_I','test_excitation')) and not d.get('test_frequency'):tips.append('Set AC test frequency in Experiments.')
        if d['family']=='Asynchronous' and d.get('vsc') and not v.get('xr'):tips.append('For rotor estimates select Approximate test circuit, provide Rs and leakage split.')
        self.display_auto(hints(d,cm),d,'  |  '.join(tips) or 'Linked • Auto values are estimates. Click to override. Clear an override to recalculate.',bool(tips))
    def export_study(self):
        folder=filedialog.askdirectory(title='Select a parent folder for the study')
        if not folder:return
        out=Path(folder)/datetime.datetime.now().strftime('AC_Study_%Y%m%d_%H%M%S_%f')
        result=self.write_study(out)
        messagebox.showinfo('Study export',result+'\n'+str(out))
    def write_study(self,out):
        cm=self.run();d=self.form_data();family=d['family']
        if not d['machine_id']:raise ValueError('Name the candidate before exporting.')
        self.sync_case_graphs(family,True);self.refresh_engine()
        out.mkdir(parents=True)
        (out/'case.json').write_text(json.dumps(self.last,default=str,indent=2),encoding='utf8')
        g=self._graph_controls[family];state=g['state']
        for k in ('nominal','candidate'):
            if state.get(k) is not None:state[k].to_csv(out/(k+'.csv'),index=False)
        lines=[r"""\documentclass[11pt,a4paper]{article}
\usepackage{graphicx,longtable}
\usepackage[margin=21mm]{geometry}
\setlength{\parindent}{0pt}
\setlength{\parskip}{4pt}
\sloppy
\begin{document}
{\LARGE\bfseries AC machine study}\par""",esc(d['machine_id'])+r' \quad '+esc(family+' / '+d['mode'])+r' \quad '+datetime.date.today().isoformat(),r'\section*{Diagnostic evidence}',esc(self.evidence.body if isinstance(getattr(self.evidence,'body',None),str) else self.evidence.get('1.0','end')).replace('\n',r'\par '),r'\section*{Model and limits}',esc(state.get('message','')),r'For balanced sinusoidal conditions, $S=\sqrt{3}V_L I_L$, $|Q|=\sqrt{S^2-P^2}$, $R_t=P/(3I_{ph}^2)$ and $X_t=Q/(3I_{ph}^2)$. Terminal impedance includes the load effect. Positive power enters the machine. With $p$ pole pairs, $n_s=60f/p$.']
        lines.append(r'\section*{Candidate inputs}\small\begin{longtable}{p{.33\linewidth}p{.59\linewidth}}')
        for k,x in d.items():
            if str(x).strip():lines.append(esc(k)+' & '+esc(x)+r'\\')
        lines.extend([r'\end{longtable}\section*{Results and derivations}',r'\begin{longtable}{p{.28\linewidth}p{.19\linewidth}p{.42\linewidth}}Quantity & Value & Origin and basis \\ \hline \endhead'])
        for r in self.last['results']:
            if r['value'] is not None:lines.append(' & '.join(map(esc,[r['quantity'],show(r['value'])+' '+r['unit'],r['origin']+' / '+r['basis']]))+r'\\')
        lines.append(r'\end{longtable}\normalsize')
        if self.last.get('localization'):
            loc=self.last['localization']
            lines.extend([r'\section*{Fault localization and diagnostic gaps}',esc(loc['status']+f" (evidence coverage {loc['coverage_pct']:.0f}%)"),r'\begin{longtable}{p{.48\linewidth}p{.18\linewidth}p{.26\linewidth}}Candidate location & Subsystem & Evidence score \\ \hline \endhead'])
            for h in loc['hypotheses']:
                lines.append(' & '.join(map(esc,[h['location'],h['subsystem'],f"{h['score']:.0f}/100"]))+r'\\')
            lines.append(r'\end{longtable}')
            if loc['next_tests']:
                lines.append(r'\textbf{Recommended next tests:}\par ')
                for i,t in enumerate(loc['next_tests'],1):lines.append(esc(f'{i}. {t}')+r'\par ')
            lines.append(esc(loc['disclaimer']))
        figures=[('Operating point',self.overviews[family][0]),('Selected characteristics',g['figure']),('Electrical diagram',self.circle_fig if family=='Asynchronous' else self.sync_fig)]
        if not self._time_imported:
            self.load_main_time(True)
            if self._time_frames:figures.append(('Time series / '+self.time_channel.get()+' / '+('recording' if 'Experimental waveform' in self._time_frames else 'reconstructed'),self.time_fig))
        elif self._time_frames:
            figures.append(('Time series / '+self.time_channel.get()+' / imported',self.time_fig))
        if self.resids:
            self.draw_bank();figures.append(("Matched evidence",self.bankfig))
        if self.field_config is not None:figures.append(('Normalized MMF / schematic field',self.field_fig))
        if self.occ is not None or self.scc is not None:
            from matplotlib.figure import Figure
            fig=Figure(figsize=(8,4),layout='constrained')
            for ax,data,title in zip(fig.subplots(1,2),(self.occ,self.scc),('OCC phase V','SCC phase A')):
                if data is None:ax.axis('off');continue
                ax.plot(*data,'o-');ax.set(xlabel='Excitation (A)',ylabel=title);ax.grid(alpha=.2)
            figures.append(('Experimental curves',fig))
        if getattr(self,'localization',None):
            self.draw_localization()
            figures.append(('Fault localization evidence',self.loc_fig))
        for i,(title,fig) in enumerate(figures):
            if not any(a.has_data() for a in fig.axes):continue
            fn=f'plot{i}.png';fig.savefig(out/fn,dpi=160,bbox_inches='tight')
            lines.extend([r'\clearpage\section*{'+esc(title)+'}',esc(d['machine_id']),r'\par\includegraphics[width=\linewidth,height=.78\textheight,keepaspectratio]{'+fn+'}'])
        lines.append(r'\end{document}')
        (out/'study.tex').write_text('\n'.join(lines),encoding='ascii')
        exe=shutil.which('pdflatex')
        if exe:
            try:
                with (out/'compile.txt').open('w') as log:
                    for _ in range(2):
                        subprocess.run([exe,'-no-shell-escape','-interaction=nonstopmode','-halt-on-error','study.tex'],cwd=out,stdout=log,stderr=subprocess.STDOUT,timeout=65,check=True)
                return 'study.pdf and editable study.tex ready.'
            except (OSError,subprocess.SubprocessError):pass
        from matplotlib.backends.backend_pdf import PdfPages
        from matplotlib.figure import Figure
        import textwrap
        paragraphs=[d['machine_id'],family+' / '+d['mode'],state.get('message','')]
        paragraphs.extend(x['title']+' | '+x['evidence']+' '+x['limitation'] for x in self.last['findings'])
        if self.last.get('localization'):
            loc=self.last['localization']
            paragraphs.append('FAULT LOCALIZATION: '+loc['status']+f" | coverage {loc['coverage_pct']:.0f}%")
            paragraphs.extend(f"  - {h['location']} [{h['subsystem']}]: {h['score']:.0f}/100" for h in loc['hypotheses'][:5])
            paragraphs.extend(f"  Next test: {t}" for t in loc['next_tests'])
        paragraphs.extend(str(k)+' = '+str(x) for k,x in d.items() if str(x).strip())
        paragraphs.extend(r['quantity']+' = '+show(r['value'])+' '+r['unit']+' | '+r['origin']+' | '+r['basis'] for r in self.last['results'] if r['value'] is not None)
        rows=[line for t in paragraphs for line in textwrap.wrap(t,85)]
        with PdfPages(out/'preview.pdf') as pdf:
            for j in range(0,len(rows),49):
                page=Figure(figsize=(8.3,11.7))
                page.text(.06,.95,'AC machine study   /   '+str(j//49+1),fontsize=16,color='#14586a')
                page.text(.06,.915,chr(10).join(rows[j:j+49]),va='top',fontsize=9,family='monospace',linespacing=1.35,parse_math=False)
                pdf.savefig(page)
            for title,fig in figures:
                if any(a.has_data() for a in fig.axes):pdf.savefig(fig,bbox_inches='tight')
        return 'Saved study.tex and preview.pdf (direct rendering). '+('LaTeX failed; see compile.txt.' if exe else 'Install pdfLaTeX to compile the source locally.')

def esc(x):
    mapping={'Ω':'ohm','√':'sqrt ','×':' x ','−':'-','Δ':'Delta','π':'pi','φ':'phi','≈':'~','′':"'",'–':'-','—':'-','•':' / ','²':'^2','³':'^3','°':' deg','±':'+/-','≤':'<=','≥':'>=','α':'alpha','β':'beta','γ':'gamma','δ':'delta','η':'eta','θ':'theta','λ':'lambda','μ':'mu','ρ':'rho','σ':'sigma','ω':'omega','Σ':'Sigma'}
    s=str(x).translate(str.maketrans(mapping))
    s=unicodedata.normalize('NFKD',s).encode('ascii','ignore').decode()
    special={'\\':r'\textbackslash{}','^':r'\textasciicircum{}','~':r'\textasciitilde{}','<':r'\ensuremath{<}','>':r'\ensuremath{>}'}
    return ''.join(special.get(c,'\\'+c if c in '#$%&_{}' else c) for c in s if c=='\n' or ord(c)>=32)
