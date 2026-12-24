"""Separate retained-year changes from within-year coverage selection.
Fits all panel variants on the intersection of their retained calendar years.
This matches years, not days; it is not a matched RdTools benchmark.
"""
from pathlib import Path
import sys,time,json
import pandas as pd,numpy as np
ROOT=Path(__file__).resolve().parent;sys.path.insert(0,str(ROOT/'repo/src'))
from soco_pv.double_ml import pipeline
from soco_pv.revision.estimadores import estimar_dml_general
rf=pipeline.build_rf
pipeline.build_rf=lambda *a,**k:rf(*a,**k).set_params(n_jobs=1)
BASE=ROOT/'real-all-2026-12-24';TEL=ROOT/'telemetry-all-2026-12-24';OUT=ROOT/'matched-coverage-2026-12-24';OUT.mkdir(exist_ok=True)
rows=pd.read_csv(OUT/'matched_coverage_years.csv').to_dict('records') if (OUT/'matched_coverage_years.csv').exists() else []
for i in range(1,22):
 sid=f'DS{i}'
 while not (BASE/sid/'complete.json').exists() or not (TEL/sid/'complete.json').exists():time.sleep(3)
 panels={};rates={}
 for folder,tag in [(BASE,'baseline')]+[(TEL,f'coverage_{q:g}') for q in [.8,.9,.95]]:
  panels[tag]=pd.read_csv(folder/sid/f'{tag}_panel.csv',parse_dates=['date'],float_precision='round_trip')
  rates[tag]=pd.read_csv(folder/sid/'rates.csv').set_index('panel').loc[tag,'dml_rate']
 sets=[set(p.year.unique()) for p in panels.values()];common=set.intersection(*sets)
 if all(s==sets[0] for s in sets):continue
 for tag,p in panels.items():
  if any(r['system']==sid and r['panel']==tag for r in rows):continue
  p=p[p.year.isin(common)].reset_index(drop=True)
  if len(common)<2:continue
  f=estimar_dml_general(p);d=f['diagnostics_df'];e0=f['mean_energy']-f['theta']*d.D_normalized.mean();r=-100*f['theta']/f['year_span']/e0
  row=dict(system=sid,panel=tag,full_rate=rates[tag],matched_year_rate=r,n=len(p),common_years=','.join(str(int(y)) for y in sorted(common)));rows.append(row);pd.DataFrame(rows).to_csv(OUT/'matched_coverage_years.csv',index=False);print(row,flush=True)
(OUT/'complete.json').write_text(json.dumps({'complete':True,'n_fits':len(rows)}))
