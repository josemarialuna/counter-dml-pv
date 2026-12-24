"""Additional reproducible checks. Synthetic data only unless --data-dir is supplied.

Run with the repository's src on PYTHONPATH. New candidates do not replace the
paper's numerical results. Timezone: Australia/Darwin (no daylight saving).
"""
from __future__ import annotations
import argparse, json, importlib.metadata, sys
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.base import clone

FEATURES=['ghi_mean','temp_mean','rainfall']

def rate_from_levels(years, levels):
    years=np.asarray(years,dtype=float);levels=np.asarray(levels,dtype=float)
    if len(years)<2 or not np.isfinite(levels).all():
        raise ValueError('At least two finite annual levels are required')
    slope,initial=np.polyfit(years-years.min(),levels,1)
    if initial<=0:raise ValueError('Non-positive fitted initial reference')
    return {'rate_pct_year':float(-100*slope/initial),'initial':float(initial)}

def fixed_reference_cf(panel, *, min_days=200, seed=42, trees=300):
    """Candidate P02: reserve 20% within each year for ONE common X reference.

    All yearly models see precisely the same reference points and weights.
    Reference targets are never used. Each reference year has equal total weight.
    This tests the reference-sample defect, not temporal independence or overlap.
    Reports marginal extrapolation; this is not a joint-support guarantee.
    """
    data=panel.dropna(subset=FEATURES+['energy_kwh','year']).sort_values('date')
    counts=data.groupby('year').size();years=counts[counts>=min_days].index.tolist()
    if len(years)<2:raise ValueError('Insufficient retained years')
    rng=np.random.default_rng(seed);training={};reference=[]
    for year in years:
        block=data[data.year==year].copy().reset_index(drop=True)
        hold=np.sort(rng.choice(len(block),max(1,int(np.ceil(.2*len(block)))),replace=False))
        training[year]=block.drop(index=hold)
        x=block.iloc[hold][FEATURES].copy();x['reference_year']=year
        x['weight']=1/(len(years)*len(x));reference.append(x)
    ref=pd.concat(reference,ignore_index=True);levels=[]
    for year in years:
        tr=training[year];m=RandomForestRegressor(n_estimators=trees,random_state=seed,n_jobs=1)
        m.fit(tr[FEATURES],tr.energy_kwh)
        pred=m.predict(ref[FEATURES]);outside=((ref[FEATURES]<tr[FEATURES].min())|(ref[FEATURES]>tr[FEATURES].max())).any(axis=1)
        levels.append({'year':int(year),'n_train':len(tr),'n_reference':len(ref),
                       'reference_level':float(np.dot(ref.weight,pred)),
                       'outside_marginal_range_weight':float(ref.loc[outside,'weight'].sum())})
    levels=pd.DataFrame(levels)
    return rate_from_levels(levels.year,levels.reference_level),levels,ref

