# Copyright (c) 2026 slamat47yacine-boop | AC Machine Diagnostics
"""Automatic local reference library. Measurements never flow from reference rows into Main."""
import os,math,statistics,json
from pathlib import Path
from tkinter import ttk
from .shared.ui import fig_panel,txt,text_set
from .studio import samples
from .core.estimation import estimate
from openpyxl import Workbook,load_workbook
from openpyxl.styles import Font,PatternFill
from openpyxl.worksheet.datavalidation import DataValidation

required='record_id machine_id family mode connection frequency pole_pairs conditions role source'.split()
channels='va vb vc ia ib ic active_W reactive_var field_A speed_rpm'.split()
optional='rated_voltage rated_current rated_power_W rated_apparent_VA rated_pf rotor flux saturation reactive_direction balanced pf rs xs rr xr rm xm xd xq test_frequency v0 i0 p0 vsc isc psc leakage_split test_circuit_model occ_E scc_I test_excitation'.split()
headers=required+channels+optional
enums=dict(family=['Asynchronous','Synchronous'],mode=['Motor','Generator','Compensator'],connection=['Y','Delta'],role=['candidate','healthy','fault'],reactive_direction=['Inductive','Capacitive','Unknown'],balanced=['Yes','No'],test_circuit_model=['Circle only','Approximate test circuit'],flux=['Radial','Axial','Unknown'],saturation=['Saturated','Unsaturated','Unknown'],rotor=['Squirrel cage','Wound rotor','Cylindrical','Salient pole','Permanent magnet','Unknown'])
headers+=['fault_label']
def create(path):
    book=Workbook();guide=book.active;guide.title='Guide';guide.column_dimensions['A'].width=115
    for t in ['AC DIAGNOSTICS   /   Operating records','Copy the Records tab for additional sheets. All data tabs share one header row. Save and close Excel.','One row per operating point. First ten columns required. Unique record_id across the whole file.','conditions = consistent load / test / supply identifier. Exact match required for healthy comparisons.','candidate = open in Main. healthy = independently verified. fault = confirmed, requires fault_label.','Line RMS V and A, total W and var positive into machine, Hz, rpm, ohms per winding, field current A.','pole_pairs = poles / 2. Use PF magnitude 0 to 1. Leave unknowns blank. Zero is a reading.','Use numeric cells, no formulas. Include all three currents for pattern matching. Enter actual observations only.','Test voltages and currents are line values except OCC and SCC phase values. Enter powers in W.','The Example sheet is ignored. Use a unique source and machine ID. Reopen the app or select Refresh Excel.']:
        guide.append([t])
    for title in ('Records','Example'):
        w=book.create_sheet(title);w.append(headers);w.freeze_panes='C2';w.auto_filter.ref=w.dimensions
        if title=='Example':
            row=dict(samples()[4]['inputs'],record_id='EX-01',role='candidate',balanced='No')
            w.append([row.get(k) for k in headers])
        for c in w[1]:
            w.column_dimensions[c.column_letter].width=max(17,len(c.value)+4,34 if c.value in ('source','conditions') else 0)
            c.fill=PatternFill('solid',fgColor='145669' if c.value in required else '33455C');c.font=Font(color='FFFFFF',bold=True)
            if c.value in enums:
                dv=DataValidation(type='list',formula1='"'+','.join(enums[c.value])+'"',allow_blank=True,showErrorMessage=True);w.add_data_validation(dv);dv.add(f'{c.column_letter}2:{c.column_letter}10001')
    guide['A1'].font=Font(bold=True,color='145669',size=15)
    with path.open('xb') as f:book.save(f)
def _num(x):
    s=str(x).strip()
    if ',' in s and '.' not in s and s.count(',')==1:
        s=s.replace(',','.')
    return float(s)

