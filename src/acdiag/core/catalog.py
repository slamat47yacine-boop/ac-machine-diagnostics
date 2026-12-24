# Copyright (c) 2026 slamat47yacine-boop | AC Machine Diagnostics
"""Persistent unified database and immutable original recordings."""
import json,sqlite3,hashlib,re
from pathlib import Path
import pandas as pd
import numpy as np
DATA=Path(__file__).resolve().parents[1]/'data'
COLUMNS=['source','sheet','record_id','family','role','parameter','value','unit']
def read_sheets(path,header=0):
    path=Path(path)
    return pd.read_excel(path,sheet_name=None,header=header,dtype=object) if path.suffix.lower()=='.xlsx' else {'CSV':pd.read_csv(path,header=header,dtype=object)}
def clean(value):
    return None if pd.isna(value) else str(value)
def normalize(path,family='unknown',role='imported_unverified',header=0):
    records=[]
    for sheet,df in read_sheets(path,header).items():
        if set(COLUMNS)<=set(df.columns):
            for row in df[COLUMNS].itertuples(index=False,name=None):
                if pd.notna(row[2]) and pd.notna(row[5]): records.append(tuple(clean(v) or '' for v in row))
        else:
            for n,row in enumerate(df.itertuples(index=False,name=None),1):
                for key,val in zip(df.columns,row):
                    if pd.notna(val): records.append((Path(path).name,sheet,str(n),family,role,str(key),str(val),''))
    return records
def recording_index():
    rows=[]
    for p in sorted((DATA/'generator').glob('*.csv')):
        n=len(pd.read_csv(p,header=None))
        rows.append(dict(id=p.stem,family='synchronous',role='experimental_unlabelled',path=str(p.relative_to(DATA)),samples=n,
            label='Unlabelled generator experiment',source='https://doi.org/10.5281/zenodo.3235668',note='Headerless; confirm channel mapping, units and sign before electrical analysis.'))
    labels={'p0':'Healthy','p1':'One broken bar','p2':'Two broken bars','pi':'Damaged ring'}
    for p in sorted((DATA/'startup').glob('*.dat')):
        code,volt=p.stem.split('_'); rows.append(dict(id=p.stem,family='asynchronous',role='experimental_recording',path=str(p.relative_to(DATA)),samples=len(p.read_bytes().splitlines()),label=labels[code],test_voltage_V=int(volt),source='https://doi.org/10.5281/zenodo.17048028',note='Reduced-voltage startup; channel scale not established.'))
    return rows
