"""Post-hoc episode sensitivity; no imputation, causal attribution or automatic repair."""
from closure_common import *
import concurrent.futures,json
OUT=ROOT/'yulara';OUT.mkdir(exist_ok=True)

def run(sid):
    rows=[];monthly=[]
    audit=pd.read_csv(AUDIT/'telemetry-all-2026-12-24'/sid/'coverage_0.9_audit.csv',parse_dates=['date'])
    audit['month']=audit.date.dt.to_period('M').astype(str)
    for month,g in audit.groupby('month'):
        monthly.append({'system':sid,'month':month,'calendar_days':len(g),'telemetry_median':g.coverage_telemetry.median(),'telemetry_ge90_days':int((g.coverage_telemetry>=.9).sum()),'energy_missing_days':int(g.energy_kwh.isna().sum()),'zero_days':int(g.energy_kwh.eq(0).sum()),'energy_kwh_day_mean':g.energy_kwh.mean(),'retained_days':int(g.retained.sum()),'daylight_quality_median':g.coverage_daylight.median()})
    pd.DataFrame(monthly).to_csv(OUT/f'{sid}_monthly.csv',index=False)
    for selection in ['baseline','coverage_0.9']:
        p=panel(sid,selection)
        # Same calendar exclusions applied to ALL seven systems, including DS17.
        e1=p.date.between('2020-06-01','2020-11-30')
        e2=p.date.between('2021-09-01','2021-12-31')
        samples={'all':p,'without_2020':p[p.year!=2020],
                 'without_common_episodes':p[~(e1|e2)],'before_2020':p[p.year<2020]}
        for variant,sub in samples.items():
            path=OUT/f'{sid}_{selection}_{variant}.json'
            if path.exists():rows.append(json.loads(path.read_text()));continue
            row={'system':sid,'selection':selection,'variant':variant,**fit_rates(sub)}
            path.write_text(json.dumps(row,indent=2));rows.append(row);print(row,flush=True)
    pd.DataFrame(rows).to_csv(OUT/f'{sid}_rates.csv',index=False)
    return sid

if __name__=='__main__':
    with concurrent.futures.ProcessPoolExecutor(max_workers=3) as pool:list(pool.map(run,[f'DS{i}' for i in range(15,22)]))
    pd.concat([pd.read_csv(OUT/f'DS{i}_rates.csv') for i in range(15,22)]).to_csv(OUT/'rates.csv',index=False)
    pd.concat([pd.read_csv(OUT/f'DS{i}_monthly.csv') for i in range(15,22)]).to_csv(OUT/'monthly_audit.csv',index=False)
