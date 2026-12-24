from pathlib import Path
import sys,json,hashlib,importlib.metadata
import numpy as np,pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'repo/src'))
from soco_pv.revision.diagnostico import serie_r_mensual,ajustar_forma
OUT=ROOT/'real-validation-summary-24';OUT.mkdir(exist_ok=True)
BASE=ROOT/'real-all-2026-12-24';TEL=ROOT/'telemetry-all-2026-12-24'
rows=[];inv=[];checks=[];shapes=[];allrates=[];coverage=[]
fig,axes=plt.subplots(7,3,figsize=(8.25,10.6),constrained_layout=True)
for i in range(1,22):
 sid=f'DS{i}';assert (BASE/sid/'complete.json').exists(),sid+' baseline unfinished';assert (TEL/sid/'complete.json').exists(),sid+' telemetry unfinished'
 audit=json.loads((BASE/sid/'input_audit.json').read_text());inv.append(audit)
 b=pd.read_csv(BASE/sid/'rates.csv').query("panel=='baseline'").iloc[0]
 t=pd.read_csv(TEL/sid/'rates.csv');allrates.append(t)
 a=pd.read_csv(TEL/sid/'coverage_0.9_audit.csv');c=pd.read_csv(TEL/sid/'coverage_summary.csv');coverage.append(c)
 neg=a.n_invalid_power.sum();row=dict(system=sid,baseline_n=int(b.n),baseline_rate=b.dml_rate,baseline_cf=b.cf_existing,baseline_fixed_cf=b.cf_candidate,baseline_ols=b.ols_rate,
 median_telemetry=a.coverage_telemetry.median(),missing_energy_days=int(a.energy_kwh.isna().sum()),negative_readings=neg,negative_energy_kwh=a.negative_energy_kwh.sum(),zero_days=int(c.loc[c.threshold==.9,'zero_days'].iloc[0]),days_below_telemetry90=int((a.coverage_telemetry<.9).sum()),days_below_daylight_quality90=int((a.coverage_daylight.fillna(0)<.9).sum()),days_below_weather90=int((a[['coverage_ghi_wm2','coverage_temp_c','coverage_rainfall_mm']].min(axis=1)<.9).sum()))
 for threshold in [.8,.9,.95]:
  p=t[t.panel==f'coverage_{threshold:g}'];z=c[c.threshold==threshold].iloc[0];tag=str(int(threshold*100));row['n_'+tag]=int(z.n_days);row['years_'+tag]=z.years
  row['rate_'+tag]=p.dml_rate.iloc[0] if not p.empty and p.iloc[0].status=='ok' else np.nan
  if tag=='90' and not p.empty:
   for col in ['ols_rate','cf_existing','cf_candidate','r2_y','max_reference_outside_marginal']:row[col+'_90']=p.iloc[0].get(col,np.nan)
 rows.append(row)
 for folder,kind in [(BASE,'baseline'),(TEL,'coverage90')]:
  file=folder/sid/'doubleml_check.json'
  if file.exists():checks.append(dict(json.loads(file.read_text()),panel=kind))
 ax=axes.flat[i-1]
 for folder,tag,color,label in [(BASE,'baseline','0.65','Preceding panel'),(TEL,'coverage_0.9','#185a9d','90% coverage + quality')]:
  file=folder/sid/f'{tag}_dml_diagnostics.csv'
  if not file.exists():continue
  d=pd.read_csv(file,parse_dates=['date'],float_precision='round_trip');g=serie_r_mensual(d);q=ajustar_forma(g);q.update(system=sid,panel=tag)
  shapes.append(q);g.to_csv(OUT/f'{sid}_{tag}_monthly.csv',index=False)
  # Plot in one shared scale per system: denominator from preceding sample.
  g['r']=g.r*d.energy_kwh.mean()/pd.read_csv(BASE/sid/'baseline_panel.csv').energy_kwh.mean()
  monthly=g.set_index('inicio_mes').r.reindex(pd.date_range(g.inicio_mes.min(),g.inicio_mes.max(),freq='MS'))
  ax.plot(monthly.index,monthly.values,lw=.8,color=color,label=label)
 ax.axhline(0,color='.75',lw=.4);ax.set_title(sid,fontsize=8,loc='left');ax.tick_params(labelsize=6);ax.grid(axis='y',alpha=.15)
 if (i-1)%3==0:ax.set_ylabel('Residual (%)',fontsize=6)
fig.legend(*axes.flat[0].get_legend_handles_labels(),loc='outside lower center',ncols=2,fontsize=7)
fig.savefig(OUT/'real_residual_profiles.pdf');fig.savefig(OUT/'real_residual_profiles.png',dpi=150);plt.close(fig)
pd.DataFrame(rows).to_csv(OUT/'real_sensitivity_summary.csv',index=False)
pd.concat(allrates).to_csv(OUT/'telemetry_rates_all.csv',index=False);pd.concat(coverage).to_csv(OUT/'coverage_counts_all.csv',index=False)
pd.DataFrame(checks).to_csv(OUT/'real_doubleml_checks.csv',index=False);pd.DataFrame(shapes).to_csv(OUT/'real_temporal_shapes.csv',index=False)
(OUT/'raw_input_manifest.json').write_text(json.dumps(inv,indent=2))
frame=pd.DataFrame(rows);check=pd.DataFrame(checks)
meta=dict(n_systems=len(rows),n_raw_rows=sum(x['rows_window'] for x in inv),total_input_bytes=sum(x['size_bytes'] for x in inv),duplicates=sum(x['duplicates'] for x in inv),offgrid=sum(x['offgrid'] for x in inv),n_doubleml_checks=len(check),max_doubleml_errors=check[['abs_theta_difference','abs_se_difference','max_y_prediction_difference','max_d_prediction_difference']].max().to_dict(),max_abs_shift_90=float((frame.rate_90-frame.baseline_rate).abs().max()),max_shift_system=frame.iloc[(frame.rate_90-frame.baseline_rate).abs().argmax()].system,versions={k:importlib.metadata.version(k) for k in ['numpy','pandas','scikit-learn','doubleml','statsmodels','scipy','matplotlib']},source_commit='64ad05fbb4cac8e84a75a1e2a41f060103448dc7')
assert check.abs_theta_difference.max()<1e-10 and check.max_y_prediction_difference.max()<1e-10
(OUT/'real_validation_summary.json').write_text(json.dumps(meta,indent=2));print(json.dumps(meta,indent=2));print(frame[['system','baseline_rate','n_90','years_90','rate_80','rate_90','rate_95','cf_candidate_90']].to_string(index=False))
