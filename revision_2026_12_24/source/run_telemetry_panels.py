"""Telemetry-aware coverage/reference checks on downloaded original plant CSVs.
Source 64ad05f. This supplements rather than overwrites original outputs.
"""
import argparse,sys,json,hashlib,time,concurrent.futures,traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parent
sys.path[:0]=[str(ROOT),str(ROOT/'repo/src')]

def analyze(sid,data_dir,outroot):
 import pandas as pd,numpy as np
 from sklearn.base import clone
 from doubleml import DoubleMLData,DoubleMLPLR
 from soco_pv.double_ml import pipeline
 from soco_pv.revision.especificacion import filtrar_lecturas,construir_panel
 from soco_pv.revision import estimadores as est
 from soco_pv.revision.contrafactual_panel import contrafactual_panel
 from validation_additional import fixed_reference_cf
 from telemetry_validation import coverage_panel
 original_rf=pipeline.build_rf
 def rf_serial(*args,**kwargs):return original_rf(*args,**kwargs).set_params(n_jobs=1)
 pipeline.build_rf=rf_serial
 meta=pipeline.SYSTEMS[sid];file=Path(data_dir)/meta.data_subdir/meta.file_name;out=Path(outroot)/sid;out.mkdir(parents=True,exist_ok=True)
 raw=pd.read_csv(file,usecols=list(pipeline.RAW_COLUMN_MAP),parse_dates=['timestamp']).rename(columns=pipeline.RAW_COLUMN_MAP)
 raw=raw[raw.datetime.dt.year.between(2011,2021)].copy()
 inv={'system':sid,'file':meta.file_name,'size_bytes':file.stat().st_size,'sha256':hashlib.file_digest(file.open('rb'),'sha256').hexdigest(),'rows_window':len(raw),'start':str(raw.datetime.min()),'end':str(raw.datetime.max()),'duplicates':int(raw.datetime.duplicated().sum()),'offgrid':int((raw.datetime!=raw.datetime.dt.floor('5min')).sum())}
 filt,counts=filtrar_lecturas(raw);base,a=construir_panel(filt,sid,meteo='todas_filas');inv['base_audit']=a;inv['range_counts']=counts
 neg=raw.power_kw.lt(0);inv['negative_power']={'count':int(neg.sum()),'valid_ghi_le50_count':int((neg&raw.ghi_wm2.between(-20,50)).sum()),'quantiles':{str(k):float(v) for k,v in raw.loc[neg,'power_kw'].quantile([0,.01,.5,.99,1]).items()}}
 panels={};coverage=[]
 for threshold in [.8,.9,.95,1.]:
  try:
   p,audit=coverage_panel(raw,system=sid,threshold=threshold)
   p['date']=p.date.dt.tz_localize(None);audit['date']=audit.date.dt.tz_localize(None)
   tag=f'coverage_{threshold:g}';panels[tag]=p
   audit.to_csv(out/f'{tag}_audit.csv',index=False)
   coverage.append({'system':sid,'threshold':threshold,'n_days':len(p),'zero_days':int((p.energy_kwh==0).sum()),'days_before_annual_rule':int(audit.coverage_eligible.sum()),'years':','.join(map(str,sorted(p.year.unique()))),'calendar_days':len(audit),'energy_missing_days':int(audit.energy_kwh.isna().sum())})
  except Exception as e:coverage.append({'system':sid,'threshold':threshold,'error':str(e)})
 pd.DataFrame(coverage).to_csv(out/'coverage_summary.csv',index=False);(out/'input_audit.json').write_text(json.dumps(inv,indent=2))
 if any('error' in c for c in coverage):raise ValueError('Coverage audit failed; see coverage_summary.csv')
 del raw,filt
 rows=pd.read_csv(out/'rates.csv').to_dict('records') if (out/'rates.csv').exists() else []
 for tag,p in panels.items():
  if tag=='coverage_1':continue # coverage audit only, not a rate specification
  if any(r['panel']==tag and r['status']=='ok' for r in rows):continue
  p=p.dropna(subset=['energy_kwh','year']+pipeline.FEATURES).sort_values('date').reset_index(drop=True);p.to_csv(out/f'{tag}_panel.csv',index=False)
  if len(p)<50 or p.year.nunique()<2:
   rows.append({'system':sid,'panel':tag,'n':len(p),'status':'insufficient_data'});continue
  fit=est.estimar_dml_general(p);d=fit['diagnostics_df'];theta=fit['theta'];span=fit['year_span'];initial=fit['mean_energy']-theta*d.D_normalized.mean()
  x=np.column_stack([np.ones(len(d)),d.D_normalized,d[pipeline.FEATURES].to_numpy()]);coef=np.linalg.lstsq(x,d.energy_kwh,rcond=None)[0];oi=d.energy_kwh.mean()-coef[1]*d.D_normalized.mean()
  old={'tasa':float('nan')};new={'rate_pct_year':float('nan')};outside=float('nan')
  if tag=='coverage_0.9':
   old=contrafactual_panel(p,min_dias=200,agregacion='media',n_jobs=1);new,levels,ref=fixed_reference_cf(p)
   levels.to_csv(out/f'{tag}_cf_levels.csv',index=False);ref.to_csv(out/f'{tag}_cf_reference.csv',index=False);outside=float(levels.outside_marginal_range_weight.max())
  d.to_csv(out/f'{tag}_dml_diagnostics.csv',index=False)
  row=dict(system=sid,panel=tag,n=len(p),dml_rate=-100*theta/span/initial,ols_rate=-100*coef[1]/span/oi,cf_existing=old['tasa'],cf_candidate=new['rate_pct_year'],r2_y=fit['r2_nuisance_y'],year_min=int(p.year.min()),year_max=int(p.year.max()),initial_energy=initial,max_reference_outside_marginal=outside,status='ok')
  if tag=='coverage_0.9':
   pairs=[(s['train'],s['test']) for s in est.generar_pliegues(d.date,'bloques5')]
   obj=DoubleMLPLR(DoubleMLData(d[['energy_kwh','D_normalized']+pipeline.FEATURES],'energy_kwh','D_normalized',x_cols=pipeline.FEATURES),clone(est.construir_modelo('rf')),clone(est.construir_modelo('rf')),n_folds=5,draw_sample_splitting=False,score='partialling out');obj.set_sample_splitting(pairs);obj.fit(n_jobs_cv=1)
   check={'system':sid,'n':len(d),'theta_custom':theta,'theta_doubleml':float(obj.coef[0]),'abs_theta_difference':abs(theta-obj.coef[0]),'abs_se_difference':abs(fit['se']-obj.se[0]),'max_y_prediction_difference':float(np.max(np.abs(d.y_hat_oof-obj.predictions['ml_l'][:,0,0]))),'max_d_prediction_difference':float(np.max(np.abs(d.d_hat_oof-obj.predictions['ml_m'][:,0,0])))}
   (out/'doubleml_check.json').write_text(json.dumps(check,indent=2))
  rows.append(row);pd.DataFrame(rows).to_csv(out/'rates.csv',index=False);print(json.dumps(row),flush=True)
 pd.DataFrame(rows).to_csv(out/'rates.csv',index=False);(out/'complete.json').write_text(json.dumps({'system':sid,'finished':True}));return sid

