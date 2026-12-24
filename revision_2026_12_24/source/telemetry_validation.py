"""Telemetry-aware sensitivity analysis. Negative readings are observed data.
Energy remains the sum of finite nonnegative recorded power / 12, as in the
revised paper; it is neither net energy nor an estimate of missing energy.
"""
import numpy as np
import pandas as pd
from validation_additional import coverage_panel as first_candidate

def coverage_panel(raw, *, system='TEST', threshold=.9, min_days_year=200,
                   min_weather_coverage=.9):
    # Explicit resolution of DS20 auxiliary rain-only rows; never round times.
    original_times=pd.to_datetime(raw.datetime)
    off=original_times!=original_times.dt.floor('5min')
    auxiliary=off & raw[['power_kw','ghi_wm2','temp_c']].isna().all(axis=1) & raw.rainfall_mm.notna()
    if (off & ~auxiliary).any():raise ValueError('Unresolved off-grid measurement')
    removed_dates=original_times.loc[auxiliary].dt.floor('D')
    all_rain=pd.DataFrame({'date':original_times.dt.floor('D'),'rain':raw.rainfall_mm.where(raw.rainfall_mm.between(0,500))}).groupby('date').rain.mean()
    raw=raw.loc[~auxiliary].copy()
    _,a=first_candidate(raw,system=system,threshold=threshold,min_days_year=1,
                        min_weather_coverage=min_weather_coverage)
    t=pd.to_datetime(raw.datetime)
    if t.dt.tz is None:t=t.dt.tz_localize('Australia/Darwin')
    else:t=t.dt.tz_convert('Australia/Darwin')
    r=pd.DataFrame({'date':t.dt.floor('D'), 'finite_power':np.isfinite(raw.power_kw),
                    'negative_kwh':raw.power_kw.where(np.isfinite(raw.power_kw)&(raw.power_kw<0),0)/12})
    g=r.groupby('date').agg(n_observed_power=('finite_power','sum'),negative_energy_kwh=('negative_kwh','sum'))
    a=a.merge(g,on='date',how='left');a[['n_observed_power','negative_energy_kwh']]=a[['n_observed_power','negative_energy_kwh']].fillna(0)
    a['excluded_auxiliary_rows']=a.date.dt.tz_localize(None).map(removed_dates.value_counts()).fillna(0).astype(int)
    # Preserve all observed rainfall values in daily means; auxiliary rows do
    # not count as extra five-minute telemetry or weather-coverage slots.
    if auxiliary.any():a['rainfall']=a.date.dt.tz_localize(None).map(all_rain)
    a['coverage_telemetry']=a.n_observed_power/a.n_expected
    weather=a[['coverage_ghi_wm2','coverage_temp_c','coverage_rainfall_mm']].min(axis=1)>=min_weather_coverage
    # Daylight quality also requires nonnegative observed power. This additional
    # condition is explicitly distinct from telemetry and can itself select days.
    a['coverage_eligible']=(a.coverage_telemetry>=threshold)&(a.coverage_daylight>=threshold)&weather&(a.ghi_mean>0)
    counts=a.loc[a.coverage_eligible].groupby('year').size()
    a['retained']=a.coverage_eligible&a.year.isin(counts[counts>=min_days_year].index)
    return a.loc[a.retained].copy(),a

def check():
    dates=pd.date_range('2020-01-01',periods=288*4,freq='5min');ghi=np.tile(np.r_[np.zeros(72),np.full(144,600),np.zeros(72)],4)
    power=np.where(ghi>50,1.,-.1);power[288:576]=0;power[648:720]=np.nan;power[864:]=np.nan
    raw=pd.DataFrame(dict(datetime=dates,power_kw=power,ghi_wm2=ghi,temp_c=25.,rainfall_mm=0.))
    p,a=coverage_panel(raw,min_days_year=1)
    assert len(p)==2 and p.iloc[0].coverage_telemetry==1 and p.iloc[0].energy_kwh==12
    assert p.iloc[1].energy_kwh==0 and not a.iloc[2].retained and np.isnan(a.iloc[3].energy_kwh)
    extra=pd.DataFrame(dict(datetime=[pd.Timestamp('2020-01-01 00:00:01')],power_kw=[np.nan],ghi_wm2=[np.nan],temp_c=[np.nan],rainfall_mm=[2.]))
    q,b=coverage_panel(pd.concat([raw,extra],ignore_index=True),min_days_year=1)
    assert np.array_equal(p.energy_kwh,q.energy_kwh) and b.excluded_auxiliary_rows.sum()==1 and abs(b.iloc[0].rainfall-2/289)<1e-12
    extra['power_kw']=1.
    try:coverage_panel(pd.concat([raw,extra],ignore_index=True),min_days_year=1)
    except ValueError:pass
    else:raise AssertionError('Off-grid measurement silently accepted')
    return {'auxiliary_rain_preserved_outside_grid':True,'offgrid_measurement_rejected':True,'night_negative_observed':True,'recorded_zero_retained':True,'missing_daylight_excluded':True,'all_missing_stays_missing':True}
if __name__=='__main__':print(check())
