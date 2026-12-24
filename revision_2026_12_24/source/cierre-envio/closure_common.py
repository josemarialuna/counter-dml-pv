"""Final-revision utilities. Keep original results and raw records immutable."""
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parent
AUDIT=ROOT.parent
sys.path[:0]=[str(AUDIT/'repo/src'),str(AUDIT)]
import numpy as np
import pandas as pd
from soco_pv.double_ml import pipeline
from soco_pv.revision import estimadores as est
_rf=pipeline.build_rf
pipeline.build_rf=lambda *a,**k:_rf(*a,**k).set_params(n_jobs=1)

def panel(sid,selection='baseline'):
    folder=AUDIT/('real-all-2026-12-24' if selection=='baseline' else 'telemetry-all-2026-12-24')
    return pd.read_csv(folder/sid/f'{selection}_panel.csv',parse_dates=['date'])

def fit_rates(p):
    p=p.sort_values('date').dropna(subset=pipeline.FEATURES+['energy_kwh']).reset_index(drop=True)
    f=est.estimar_dml_general(p)
    d=f['diagnostics_df'];D=d.D_normalized.to_numpy();Y=d.energy_kwh.to_numpy()
    X=np.column_stack([np.ones(len(d)),D,d[pipeline.FEATURES]])
    ols=np.linalg.lstsq(X,Y,rcond=None)[0][1]
    out={'n':len(d),'years':','.join(map(str,sorted(d.year.unique()))),'start':str(d.date.min().date()),'end':str(d.date.max().date()),'r2_y':f['r2_nuisance_y']}
    for name,t in [('dml',f['theta']),('ols',ols)]:
        e0=Y.mean()-t*D.mean()
        out[name]=-100*t/f['year_span']/e0
    return out