def coverage_panel(raw, *, system='TEST', threshold=.9, min_days_year=200,
                   min_weather_coverage=.9, max_night_import_kw=0.):
    """Candidate P01, non-imputing: explicit five-minute calendar and audit.

    Coverage and operation are separate. Missing power is never set to zero.
    Weather is aggregated independently of power. Zero-output days are retained.
    Negative power is invalid by default; optional small night imports may be set
    to zero ONLY with valid low GHI and an explicit, recorded physical tolerance.
    All days, including entirely missing days between file endpoints, are audited.
    Duplicate/off-grid timestamps fail rather than being silently averaged.
    """
    if raw.empty:raise ValueError('Empty raw table')
    if not 0<threshold<=1 or not 0<min_weather_coverage<=1:raise ValueError('Coverage thresholds must be in (0,1]')
    if max_night_import_kw<0:raise ValueError('Night-import tolerance must be non-negative')
    r=raw.copy();r['datetime']=pd.to_datetime(r.datetime)
    if r.datetime.dt.tz is None:r['datetime']=r.datetime.dt.tz_localize('Australia/Darwin')
    else:r['datetime']=r.datetime.dt.tz_convert('Australia/Darwin')
    if r.datetime.duplicated().any():raise ValueError('Duplicate timestamps require explicit resolution')
    if not (r.datetime==r.datetime.dt.floor('5min')).all():raise ValueError('Off-grid timestamps require explicit resolution')
    r=r.sort_values('datetime').set_index('datetime')
    idx=pd.date_range(r.index.min().floor('D'),r.index.max().floor('D')+pd.Timedelta(days=1),freq='5min',inclusive='left')
    r=r.reindex(idx);present=r.power_kw.notna()
    for col,lo,hi in [('ghi_wm2',-20,2000),('temp_c',-30,60),('rainfall_mm',0,500)]:
        r[col]=r[col].where(r[col].between(lo,hi))
    power=pd.to_numeric(r.power_kw,errors='coerce');finite=np.isfinite(power)
    small_night=finite&(power<0)&(power>=-max_night_import_kw)&r.ghi_wm2.notna()&(r.ghi_wm2<=50)
    corrected=power.mask(small_night,0);valid=np.isfinite(corrected)&(corrected>=0)
    r['energy_recorded']=corrected.where(valid)/12
    r['valid_power']=valid;r['observed_zero']=valid&(corrected==0)
    r['invalid_power']=present&~valid;r['night_corrected']=small_night
    r['daylight']=r.ghi_wm2>50;r['daylight_valid']=r.daylight&valid
    g=r.resample('D');day=pd.DataFrame(index=g.size().index)
    day['energy_kwh']=g.energy_recorded.sum(min_count=1)
    day['n_expected']=g.size();day['n_valid_power']=g.valid_power.sum()
    day['coverage_power']=day.n_valid_power/day.n_expected
    day['n_zero']=g.observed_zero.sum();day['n_invalid_power']=g.invalid_power.sum()
    day['n_night_corrected']=g.night_corrected.sum()
    day['n_daylight']=g.daylight.sum();day['n_daylight_valid']=g.daylight_valid.sum()
    day['coverage_daylight']=day.n_daylight_valid/day.n_daylight.replace(0,np.nan)
    for rawcol,outcol in [('ghi_wm2','ghi_mean'),('temp_c','temp_mean'),('rainfall_mm','rainfall')]:
        day[outcol]=g[rawcol].mean();day['coverage_'+rawcol]=g[rawcol].count()/day.n_expected
    meteo_ok=day[[f'coverage_{c}' for c in ['ghi_wm2','temp_c','rainfall_mm']]].min(axis=1)>=min_weather_coverage
    day['coverage_eligible']=(day.coverage_power>=threshold)&(day.coverage_daylight>=threshold)&meteo_ok&(day.ghi_mean>0)
    day['year']=day.index.year;day['system']=system
    n_year=day.loc[day.coverage_eligible].groupby('year').size()
    day['retained']=day.coverage_eligible&day.year.isin(n_year[n_year>=min_days_year].index)
    day.index.name='date';day=day.reset_index()
    return day.loc[day.retained].copy(),day

def fixture_panel(seed=73,years=6):
    rng=np.random.default_rng(seed);date=pd.date_range('2016-01-01',periods=365*years,freq='D')
    x=rng.normal(size=(len(date),3));d=(date.year-date.year.min()).to_numpy()/max(1,date.year.max()-date.year.min())
    ghi=250+60*x[:,0]+15*d;temp=25+5*x[:,1];rain=np.maximum(0,x[:,2])
    energy=30-.8*d+.05*ghi+.1*temp+.5*np.sin(x[:,0])+rng.normal(0,.3,len(date))
    return pd.DataFrame({'date':date,'year':date.year,'system':'SYNTHETIC','energy_kwh':energy,
                         'ghi_mean':ghi,'temp_mean':temp,'rainfall':rain})

