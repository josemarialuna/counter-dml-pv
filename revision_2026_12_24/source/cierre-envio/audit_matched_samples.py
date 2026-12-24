from closure_common import *
import rdtools,json
rows=[]
for f in sorted((ROOT/'matched_rdtools').glob('DS*/common_*.csv')):
 p=pd.read_csv(f,parse_dates=['date']);s=p.set_index('date').rd_normalized
 s=s.reindex(pd.date_range(s.index.min(),s.index.max(),freq='D'))
 renorm=rdtools.utilities.robust_median(s.iloc[:365]);e=s.rename('energy').rename_axis('dt').reset_index();e.energy/=renorm;e['dt_shifted']=e.dt+pd.DateOffset(years=1)
 d=pd.merge_asof(e[['dt','energy']],e.sort_values('dt_shifted'),left_on='dt',right_on='dt_shifted',suffixes=['','_right'],tolerance=pd.Timedelta('8D'))
 y=100*(d.energy-d.energy_right)/((d.dt-d.dt_right)/pd.Timedelta('365D'))
 actual=-rdtools.degradation.degradation_year_on_year(s,uncertainty_method=None)
 assert np.isclose(-y.median(),actual,rtol=1e-12,atol=1e-12)
 rows.append({'system':f.parent.name,'sample':f.stem,'n':len(p),'start':p.date.min().date(),'end':p.date.max().date(),'years':','.join(map(str,sorted(p.year.unique()))),'rd_normalizer_first365':renorm,'rd_yoy_pairs':y.notna().sum(),'rdtools':actual})
pd.DataFrame(rows).to_csv(ROOT/'matched_rdtools/sample_audit.csv',index=False)
print(pd.DataFrame(rows).query("system=='DS9'").to_string(index=False))