def read(path):
    b=load_workbook(path,read_only=True);result=[];ids=set()
    try:
        for w in b:
            if w.title in ('Guide','Example'):continue
            rows=iter(w.values);cols=list(next(rows,()))
            while cols and cols[-1] is None:cols.pop()
            if not cols:continue
            if set(required)-set(cols) or set(cols)-set(headers) or len(set(cols))!=len(cols):raise ValueError(w.title+' • copy the Records headers.')
            for n,row in enumerate(rows,2):
                d={k:str(x).strip() for k,x in zip(cols,row) if x is not None and str(x).strip()}
                if not d:continue
                try:
                    for k in required:
                        if not d.get(k):raise ValueError('Missing '+k)
                    if d['record_id'] in ids:raise ValueError('Duplicate record_id')
                    ids.add(d['record_id'])
                    for k,x in d.items():
                        if x.startswith('='):raise ValueError('Paste values for '+k)
                        if k in enums and x not in enums[k]:raise ValueError('Invalid '+k)
                        if k not in required+['fault_label'] and k not in enums or k in ('frequency','pole_pairs'):
                            if not math.isfinite(_num(x)) or (k not in ('active_W','reactive_var') and _num(x)<0):raise ValueError('Check '+k)
                            d[k]=str(_num(x))
                    if _num(d['frequency'])<=0 or _num(d['pole_pairs'])<1 or not _num(d['pole_pairs']).is_integer():raise ValueError('Check Hz and pole pairs')
                    if d['role']=='fault' and not d.get('fault_label'):raise ValueError('Missing fault_label')
                    d['balanced']=d.get('balanced')=='Yes'
                    if any(x['level']=='Invalid' for x in estimate(d)['findings']):raise ValueError('Inconsistent electrical values')
                    result.append(d)
                except Exception as e:raise ValueError(f'{w.title} row {n}: {e}') from e
        return result
    finally:b.close()
def signature(d):
    return tuple(str(d.get(k,'')).strip().casefold() for k in ('machine_id','family','mode','connection','conditions'))+tuple(_num(d.get(k) or 0) for k in ('frequency','pole_pairs'))
def compare(d,records):
    same=[r for r in records if r['role']=='healthy' and signature(r)==signature(d) and d.get('conditions','').strip()]
    residuals=[]
    for k in channels:
        xs=[float(r[k]) for r in same if k in r]
        if not xs or str(d.get(k,'')).strip()=='':continue
        m=statistics.mean(xs);x=float(d[k]);sd=statistics.stdev(xs) if len(xs)>=5 else 0
        residuals.append((k,x,m,len(xs),(x-m)/sd if sd>0 else None))
    return residuals
def pattern(d):
    if not all(str(d.get(k,'')).strip() for k in ('ia','ib','ic')):return
    a=[float(d[k]) for k in ('ia','ib','ic')];m=sum(a)/3
    if m>0:return [x/m for x in a]
def rank(d,bank):
    a=pattern(d)
    if not a:return []
    candidates=[]
    for r in bank:
        if r['role']=='candidate' or any(d.get(k)!=r.get(k) for k in ('family','mode','connection')):continue
        if any(_num(d.get(k) or 0)!=_num(r[k]) for k in ('frequency','pole_pairs')):continue
        b=pattern(r)
        if b is None:continue
        dist=math.dist(a,b)/math.sqrt(3)
        candidates.append((dist,r.get('fault_label','Healthy') if r['role']=='fault' else 'Healthy',r['record_id'],r['source']))
    return sorted(candidates)[:4]

