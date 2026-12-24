"""Controlled real-data reference comparison; same fitted models, seed and holdout.
For each annual model compare all pooled held-out weather versus the same pool
excluding that year. This isolates evaluation-reference choice from training.
Three exploratory seeds, six representative systems selected for broad patterns.
"""
from pathlib import Path
import sys,json,time
import numpy as np,pandas as pd
from sklearn.ensemble import RandomForestRegressor
from validation_additional import FEATURES,rate_from_levels
ROOT=Path(__file__).resolve().parent
OUT=ROOT/'cf-controlled-2026-12-24';OUT.mkdir(exist_ok=True)
def compare(p,seed):
 rng=np.random.default_rng(seed);years=sorted(p.year.unique());train={};refs=[]
 for y in years:
  b=p[p.year==y].reset_index(drop=True);h=np.sort(rng.choice(len(b),int(np.ceil(.2*len(b))),replace=False));train[y]=b.drop(index=h)
  r=b.iloc[h][FEATURES].copy();r['year_ref']=y;r['weight']=1/(len(years)*len(h));refs.append(r)
 ref=pd.concat(refs,ignore_index=True);levels=[]
 for y in years:
  b=train[y];m=RandomForestRegressor(n_estimators=300,random_state=seed,n_jobs=1).fit(b[FEATURES],b.energy_kwh)
  pred=m.predict(ref[FEATURES]);other=ref.year_ref!=y;outside=((ref[FEATURES]<b[FEATURES].min())|(ref[FEATURES]>b[FEATURES].max())).any(axis=1)
  levels.append(dict(year=y,fixed=np.dot(ref.weight,pred),changing=np.dot(ref.loc[other,'weight'],pred[other])/ref.loc[other,'weight'].sum(),outside=ref.loc[outside,'weight'].sum()))
 l=pd.DataFrame(levels);return {'fixed':rate_from_levels(l.year,l.fixed)['rate_pct_year'],'changing_same_training':rate_from_levels(l.year,l.changing)['rate_pct_year'],'max_outside':l.outside.max()},l
rows=[]
for sid in ['DS1','DS3','DS7','DS10','DS17','DS21']:
 f=ROOT/'real-all-2026-12-24'/sid/'baseline_panel.csv'
 while not (f.parent/'complete.json').exists():time.sleep(5)
 p=pd.read_csv(f,parse_dates=['date'],float_precision='round_trip')
 for seed in [42,73,2026]:
  r,l=compare(p,seed);r.update(system=sid,seed=seed);rows.append(r);l.to_csv(OUT/f'{sid}_seed_{seed}_levels.csv',index=False);pd.DataFrame(rows).to_csv(OUT/'controlled_reference.csv',index=False);print(r,flush=True)
(OUT/'complete.json').write_text(json.dumps({'complete':True,'n':len(rows)}))
