# Copyright (c) 2026 slamat47yacine-boop | AC Machine Diagnostics
"""Small experimental classifier. One recording = one sample.
Class/motor confounding prevents independent-machine validation."""
import numpy as np
from pathlib import Path
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import StratifiedKFold,cross_val_predict
from sklearn.metrics import classification_report,confusion_matrix
from .catalog import DATA,recording_index
FEATURES=['rms_per_test_V','crest','kurtosis','rms_last_first','mean_abs_diff_over_rms','cycle_rms_cv']
def load_raw(p):
    p=Path(p)
    if p.suffix.lower()=='.dat':
        from io import StringIO
        a=np.loadtxt(StringIO(p.read_text(encoding='utf-8-sig').replace(',','.')))
    else:
        d=pd.read_csv(p); 
        if not {'time_s','signal'}<=set(d): raise ValueError('CSV requires time_s and signal headers.')
        a=d[['time_s','signal']].to_numpy(float)
    if a.shape[1]!=2: raise ValueError('Require time and one raw current signal.')
    return a[:,0],a[:,1]
def extract(t,x,voltage):
    t=np.asarray(t,float);x=np.asarray(x,float)
    if len(t)<100 or len(t)!=len(x) or not np.isfinite(t).all() or not np.isfinite(x).all() or np.any(np.diff(t)<=0) or voltage<=0: raise ValueError('Invalid time series or voltage.')
    fs=1/np.median(np.diff(t))
    if not 1000<=fs<=1300: raise ValueError('Acquisition rate outside training domain (~1150.7 Hz).')
    if np.max(np.abs(np.diff(t)-1/fs))>.05/fs: raise ValueError('Nonuniform sampling.')
    # Detect energized interval by rolling RMS. Fixed post-onset duration avoids
    # learning file length or the discontinuous -10 plateau present in raw files.
    w=round(fs*.04); roll=np.sqrt(np.convolve(x*x,np.ones(w)/w,mode='valid'))
    finite=roll[roll<3]; peak=np.percentile(finite,95) if len(finite) else 0
    ids=np.flatnonzero(roll>max(.08,.25*peak))
    if not len(ids): raise ValueError('No energized interval.')
    start=ids[0]; n=round(.4*fs); a=x[start:start+n]
    if len(a)!=n or np.any(abs(a)>=9.99): raise ValueError('Incomplete or clipped/sentinel-like startup segment.')
    r=np.sqrt(np.mean(a*a));sd=np.std(a)
    if r<.08 or sd<.05: raise ValueError('Insufficient active signal.')
    chunks=np.array_split(a,8); envelope=np.array([np.sqrt(np.mean(c*c)) for c in chunks])
    return np.array([r/voltage,max(abs(a))/r,np.mean(((a-a.mean())/sd)**4),envelope[-1]/envelope[0],np.mean(abs(np.diff(a)))/r,np.std(envelope)/np.mean(envelope)])
def collect():
    rows=[]; excluded=[]
    for rec in recording_index():
        if rec['family']!='asynchronous':continue
        try:
            t,x=load_raw(DATA/rec['path']); f=extract(t,x,rec['test_voltage_V'])
            rows.append(dict(record_id=rec['id'],machine_group=rec['id'].split('_')[0],condition=rec['label'],voltage=rec['test_voltage_V'],**dict(zip(FEATURES,f))))
        except ValueError as e: excluded.append((rec['id'],str(e)))
    return pd.DataFrame(rows),excluded
def train():
    df,excluded=collect(); X=df[FEATURES].to_numpy(); y=df.condition.to_numpy()
    k=min(5,int(df.condition.value_counts().min()))
    if k<2: raise ValueError('Too few usable recordings in at least one class.')
    splits=StratifiedKFold(k,shuffle=True,random_state=42)
    candidates={'Logistic regression':make_pipeline(StandardScaler(),LogisticRegression(max_iter=2000,class_weight='balanced',random_state=42)),
                'Random forest':RandomForestClassifier(n_estimators=200,max_depth=4,class_weight='balanced',random_state=42,n_jobs=1)}
    metrics={}; labels=sorted(set(y))
    for name,m in candidates.items():
        pred=cross_val_predict(m,X,y,cv=splits)
        metrics[name]={'report':classification_report(y,pred,labels=labels,output_dict=True,zero_division=0),'confusion':confusion_matrix(y,pred,labels=labels).tolist()}
        m.fit(X,y)
    # Preselect forest, do not present best-on-CV score as independent test.
    return candidates['Random forest'],df,dict(folds=k,labels=labels,metrics=metrics,excluded=excluded,selected='Random forest',validated=False,
            limitation='Recording-level cross-validation only; physical motor and condition confounded. Raw channel scale not established. No calibrated probability or unseen-machine validation.')
def predict(model,df,t,x,voltage):
    if not df.voltage.min()<=voltage<=df.voltage.max(): raise ValueError('Test voltage outside training range.')
    a=extract(t,x,voltage); lo=df[FEATURES].min().to_numpy();hi=df[FEATURES].max().to_numpy()
    if np.any(a<lo) or np.any(a>hi): raise ValueError('Feature vector outside observed training range; prediction withheld.')
    return str(model.predict(a.reshape(1,-1))[0]),a

class PortableForest:
    """Data-only random forest, avoiding executable serialized model files."""
    def __init__(self, model):
        self.classes=np.array(model['classes'])
        self.trees=model['trees']
    def predict(self,X):
        out=[]
        for row in X:
            scores=np.zeros(len(self.classes))
            for tree in self.trees:
                j=0
                while tree['left'][j]!=-1:
                    j=tree['left'][j] if row[tree['feature'][j]]<=tree['threshold'][j] else tree['right'][j]
                v=np.asarray(tree['value'][j],float)
                scores+=v/v.sum()
            out.append(self.classes[int(scores.argmax())])
        return np.array(out)

def save_bundle(model,df,metrics,path=DATA/'startup_model.json'):
    import json
    trees=[]
    for e in model.estimators_:
        t=e.tree_
        trees.append(dict(left=t.children_left.tolist(),right=t.children_right.tolist(),feature=t.feature.tolist(),
                          threshold=t.threshold.tolist(),value=t.value[:,0,:].tolist()))
    payload=dict(classes=model.classes_.tolist(),trees=trees,training=df.to_dict(orient='records'),metrics=metrics)
    Path(path).write_text(json.dumps(payload,separators=(',',':'),allow_nan=False),encoding='utf-8')

def load_bundle(path=DATA/'startup_model.json'):
    import json
    d=json.loads(Path(path).read_text(encoding='utf-8'))
    return PortableForest(d),pd.DataFrame(d['training']),d['metrics']
