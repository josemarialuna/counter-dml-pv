"""RdTools 3.1.1 sensor chain; exact common DAILY samples, two operational selections.
Subdaily normalization/filtering still differs and is explicitly not equated.
Missing dates remain absent; no calendar compression or production imputation.
"""
from closure_common import *
import json,concurrent.futures,dataclasses,warnings
import rdtools
from rdtools.analysis_chains import TrendAnalysis
from soco_pv.config import load_config
from soco_pv.inputs import load_and_regularize_dataset
from soco_pv.rdtools_analysis.analysis import prepare_rdtools_frame,_temperature_model_parameters,_estimate_power_rating_kw
from soco_pv.revision.especificacion import filtrar_lecturas,indicadores_diarios
import os
DATA=Path(os.environ.get('PV_DATA_DIR',str(AUDIT/'data_australia')))
OUT=ROOT/'matched_rdtools';OUT.mkdir(exist_ok=True)

def run(sid):
    target=OUT/sid;target.mkdir(exist_ok=True)
    if (target/'complete.json').exists():return sid
    meta=pipeline.SYSTEMS[sid]
    cf='revision_alice_springs_2011_2021.json' if int(sid[2:])<=14 else 'revision_yulara_2016_2021.json'
    a,datasets=load_config(AUDIT/'repo/config'/cf)
    ds=next(d for d in datasets if d.path.name==meta.file_name)
    ds=dataclasses.replace(ds,path=DATA/meta.data_subdir/meta.file_name)
    # Reconstruct the prior definition of full production, independently of RdTools.
    raw=pd.read_csv(ds.path,usecols=list(pipeline.RAW_COLUMN_MAP),parse_dates=['timestamp']).rename(columns=pipeline.RAW_COLUMN_MAP)
    raw=raw[raw.datetime.dt.year.between(2011,2021)]
    filt,_=filtrar_lecturas(raw);ind,_=indicadores_diarios(filt)
    ind.to_csv(target/'production_indicators.csv',index=False)
    del raw,filt
    regular=load_and_regularize_dataset(ds,a)
    case=next(c for c in a.rdtools_cases if c.name=='poa55')
    f,years=prepare_rdtools_frame(ds,regular,case,a)
    wind=f.wind_speed.fillna(f.wind_speed.median() if f.wind_speed.notna().any() else 1.)
    trend=TrendAnalysis(pv=f.power_kw,poa_global=f.poa_global,temperature_ambient=f.temp_air_c,
        gamma_pdc=ds.gamma_pdc or a.rdtools_default_gamma_pdc,aggregation_freq='D',windspeed=wind,
        temperature_model=_temperature_model_parameters(ds.temperature_model or a.rdtools_default_temperature_model),
        power_dc_rated=ds.power_dc_rated_kw or _estimate_power_rating_kw(f.power_kw))
    # Public workflow with no trend estimation yet; daily series extracted after normalization and filters.
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter('always');trend.sensor_analysis(analyses=[])
    (target/'warnings.txt').write_text('\n'.join(str(x.message) for x in w))
    normalized=trend.sensor_aggregated_performance.copy();normalized.index=normalized.index.tz_localize(None)
    normalized.rename('rd_normalized').to_csv(target/'rdtools_daily.csv',index_label='date')
    p=panel(sid).merge(normalized.rename('rd_normalized'),left_on='date',right_index=True,how='left')
    p=p.merge(ind[['date','produccion_completa']],on='date',how='left')
    valid=p.dropna(subset=pipeline.FEATURES+['energy_kwh','rd_normalized'])
    rows=[]
    for sample,sub in [('common_days',valid),('common_full_production',valid[valid.produccion_completa])]:
        if sub.year.nunique()<2 or len(sub)<50:
            rows.append({'system':sid,'sample':sample,'status':'insufficient_data','n':len(sub)});continue
        series=sub.set_index('date').rd_normalized
        # Keep calendar dates and NaNs; never concatenate separated periods.
        series=series.reindex(pd.date_range(series.index.min(),series.index.max(),freq='D'))
        yoy=-float(rdtools.degradation.degradation_year_on_year(series,uncertainty_method=None))
        result={'system':sid,'sample':sample,'status':'ok','rdtools':yoy,'rdtools_years_available':','.join(map(str,years)),**fit_rates(sub)}
        sub.to_csv(target/f'{sample}.csv',index=False);rows.append(result);print(result,flush=True)
    pd.DataFrame(rows).to_csv(target/'rates.csv',index=False)
    (target/'complete.json').write_text(json.dumps({'system':sid,'rdtools':rdtools.__version__,'complete':True}))
    return sid

if __name__=='__main__':
    with concurrent.futures.ProcessPoolExecutor(max_workers=2) as pool:list(pool.map(run,[f'DS{i}' for i in range(1,22)]))
    pd.concat([pd.read_csv(OUT/f'DS{i}/rates.csv') for i in range(1,22)]).to_csv(OUT/'matched_rates.csv',index=False)