class Catalog:
    def __init__(self,path):
        self.path=Path(path);self.path.parent.mkdir(parents=True,exist_ok=True)
        self.db=sqlite3.connect(path)
        self.db.execute('CREATE TABLE IF NOT EXISTS records (source TEXT,sheet TEXT,record_id TEXT,family TEXT,role TEXT,parameter TEXT,value TEXT,unit TEXT, UNIQUE(source,sheet,record_id,family,role,parameter,value,unit))')
        self.db.execute('CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY)')
        self.db.execute('CREATE TABLE IF NOT EXISTS candidate_cases (record_id TEXT PRIMARY KEY, machine_id TEXT, family TEXT, provenance TEXT, snapshot TEXT)')
        if not self.db.execute("SELECT 1 FROM meta WHERE key='seed_v04'").fetchone():
            raw=pd.read_excel(DATA/'unified.xlsx',sheet_name='Records',dtype=object)
            rows=[tuple(clean(v) or '' for v in row) for row in raw[COLUMNS].itertuples(index=False,name=None)]
            for rec in recording_index():
                for k,v in rec.items():
                    rows.append((rec['source'],rec['path'],rec['id'],rec['family'],rec['role'],k,str(v),'V' if k=='test_voltage_V' else ''))
            self.add(rows)
            self.db.execute("INSERT INTO meta VALUES ('seed_v04')");self.db.commit()
    def add(self,rows):
        prev=self.db.total_changes
        with self.db:self.db.executemany('INSERT OR IGNORE INTO records VALUES (?,?,?,?,?,?,?,?)',rows)
        return self.db.total_changes-prev
    def import_file(self,path,family,role,header=0):
        return self.add(normalize(path,family,role,header))
    def rows(self,family='All',search='',limit=None):
        q='SELECT * FROM records WHERE 1=1'; args=[]
        if family!='All': q+=' AND family=?';args.append(family)
        if search:q+=' AND (source LIKE ? OR parameter LIKE ? OR value LIKE ? OR record_id LIKE ?)';args.extend(['%'+search+'%']*4)
        q+=' ORDER BY source,sheet,record_id,parameter'
        if limit:q+=' LIMIT ?';args.append(limit)
        return self.db.execute(q,args).fetchall()
    def export(self,path,family='All'):
        pd.DataFrame(self.rows(family),columns=COLUMNS).to_csv(path,index=False)
    def save_candidate(self,snapshot):
        d=snapshot['inputs'];ident=str(d.get('machine_id','')).strip();family=str(d.get('family','')).lower()
        if not ident or family not in ('asynchronous','synchronous'):
            raise ValueError('Enter a machine ID and valid family before saving.')
        payload=json.dumps(snapshot,sort_keys=True,allow_nan=False,default=lambda x:x.item() if isinstance(x,np.generic) else str(x))
        # Fingerprint inputs + experiments, not display order or database-reference notes.
        signature=json.dumps({'inputs':d,'curves':snapshot.get('curves',{})},sort_keys=True,allow_nan=False)
        record=ident+'@'+hashlib.sha256(signature.encode('utf-8')).hexdigest()[:12]
        provenance=str(d.get('origin','Unknown'))
        role='candidate_illustrative' if provenance=='Illustrative example' else 'candidate_unverified'
        rows=[]
        def append(sheet,key,value,unit=''):
            if value is not None and str(value).strip():rows.append(('Local candidate',sheet,record,family,role,key,str(value),unit or ''))
        for k,v in d.items():append('Candidate inputs',k,v)
        for r in snapshot.get('results',[]):
            append('Candidate estimates',r.get('quantity','')+' ['+str(r.get('origin',''))+']',r.get('value'),r.get('unit',''))
        for n,r in enumerate(snapshot.get('findings',[])):
            append('Candidate diagnosis',str(n+1)+' '+r.get('title',''),r.get('level','')+': '+r.get('evidence',''))
        for kind,curve in snapshot.get('curves',{}).items():
            for n,(x,y) in enumerate(zip(*curve)):
                append('Candidate '+kind.upper(),f'{n+1} excitation',x,'A')
                append('Candidate '+kind.upper(),f'{n+1} response',y,'V' if kind=='occ' else 'A')
        with self.db:
            self.db.execute('INSERT OR IGNORE INTO candidate_cases VALUES (?,?,?,?,?)',(record,ident,family,provenance,payload))
            self.db.executemany('INSERT OR IGNORE INTO records VALUES (?,?,?,?,?,?,?,?)',rows)
        return record

    def list_candidates(self):
        return self.db.execute('SELECT record_id,machine_id,family,provenance FROM candidate_cases ORDER BY rowid DESC').fetchall()

    def load_candidate(self,record):
        row=self.db.execute('SELECT snapshot FROM candidate_cases WHERE record_id=?',(record,)).fetchone()
        if row is None:raise ValueError('Candidate record not found.')
        return json.loads(row[0])

    def diagnostic_context(self,d,findings):
        """Only qualitative, provenance-labelled DB context. Never graph inputs or automatic thresholds."""
        if not str(d.get('machine_id','')).strip():return []
        family=str(d.get('family','')).lower()
        symptoms=' '.join(x.get('title','').lower() for x in findings if x.get('level')=='Abnormal')
        terms=[]
        if 'current magnitude imbalance' in symptoms or 'near-zero current' in symptoms or 'current negative sequence' in symptoms:
            terms+=['current imbalance','negative-sequence current','negative sequence current']
        if 'voltage magnitude imbalance' in symptoms or 'voltage negative sequence' in symptoms:
            terms+=['voltage imbalance','voltage unbalance','negative-sequence voltage']
        if not terms:return []
        groups={}
        for source,sheet,record,parameter,value in self.db.execute("SELECT source,sheet,record_id,parameter,value FROM records WHERE family=? AND role='fault_knowledge'",(family,)):
            groups.setdefault((source,sheet,record),{})[parameter]=value
        out=[]
        for (source,sheet,record),g in groups.items():
            measured=str(g.get('Quantity measured','')).lower()
            if any(t in measured for t in terms):
                condition=g.get('Fault / condition','Related condition')
                verified=g.get('Verified from source?','Unknown')
                out.append(dict(level='Info',title='Database reference: '+condition,evidence='Qualitative symptom overlap; '+str(g.get('Source (author, year)',source)),limitation='Source verification: '+verified+'. Not a fault classification; no thresholds or model parameters imported.'))
                if len(out)>=3:break
        return out

    def close(self): self.db.close()