def check_doubleml(out):
    from doubleml import DoubleMLData, DoubleMLPLR
    from soco_pv.revision import estimadores as est
    records=[];p=fixture_panel()
    for model in ['rf','ridge']:
        for folds in ['bloques5','anio','anio_franja30']:
            own=est.estimar_dml_general(p,modelo_y=model,modelo_d=model,pliegues=folds)
            diag=own['diagnostics_df'];data=diag[['energy_kwh','D_normalized']+FEATURES].copy()
            pairs=[(s['train'],s['test']) for s in est.generar_pliegues(diag.date,folds)]
            obj=DoubleMLPLR(DoubleMLData(data,'energy_kwh','D_normalized',x_cols=FEATURES),
                 clone(est.construir_modelo(model)),clone(est.construir_modelo(model)),
                 n_folds=len(pairs),draw_sample_splitting=False,score='partialling out')
            obj.set_sample_splitting(pairs);obj.fit(n_jobs_cv=1)
            err_theta=abs(own['theta']-obj.coef[0]);err_se=abs(own['se']-obj.se[0])
            err_y=np.max(np.abs(diag.y_hat_oof-obj.predictions['ml_l'][:,0,0]))
            err_d=np.max(np.abs(diag.d_hat_oof-obj.predictions['ml_m'][:,0,0]))
            passed=bool(max(err_theta,err_se,err_y,err_d)<1e-10)
            records.append(dict(model=model,folds=folds,n=len(p),theta_custom=own['theta'],theta_doubleml=float(obj.coef[0]),
                                abs_theta_difference=err_theta,abs_se_difference=err_se,
                                max_y_prediction_difference=float(err_y),max_d_prediction_difference=float(err_d),passed=passed))
            print('DoubleML',model,folds,passed,err_theta,flush=True)
    frame=pd.DataFrame(records);frame.to_csv(out/'doubleml_check.csv',index=False)
    assert frame.passed.all(),'DoubleML agreement failed'
    return records

def check_reference(out):
    from soco_pv.revision.contrafactual_panel import contrafactual_panel
    records=[]
    for loss in [0.,1.]:
        panels=[]
        for j,y in enumerate(range(2011,2022)):
            # Identical weather support, changing frequencies. Perfect learnability.
            # 300 daily observations, with both weather levels in every year.
            ghi=np.r_[np.full(150-7*j,100.),np.full(150+7*j,200.)];dates=pd.date_range(f'{y}-01-01',periods=300)
            panels.append(pd.DataFrame({'date':dates,'year':y,'energy_kwh':ghi*(1-loss*j/100),
                                       'ghi_mean':ghi,'temp_mean':25.,'rainfall':0.,'system':'SYNTHETIC'}))
        p=pd.concat(panels,ignore_index=True)
        old=contrafactual_panel(p,min_dias=200,agregacion='media',n_jobs=1)
        new,levels,ref=fixed_reference_cf(p)
        levels.to_csv(out/f'cf_levels_loss_{loss:g}.csv',index=False)
        ref.to_csv(out/f'cf_reference_loss_{loss:g}.csv',index=False)
        records.append(dict(imposed_loss_pct_year=loss,old_rate_pct_year=old['tasa'],fixed_reference_rate_pct_year=new['rate_pct_year'],
                            max_marginal_extrapolation=levels.outside_marginal_range_weight.max(),n_reference=len(ref)))
        assert abs(new['rate_pct_year']-loss)<1e-9
        print('Fixed reference',records[-1],flush=True)
    pd.DataFrame(records).to_csv(out/'counterfactual_check.csv',index=False)
    return records

