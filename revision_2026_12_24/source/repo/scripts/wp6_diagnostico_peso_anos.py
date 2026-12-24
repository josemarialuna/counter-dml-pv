"""WP6: diagnóstico del peso de cada año en Yulara (DS15-DS21, seis años del panel revisado).

Uso:
    .venv/Scripts/python.exe scripts/wp6_diagnostico_peso_anos.py

Contrasta la hipótesis fijada en el plan (21-12-2026): el contrafactual da el mismo peso a cada año y la regresión
y DML pesan cada día. Compara la regresión lineal sin ponderar (peso por día) con la ponderada con peso 1/días del
año (cada año pesa lo mismo) y con el contrafactual de media diaria ya guardado. Tasas sobre el nivel inicial, con
medias ponderadas en la versión ponderada. ``A_*`` es la tendencia bruta (sin covariables). Es un diagnóstico, no un
estimador nuevo. Escribe ``revision_igpl/resultados/wp6_metodos/diagnostico_peso_anos_yulara.csv``.
"""
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
import numpy as np, pandas as pd
from soco_pv.double_ml import pipeline
from soco_pv.revision import especificacion as esp

F = pipeline.FEATURES
res = pd.read_csv(ROOT / 'revision_igpl' / 'resultados/wp6_metodos/mismos_anos_resumen.csv', float_precision='round_trip').set_index('system')

def reg(df, w=None, feats=F):
    y = df['energy_kwh'].to_numpy(float); yr = df['year'].to_numpy(float)
    span = yr.max() - yr.min(); d = (yr - yr.min()) / span
    X = np.column_stack([np.ones(len(y)), d] + ([df[feats].to_numpy(float)] if feats else []))
    if w is None: w = np.ones(len(y))
    sw = np.sqrt(w)
    th = np.linalg.lstsq(X * sw[:, None], y * sw, rcond=None)[0][1]
    ym, dm = np.average(y, weights=w), np.average(d, weights=w)
    return -(th / span) / (ym - th * dm) * 100

filas = []
for k in range(15, 22):
    s = f'DS{k}'
    p = esp.leer_panel(s, 'revisada').dropna(subset=F + ['energy_kwh', 'year'])
    n = p.groupby('year')['energy_kwh'].transform('size').to_numpy(float)
    w = 1.0 / n
    filas.append({'system': s, 'dias': '/'.join(str(int(x)) for x in p.groupby('year').size()),
                  'A_dias': reg(p, feats=[]), 'A_anos': reg(p, w, feats=[]),
                  'L_dias': reg(p), 'L_anos': reg(p, w),
                  'C_panel': res.loc[s, 'C_panel'], 'L_panel': res.loc[s, 'L_panel'], 'CF_media_200': res.loc[s, 'cf_media_200']})
t = pd.DataFrame(filas).set_index('system')
t['CF-L_dias'] = t['CF_media_200'] - t['L_dias']; t['CF-L_anos'] = t['CF_media_200'] - t['L_anos']
pd.set_option('display.width', 250)
print(t.round(2).to_string())
t.to_csv(ROOT / 'revision_igpl' / 'resultados/wp6_metodos/diagnostico_peso_anos_yulara.csv', float_format='%.17g')

