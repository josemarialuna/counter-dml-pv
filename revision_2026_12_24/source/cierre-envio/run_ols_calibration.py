"""Evaluate, rather than assume, nominal OLS interval coverage.
Uses the existing physical/seas-block generator, reconstructed baseline panels,
200 repetitions per site/scenario; no tuning on observed coverage.
"""
from closure_common import *
import json,concurrent.futures,functools
from scipy.signal import correlate
from soco_pv.revision import simulacion as sim
from soco_pv.revision.especificacion import filtrar_lecturas,indicadores_diarios
OUT=ROOT/'ols_calibration';OUT.mkdir(exist_ok=True)
import os
DATA=Path(os.environ.get('PV_DATA_DIR',str(AUDIT/'data_australia')))

@functools.lru_cache(None)
def indicators(sid):
    if sid in ['DS3','DS17']:
        meta=pipeline.SYSTEMS[sid]
        raw=pd.read_csv(DATA/meta.data_subdir/meta.file_name,usecols=list(pipeline.RAW_COLUMN_MAP),parse_dates=['timestamp']).rename(columns=pipeline.RAW_COLUMN_MAP)
        raw=raw[raw.datetime.dt.year.between(2011,2021)]
        f,_=filtrar_lecturas(raw);ind,_=indicadores_diarios(f)
        ind.to_csv(OUT/f'{sid}_calibration_indicators.csv',index=False)
        return ind
    a=pd.read_csv(AUDIT/'telemetry-all-2026-12-24'/sid/'coverage_0.9_audit.csv',parse_dates=['date'])
    return a.rename(columns={'coverage_daylight':'cobertura_ghi50'})

sim.esp.leer_panel=lambda sid,*args:panel(sid)
sim.esp.leer_predicciones=lambda sid,*args:panel(sid)
sim.esp.leer_indicadores=indicators

def interval(p,seasonal=False):
    Y=p.energy_kwh.to_numpy(); span=p.year.max()-p.year.min();D=(p.year.to_numpy()-p.year.min())/span
    cov=p[pipeline.FEATURES].to_numpy();cov=(cov-cov.mean(0))/np.where(cov.std(0)>0,cov.std(0),1.)
    X=np.column_stack([np.ones(len(p)),D,cov])
    if seasonal:
        phase=2*np.pi*(p.date.dt.dayofyear.to_numpy()-1)/365.25
        X=np.column_stack([X,np.sin(phase),np.cos(phase),np.sin(2*phase),np.cos(2*phase)])
    pinv=np.linalg.pinv(X);b=pinv@Y;eps=Y-X@b;theta=b[1];m=Y.mean();e0=m-theta*D.mean()
    rate=-100*theta/span/e0
    # Delta method includes the estimated denominator, conditional on observed covariates.
    influence=(-100*m/span/e0**2*pinv[1]+100*theta/span/e0**2/len(p))*eps
    pos=(p.date-p.date.min()).dt.days.to_numpy();score=np.zeros(pos.max()+1);score[pos]=influence
    ac=correlate(score,score,method='fft',mode='full')[len(score)-1:]
    out={'rate':float(rate)}
    for L in [0,90,365]:
        var=ac[0]+2*np.dot(1-np.arange(1,L+1)/(L+1),ac[1:L+1])
        se=np.sqrt(max(var,0));out[f'low_{L}']=rate-1.96*se;out[f'high_{L}']=rate+1.96*se
    return out

def run(site):
    cal=sim.calibrar(site)
    (OUT/f'{site}_generator.json').write_text(json.dumps({'k':cal.k,'b':cal.b,'r2':cal.r2_niveles,'n_cal':len(cal.dias_calibracion),'noise_sd':cal.sd_e,'ac1':cal.ac1_e,'donors':cal.donantes},indent=2))
    rows=[]
    for scenario in sim.ESCENARIOS:
        path=OUT/f'{site}_{scenario}.csv'
        if path.exists():rows.extend(pd.read_csv(path).to_dict('records'));continue
        base=sim.simular(site,scenario,0,ruido=False)
        span=base.year.max()-base.year.min();d=(base.year-base.year.min())/span
        truth0=sim.verdad(site,scenario)['verdad_total'];truth=truth0/(1+truth0*span*d.mean()/100)
        sr=[]
        for rep in range(200):
            p=sim.simular(site,scenario,rep)
            for seasonal in [False,True]:
                result=interval(p,seasonal);result.update(site=site,scenario=scenario,rep=rep,model='OLS_seasonal' if seasonal else 'OLS',truth=truth,n=len(p))
                for L in [0,90,365]:result[f'cover_{L}']=result[f'low_{L}']<=truth<=result[f'high_{L}']
                sr.append(result)
        pd.DataFrame(sr).to_csv(path,index=False);rows.extend(sr);print('DONE',site,scenario,flush=True)
    return rows

if __name__=='__main__':
    with concurrent.futures.ProcessPoolExecutor(max_workers=2) as pool:groups=list(pool.map(run,['alice','yulara']))
    df=pd.DataFrame(sum(groups,[]));df.to_csv(OUT/'replications.csv',index=False)
    out=[]
    for key,g in df.groupby(['site','scenario','model']):
        r=dict(zip(['site','scenario','model'],key));r.update(n_rep=len(g),truth=g.truth.iloc[0],mean=g.rate.mean(),bias=(g.rate-g.truth).mean(),sd=g.rate.std())
        for L in [0,90,365]:
            q=g[f'cover_{L}'].mean();r[f'coverage_{L}']=q;r[f'mcse_{L}']=np.sqrt(q*(1-q)/len(g));r[f'width_{L}']=(g[f'high_{L}']-g[f'low_{L}']).mean()
        out.append(r)
    pd.DataFrame(out).to_csv(OUT/'summary.csv',index=False)