def check_coverage(out):
    idx=pd.date_range('2020-01-01',periods=288*4,freq='5min');ghi=np.tile(np.r_[np.zeros(72),np.full(144,600),np.zeros(72)],4)
    p=np.where(ghi>50,1.,0.);p[288:576]=0.;p[576+72:576+144]=np.nan;p[864:]=np.nan
    raw=pd.DataFrame(dict(datetime=idx,power_kw=p,ghi_wm2=ghi,temp_c=25.,rainfall_mm=0.))
    panel,audit=coverage_panel(raw,min_days_year=1)
    assert len(panel)==2 and panel.iloc[1].energy_kwh==0
    assert np.isnan(audit.iloc[3].energy_kwh)
    assert audit.iloc[2].coverage_daylight==.5 and not audit.iloc[2].retained
    duplicate_failed=False
    try:coverage_panel(pd.concat([raw,raw.iloc[[0]]]),min_days_year=1)
    except ValueError:duplicate_failed=True
    assert duplicate_failed
    audit.to_csv(out/'coverage_check.csv',index=False)
    result={'complete_day_retained':bool(audit.iloc[0].retained),'observed_outage_retained':bool(audit.iloc[1].retained),
            'half_daylight_missing_excluded':bool(not audit.iloc[2].retained),
            'all_missing_energy_stays_nan':bool(pd.isna(audit.iloc[3].energy_kwh)),
            'duplicates_rejected':duplicate_failed}
    print('Coverage',result,flush=True);return result

def run_real(data_dir,out):
    from soco_pv.double_ml.pipeline import SYSTEMS,RAW_COLUMN_MAP
    inventory=[]
    for sid,meta in SYSTEMS.items():
        path=data_dir/meta.data_subdir/meta.file_name
        inventory.append({'system':sid,'file':str(path),'exists':path.is_file()})
    pd.DataFrame(inventory).to_csv(out/'input_inventory.csv',index=False)
    missing=[x['file'] for x in inventory if not x['exists']]
    if missing:raise FileNotFoundError(f'Missing {len(missing)} raw files; see input_inventory.csv. No real results generated.')
    records=[]
    for sid,meta in SYSTEMS.items():
        raw=pd.read_csv(data_dir/meta.data_subdir/meta.file_name,usecols=list(RAW_COLUMN_MAP),parse_dates=['timestamp']).rename(columns=RAW_COLUMN_MAP)
        raw=raw[raw.datetime.dt.year.between(2011,2021)]
        for threshold in [.8,.9,.95,1.]:
            panel,audit=coverage_panel(raw,system=sid,threshold=threshold)
            folder=out/f'coverage_{threshold:g}';folder.mkdir(exist_ok=True)
            panel.to_csv(folder/f'{sid}_panel.csv',index=False);audit.to_csv(folder/f'{sid}_audit.csv',index=False)
            records.append({'system':sid,'threshold':threshold,'n_days':len(panel),'n_zero_days':int((panel.energy_kwh==0).sum()),'years':','.join(map(str,sorted(panel.year.unique())))})
        print('Real coverage complete',sid,flush=True)
    pd.DataFrame(records).to_csv(out/'real_coverage_summary.csv',index=False)

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--repo',type=Path,required=True);parser.add_argument('--out',type=Path,required=True);parser.add_argument('--data-dir',type=Path)
    a=parser.parse_args();sys.path.insert(0,str(a.repo.resolve()/'src'));a.out.mkdir(parents=True,exist_ok=True)
    versions={m:importlib.metadata.version(m) for m in ['numpy','pandas','scikit-learn','doubleml','statsmodels']}
    result={'scope':'synthetic implementation checks; NOT a reanalysis of the 21 plants','versions':versions,
            'coverage':check_coverage(a.out),'doubleml':check_doubleml(a.out),'fixed_reference':check_reference(a.out)}
    (a.out/'validation_summary.json').write_text(json.dumps(result,indent=2))
    if a.data_dir:run_real(a.data_dir,a.out)
    print('Finished checks; real-data execution:',bool(a.data_dir),flush=True)

if __name__=='__main__':main()
