from pathlib import Path
import pandas as pd,numpy as np,json,re,shutil
ROOT=Path(__file__).resolve().parent;M=ROOT/'manuscrito'
# Deterministic tables from computed CSVs; no hand-entered experimental results.
y=pd.read_csv(ROOT/'yulara/rates.csv');o=pd.read_csv(ROOT/'ols_calibration/summary.csv')
mr=pd.read_csv(ROOT/'matched_rdtools/matched_rates.csv')
assert len(mr)==42 and mr.status.eq('ok').all()
def table(caption,label,cols,head,rows):
 return '\n'.join([r'\begin{table}[htbp]',r'\centering\footnotesize',r'\ifrevisionmarks\color{RevisionBlue}\fi',r'\caption{'+caption+'}',r'\label{'+label+'}',r'\setlength{\tabcolsep}{3.5pt}',r'\begin{tabular}{'+cols+'}',r'\toprule',head+r' \\',r'\midrule',*rows,r'\bottomrule',r'\end{tabular}',r'\end{table}'])+'\n'
rows=[]
for i in range(15,22):
 g=y[(y.system==f'DS{i}')&(y.selection=='baseline')].set_index('variant')
 rows.append('DS'+str(i)+' & '+' & '.join(f'{g.loc[v,k]:.2f}' for v in ['all','without_2020','without_common_episodes','before_2020'] for k in ['dml','ols'])+r' \\')
(M/'tab_closure_yulara.tex').write_text(table('Yulara calendar-window sensitivity, in \\%/year. Each pair is DML/OLS fitted on identical retained dates. Both episodes means 1 June--30 November 2020 and 1 September--31 December 2021, excluded in all seven systems. These post-hoc restrictions change the target window; they are not corrected degradation estimates. [R1.4; R2.2, R2.5, R2.17]','tab:yulara-windows','lrrrrrrrr',r'System & \multicolumn{2}{c}{All days} & \multicolumn{2}{c}{Without 2020} & \multicolumn{2}{c}{Without both episodes} & \multicolumn{2}{c}{Before 2020} \\ & DML & OLS & DML & OLS & DML & OLS & DML & OLS',rows))
rows=[]
for i in range(1,22):
 g=mr[mr.system==f'DS{i}'].set_index('sample')
 rows.append('DS'+str(i)+' & '+' & '.join(str(int(g.loc[v,'n']))+' & '+' & '.join(f'{g.loc[v,k]:.2f}' for k in ['rdtools','dml','ols']) for v in ['common_days','common_full_production'])+r' \\')
(M/'tab_closure_rdtools.tex').write_text(table('Exactly matched daily samples for RdTools (Rd), DML and OLS, in \\%/year; $n$ is shared by all three within each block. Full production is a nested operational selection, not the same target as all common days. Different intraday processing and reference denominators remain. DS9 rates are unstable diagnostics, not physical gains. Point estimates only; previous intervals are not transferred. [R1.3; R2.10]','tab:matched-rdtools','lrrrrrrrr',r'& \multicolumn{4}{c}{All common days} & \multicolumn{4}{c}{Common full-production days} \\ System & $n$ & Rd & DML & OLS & $n$ & Rd & DML & OLS',rows))
scenario={'lineal_0':'No loss','lineal_05':r'0.5\% linear','lineal_1':r'1\% linear','lineal_2':r'2\% linear','parada':'Outage','salto':'Step','sensor':'Sensor drift','huecos':'Data gaps'}
rows=[]
for site in ['alice','yulara']:
 for sc,label in scenario.items():
  g=o[(o.site==site)&(o.scenario==sc)].set_index('model')
  rows.append(('Alice Springs' if site=='alice' else 'Yulara')+' & '+label+' & '+' & '.join(f'{g.loc[m,"bias"]:.2f} & {100*g.loc[m,"coverage_90"]:.1f} & {100*g.loc[m,"coverage_365"]:.1f} & {g.loc[m,"width_365"]:.2f}' for m in ['OLS','OLS_seasonal'])+r' \\')