class ReferenceDesk:
    def evidence_page(self,p):
        self.heading(p,'Evidence & data','One workbook for all machines. Candidate rows are excluded from reference matching.')
        self.bookpath=self.home/'AC_Records.xlsx';self.bank=[];self.bookstamp=None;self.bookerror=''
        row=ttk.Frame(p);row.pack(fill='x')
        for label,fn in [('Open Excel',lambda:os.startfile(str(self.bookpath))),('Refresh Excel',self.refresh_bank),('Load selected row',self.use_record)]:
            ttk.Button(row,text=label,command=lambda f=fn:self.safe(f)).pack(side='left')
        self.rowpick=ttk.Combobox(row,state='readonly',width=38);self.rowpick.pack(side='left',padx=4)
        self.bankinfo=txt(p,7);self.bankfig,self.bankcanvas=fig_panel(p)
        self.read_bank()
    def refresh_bank(self):
        self.bookstamp=None;self.read_bank();self.refresh_live()
    def use_record(self):
        from tkinter import messagebox
        i=self.rowpick.current()
        if i<0 or i>=len(self.bank):raise ValueError('Select a candidate row first.')
        if not messagebox.askyesno('Excel','Replace current inputs and attachments with the selected candidate?'):return
        d=dict(self.bank[i],origin='Estimated',rated_power_kind='Unspecified')
        self.load_candidate_snapshot({'inputs':d})
        self.status.set('Excel candidate loaded. Verify measurement provenance in Main before capturing a healthy reference.')
    def read_bank(self):
        try:
            if not self.bookpath.exists():create(self.bookpath)
            stamp=self.bookpath.stat().st_mtime_ns
            if stamp==self.bookstamp:return
            rows=read(self.bookpath);self.bookstamp=stamp;self.bookerror=''
        except Exception as e:rows=[];self.bookstamp=None;self.bookerror='Excel disabled: '+str(e)
        self.bank=sorted(rows,key=lambda x:x['role']!='candidate')
        self.rowpick.configure(values=[r['record_id']+' / '+r['machine_id'] for r in self.bank if r['role']=='candidate'])
        self.rowpick.set('')
        if self.bank and self.bank[0]['role']=='candidate':self.rowpick.current(0)
    def reference_check(self,d):
        self.read_bank()
        cases=samples()
        builtin=[dict(cases[i]['inputs'],role=role,record_id='Published '+role,fault_label='Phase A open') for i,role in [(4,'healthy'),(5,'fault')]]
        self.distances=rank(d,builtin+self.bank);self.resids=compare(d,self.bank)
        items=[]
        def add(title,evidence,limit):items.append(dict(level='Info',title=title,evidence=evidence,limitation=limit))
        if self.bookerror:add('Check workbook',self.bookerror,'External comparisons withheld.')
        if self.distances and str(d.get("source",""))!=self.distances[0][-1] and self.distances[0][0]<=0.15:
            z,label,rid,source=self.distances[0]
            add('Closest current shape: '+label,f'{rid} | RMS distance {z:.4g} | {source}','Phase currents divided by their mean. Similarity alone cannot establish health or fault. Published examples may match themselves.')
        if self.resids:
            add('Matched healthy records',', '.join(f'{k}: {x-m:+.4g} (n={n})'+(f' z={z:+.2f}' if z is not None else '') for k,x,m,n,z in self.resids),'Difference from the matched sample mean. z shown with at least five readings and nonzero sample spread.')
        return items
    def draw_bank(self):
        lines=[str(self.bookpath),self.bookerror or f'{len(self.bank)} Excel rows • two published current patterns • startup model remains separate.','Ranked by normalized current distance (lower is closer, no probability).']
        lines.extend(f'{i+1}. {label}   {dist:.4g}   {rid}' for i,(dist,label,rid,_) in enumerate(self.distances))
        if not self.distances:lines.append('No compatible labelled pattern. Need three currents, matching family, mode, Y/Delta, Hz and pole pairs.')
        text_set(self.bankinfo,'\n'.join(lines))
        self.bankfig.clear();a,b=self.bankfig.subplots(1,2)
        rows=[r for r in self.resids if r[0] in ("ia","ib","ic")]
        if rows:
            x=range(len(rows));a.bar([i-.18 for i in x],[r[1] for r in rows],.36,label='Candidate',color='#e98331');a.bar([i+.18 for i in x],[r[2] for r in rows],.36,label='Healthy mean',color='#127590');a.set_xticks(list(x),[r[0] for r in rows],rotation=45);a.legend(fontsize=8)
            a.set_title('Line current (A)',fontsize=10)
        else:a.text(.5,.5,'No matched current rows\nCheck machine ID and conditions',ha='center',transform=a.transAxes);a.axis('off')
        zs=[r for r in self.resids if r[-1] is not None]
        if zs:
            b.axvspan(-2,2,color='#daf3eb');b.barh([r[0] for r in zs],[r[-1] for r in zs],color='#bd6037');b.set_title('Deviation / sample SD',fontsize=10)
        else:b.text(.5,.5,'Standardized residuals need\n5+ healthy values with spread',ha='center',transform=b.transAxes);b.axis('off')
        self.bankcanvas.draw_idle()
