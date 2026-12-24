from run_ols_calibration import interval
from closure_common import *
import statsmodels.api as sm
from statsmodels.stats.sandwich_covariance import cov_hac
rng=np.random.default_rng(42);n=1200
p=pd.DataFrame({'date':pd.date_range('2011-01-01',periods=n)})
p['year']=p.date.dt.year
for c in pipeline.FEATURES:p[c]=rng.normal(size=n)
p['energy_kwh']=25-.5*(p.year-2011)+p[pipeline.FEATURES].sum(axis=1)+rng.normal(size=n)
D=(p.year-p.year.min()).to_numpy()/(p.year.max()-p.year.min());span=p.year.max()-p.year.min()
cov=p[pipeline.FEATURES].to_numpy();cov=(cov-cov.mean(0))/cov.std(0)
X=np.column_stack([np.ones(n),D,cov]);fit=sm.OLS(p.energy_kwh,X).fit();b=fit.params.to_numpy();xm=X.mean(0)
def rate(beta):
 m=xm@beta;return -100*beta[1]/span/(m-beta[1]*D.mean())
grad=np.array([(rate(b+np.eye(len(b))[j]*1e-5)-rate(b-np.eye(len(b))[j]*1e-5))/2e-5 for j in range(len(b))])
z=interval(p);diffs=[]
for L in [0,90,365]:
 se=np.sqrt(grad@cov_hac(fit,nlags=L,use_correction=False)@grad)
 calculated=(z[f'high_{L}']-z[f'low_{L}'])/3.92
 diffs.append(abs(se-calculated));print(L,se,calculated)
assert max(diffs)<1e-8
# Direct calendar-score covariance confirms FFT placement when dates are absent.
p=p.drop(index=np.arange(0,n,7)).reset_index(drop=True);n=len(p)
D=(p.year-p.year.min()).to_numpy()/span;cov=p[pipeline.FEATURES].to_numpy();cov=(cov-cov.mean(0))/cov.std(0)
X=np.column_stack([np.ones(n),D,cov]);pinv=np.linalg.pinv(X);Y=p.energy_kwh.to_numpy();b=pinv@Y;eps=Y-X@b;e0=Y.mean()-b[1]*D.mean()
u=(-100*Y.mean()/span/e0**2*pinv[1]+100*b[1]/span/e0**2/n)*eps
s=np.zeros((p.date.max()-p.date.min()).days+1);s[(p.date-p.date.min()).dt.days]=u
z=interval(p)
for L in [90,365]:
 v=s@s+2*sum((1-j/(L+1))*(s[j:]@s[:-j]) for j in range(1,L+1));se=np.sqrt(v)
 assert abs(se-(z[f'high_{L}']-z[f'low_{L}'])/3.92)<1e-10
print('PASS: numerical delta gradient, statsmodels HAC, missing-calendar direct sum')