def main():
 from soco_pv.double_ml.pipeline import SYSTEMS
 parser=argparse.ArgumentParser();parser.add_argument('--data-dir',type=Path,required=True);parser.add_argument('--out',type=Path,required=True);parser.add_argument('--wait-seconds',type=int,default=3600);a=parser.parse_args();a.out.mkdir(parents=True,exist_ok=True)
 submitted=set();done=[];fail=[];started=time.monotonic()
 with concurrent.futures.ProcessPoolExecutor(max_workers=4) as pool:
  futures={}
  while True:
   for sid,meta in SYSTEMS.items():
    if sid in submitted:continue
    f=a.data_dir/meta.data_subdir/meta.file_name
    if f.is_file():
     submitted.add(sid)
     if (a.out/sid/'complete.json').is_file():done.append(sid);continue
     futures[pool.submit(analyze,sid,a.data_dir,a.out)]=sid;print('START',sid,flush=True)
   for future in list(futures):
    if future.done():
     sid=futures.pop(future)
     try:done.append(future.result());print('DONE',sid,flush=True)
     except Exception as e:fail.append(sid);print('FAILED',sid,repr(e),flush=True);(a.out/f'{sid}_failure.txt').write_text(traceback.format_exc())
   (a.out/'progress.json').write_text(json.dumps({'submitted':sorted(submitted),'complete':done,'failed':fail,'missing_files':[s for s in SYSTEMS if s not in submitted],'seconds':round(time.monotonic()-started)},indent=2))
   if len(done)+len(fail)==len(SYSTEMS):break
   if not futures and time.monotonic()-started>a.wait_seconds:break
   time.sleep(5)
if __name__=='__main__':main()