(M/'tab_closure_ols.tex').write_text(table('OLS interval evaluation: 200 repetitions per site/scenario, two models on each of 3,200 simulated series. Bias and mean 365-day interval width ($W$) are percentage points/year; $C_{90}$ and $C_{365}$ are empirical coverage percentages for nominal 95\\% HAC intervals. Seasonal OLS adds annual and semiannual harmonics. No bandwidth is selected from these results. [R1.2; R2.1, R2.6, R2.7]','tab:ols-calibration','llrrrrrrrr',r'& & \multicolumn{4}{c}{OLS} & \multicolumn{4}{c}{Seasonal OLS} \\ Site & Scenario & Bias & $C_{90}$ & $C_{365}$ & $W$ & Bias & $C_{90}$ & $C_{365}$ & $W$',rows))
# Exact sample windows, including short sparse retained years.
rows=[]
for i in range(1,22):
 g=mr[mr.system==f'DS{i}'].set_index('sample')
 rows.append('DS'+str(i)+' & '+' & '.join(','.join(x[-2:] for x in g.loc[v,'years'].split(',')) for v in ['common_days','common_full_production'])+r' \\')
(M/'tab_closure_years.tex').write_text(table('Years represented in each matched daily sample (20xx). Intersections are made after the original annual selection; the 200-day rule is not reapplied to the intersection. Exact dates and usable YoY pair counts are retained in the sample audit. [R1.3; R2.10]','tab:matched-years','lll',r'System & All common days & Common full-production days',rows))
# Monthly record audit plot: telemetry denominator is all calendar days of each month.
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
monthly=pd.read_csv(ROOT/'yulara/monthly_audit.csv');months=pd.period_range('2016-04','2021-12',freq='M').astype(str)
energy=[];missing=[]
for i in range(15,22):
 g=monthly[monthly.system==f'DS{i}'].set_index('month').reindex(months)
 ref=g.loc[g.index.str.startswith('2019'),'energy_kwh_day_mean'].mean()
 energy.append(g.energy_kwh_day_mean/ref);missing.append(g.energy_missing_days/g.calendar_days)
fig,axs=plt.subplots(2,1,figsize=(10,5.3),sharex=True,constrained_layout=True)
for ax,data,title,vmax,cmap in zip(axs,[energy,missing],['Recorded mean daily energy / mean of 2019 monthly means','Fraction of calendar days with entirely missing energy'],[2,1],['viridis','magma']):
 im=ax.imshow(np.asarray(data),aspect='auto',vmin=0,vmax=vmax,cmap=cmap,interpolation='nearest');ax.set_yticks(range(7),[f'DS{i}' for i in range(15,22)]);ax.set_title(title,fontsize=10);fig.colorbar(im,ax=ax,shrink=.9)
 for start,end in [('2020-06','2020-11'),('2021-09','2021-12')]:
  a=list(months).index(start);b=list(months).index(end);ax.axvline(a-.5,color='cyan',lw=1);ax.axvline(b+.5,color='cyan',lw=1)
axs[-1].set_xticks([j for j,m in enumerate(months) if m.endswith('-01') or j==0],[m for j,m in enumerate(months) if m.endswith('-01') or j==0]);fig.savefig(M/'yulara_record_audit.pdf');plt.close(fig)
for source,name in [(ROOT/'yulara/rates.csv','closure_yulara_rates.csv'),(ROOT/'yulara/monthly_audit.csv','closure_yulara_monthly.csv'),(ROOT/'matched_rdtools/matched_rates.csv','closure_matched_rates.csv'),(ROOT/'matched_rdtools/sample_audit.csv','closure_matched_sample_audit.csv'),(ROOT/'ols_calibration/summary.csv','closure_ols_calibration.csv')]:shutil.copy2(source,M/name)
print('Generated closure tables and audit figure')
