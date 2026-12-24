# Tablas y figuras del manuscrito revisado

Generado por `scripts/wp8_tablas_manuscrito.py` (sin argumentos obligatorios). Todas las rutas son relativas a `revision_igpl/resultados/`.

## Fuentes

- `tab_main_rates.tex`: wp6_metodos/tabla_unidad_comun.csv, wp7_clasificacion/clasificacion_unidad_comun.csv, wp6_metodos/mismos_anos_resumen.csv, wp6_metodos/epoca_ano/epoca_ano.csv
- `tab_reconciliation.tex`: wp1_auditoria/especificaciones/reconciliacion.csv, wp7_clasificacion/clasificacion_unidad_comun.csv
- `tab_estimators.tex`: wp2_robustez/estimadores.csv (revisada, A_RF_RF; convertido con anos y dbar de clasificacion_unidad_comun.csv)
- `tab_nuisance.tex`: wp7_clasificacion/clasificacion_unidad_comun.csv, wp2_robustez/diagnostico_tiempo.csv, wp2_robustez/estimadores.csv
- `tab_intervals.tex`: wp3_incertidumbre/resumen.csv (convertido a unidad inicial)
- `tab_simulation.tex`: wp4_simulacion/unidad_comun/resumen_estimadores_unidad_comun.csv, contrafactual/resumen_contrafactual.csv, yoy/resumen_yoy.csv
- `tab_coverage.tex`: wp4_simulacion/corridas/resumen_intervalos.csv
- `tab_season_sim.tex`: wp4_simulacion/epoca_ano/resumen_epoca_ano.csv
- `tab_rdtools.tex`: wp6_metodos/tabla_unidad_comun.csv, wp6_metodos/rdtools_intervalos/intervalos.csv, wp6_metodos/mismos_anos_resumen.csv
- `tab_injection.tex`: wp6_metodos/rdtools_inyeccion/inyeccion.csv
- `tab_periods.tex`: wp5_referencia_satelite/periodos/tasas_periodos.csv
- `tab_range.tex`: wp6_metodos/epoca_ano/epoca_ano_resumen.csv
- `tab_classification.tex`: wp7_clasificacion/clasificacion_unidad_comun.csv
- `tab_yoy.tex`: comparacion_interanual/resumen_por_sistema.csv, wp7_clasificacion/clasificacion_unidad_comun.csv
- `tab_sensor.tex`: wp5_referencia_satelite/sensor_mediodia_anual.csv (DS3 para Alice Springs, DS17 para Yulara)
- `fig_rates.tex`: los mismos datos que tab_main_rates.tex (3 decimales)
- `fig_residuals.tex`: wp5_diagnostico/series_mensuales.csv, wp6_metodos/tabla_unidad_comun.csv (energia_media_todos)

## Comprobaciones

| Tabla | Comprobacion | Valor | Esperado | Resultado |
|---|---|---|---|---|
| 1 | DS1 DML | 1.71 | 1.71 | pasa |
| 1 | DS1 regresion | 1.72 | 1.72 | pasa |
| 1 | DS1 contrafactual | 1.78 | 1.78 | pasa |
| 1 | DS1 dias completos | 1.73 | 1.73 | pasa |
| 1 | DS1 RdTools | 1.83 | 1.83 | pasa |
| 1 | DS7 DML | 9.45 | 9.45 | pasa |
| 1 | DS7 HAC inf | 8.0 | 8.0 | pasa |
| 1 | DS7 HAC sup | 10.59 | 10.59 | pasa |
| 1 | DS17 DML | -2.5 | -2.5 | pasa |
| 1 | DS17 contrafactual | -1.25 | -1.25 | pasa |
| 1 | DS18 contrafactual | 7.8 | 7.8 | pasa |
| 2 | DS8 enviada | 7.93 | 7.93 | pasa |
| 2 | DS8 filtrada | 7.96 | 7.96 | pasa |
| 2 | DS8 revisada | 0.98 | 0.98 | pasa |
| 2 | DS8 revisada inicial | 0.93 | 0.93 | pasa |
| 2 | DS9 enviada | 0.13 | 0.13 | pasa |
| 2 | DS9 filtrada | 0.12 | 0.12 | pasa |
| 2 | DS9 revisada | 11.85 | 11.85 | pasa |
| 2 | DS9 revisada inicial | 7.46 | 7.46 | pasa |
| 2 | DS21 enviada | 12.41 | 12.41 | pasa |
| 2 | DS21 filtrada | 12.4 | 12.4 | pasa |
| 2 | DS21 revisada | 7.44 | 7.44 | pasa |
| 2 | DS21 revisada inicial | 6.22 | 6.22 | pasa |
| 3 | DS1 A (unidad enviada, antes de convertir) | 1.1 | 1.1 | pasa |
| 3 | DS1 L (unidad enviada, antes de convertir) | 1.88 | 1.88 | pasa |
| 3 | DS1 B (unidad enviada, antes de convertir) | 2.25 | 2.25 | pasa |
| 3 | DS1 C (unidad enviada, antes de convertir) | 1.87 | 1.87 | pasa |
| 3 | DS1 C convertida = plr_revisada_inicial | 1.71 | 1.71 | pasa |
| 3 | DS1 L convertida = plr_L_inicial_todos | 1.72 | 1.72 | pasa |
| 3 | DS2 C convertida = plr_revisada_inicial | 0.86 | 0.86 | pasa |
| 3 | DS2 L convertida = plr_L_inicial_todos | 0.86 | 0.86 | pasa |
| 3 | DS3 C convertida = plr_revisada_inicial | 0.72 | 0.72 | pasa |
| 3 | DS3 L convertida = plr_L_inicial_todos | 0.72 | 0.72 | pasa |
| 3 | DS4 C convertida = plr_revisada_inicial | 1.49 | 1.49 | pasa |
| 3 | DS4 L convertida = plr_L_inicial_todos | 1.46 | 1.46 | pasa |
| 3 | DS5 C convertida = plr_revisada_inicial | 0.86 | 0.86 | pasa |
| 3 | DS5 L convertida = plr_L_inicial_todos | 0.81 | 0.81 | pasa |
| 3 | DS6 C convertida = plr_revisada_inicial | 1.41 | 1.41 | pasa |
| 3 | DS6 L convertida = plr_L_inicial_todos | 1.51 | 1.51 | pasa |
| 3 | DS7 C convertida = plr_revisada_inicial | 9.45 | 9.45 | pasa |
| 3 | DS7 L convertida = plr_L_inicial_todos | 9.46 | 9.46 | pasa |
| 3 | DS8 C convertida = plr_revisada_inicial | 0.93 | 0.93 | pasa |
| 3 | DS8 L convertida = plr_L_inicial_todos | 0.96 | 0.96 | pasa |
| 3 | DS9 C convertida = plr_revisada_inicial | 7.46 | 7.46 | pasa |
| 3 | DS9 L convertida = plr_L_inicial_todos | 7.11 | 7.11 | pasa |
| 3 | DS10 C convertida = plr_revisada_inicial | 10.0 | 10.0 | pasa |
| 3 | DS10 L convertida = plr_L_inicial_todos | 10.04 | 10.04 | pasa |
| 3 | DS11 C convertida = plr_revisada_inicial | 4.69 | 4.69 | pasa |
| 3 | DS11 L convertida = plr_L_inicial_todos | 4.66 | 4.66 | pasa |
| 3 | DS12 C convertida = plr_revisada_inicial | 1.96 | 1.96 | pasa |
| 3 | DS12 L convertida = plr_L_inicial_todos | 2.0 | 2.0 | pasa |
| 3 | DS13 C convertida = plr_revisada_inicial | 2.24 | 2.24 | pasa |
| 3 | DS13 L convertida = plr_L_inicial_todos | 2.17 | 2.17 | pasa |
| 3 | DS14 C convertida = plr_revisada_inicial | 2.06 | 2.06 | pasa |
| 3 | DS14 L convertida = plr_L_inicial_todos | 1.93 | 1.93 | pasa |
| 3 | DS15 C convertida = plr_revisada_inicial | 10.98 | 10.98 | pasa |
| 3 | DS15 L convertida = plr_L_inicial_todos | 10.56 | 10.56 | pasa |
| 3 | DS16 C convertida = plr_revisada_inicial | 10.59 | 10.59 | pasa |
| 3 | DS16 L convertida = plr_L_inicial_todos | 10.23 | 10.23 | pasa |
| 3 | DS17 C convertida = plr_revisada_inicial | -2.5 | -2.5 | pasa |
| 3 | DS17 L convertida = plr_L_inicial_todos | -2.78 | -2.78 | pasa |
| 3 | DS18 C convertida = plr_revisada_inicial | 5.77 | 5.77 | pasa |
| 3 | DS18 L convertida = plr_L_inicial_todos | 5.83 | 5.83 | pasa |
| 3 | DS19 C convertida = plr_revisada_inicial | 5.65 | 5.65 | pasa |
| 3 | DS19 L convertida = plr_L_inicial_todos | 5.47 | 5.47 | pasa |
| 3 | DS20 C convertida = plr_revisada_inicial | 4.88 | 4.88 | pasa |
| 3 | DS20 L convertida = plr_L_inicial_todos | 4.72 | 4.72 | pasa |
| 3 | DS21 C convertida = plr_revisada_inicial | 6.22 | 6.22 | pasa |
| 3 | DS21 L convertida = plr_L_inicial_todos | 6.05 | 6.05 | pasa |
| 4 | DS1 R2_Y | 0.78 | 0.78 | pasa |
| 4 | DS1 R2_D | -0.65 | -0.65 | pasa |
| 4 | DS7 full-model | 0.52 | 0.52 | pasa |
| 5 | DS1 tasa convertida | 1.71 | 1.71 | pasa |
| 5 | DS1 HAC inf | 1.47 | 1.47 | pasa |
| 5 | DS1 HAC sup | 1.95 | 1.95 | pasa |
| 5 | DS2 tasa convertida | 0.86 | 0.86 | pasa |
| 5 | DS2 HAC inf | 0.54 | 0.54 | pasa |
| 5 | DS2 HAC sup | 1.17 | 1.17 | pasa |
| 5 | DS3 tasa convertida | 0.72 | 0.72 | pasa |
| 5 | DS3 HAC inf | 0.53 | 0.53 | pasa |
| 5 | DS3 HAC sup | 0.91 | 0.91 | pasa |
| 5 | DS4 tasa convertida | 1.49 | 1.49 | pasa |
| 5 | DS4 HAC inf | 1.19 | 1.19 | pasa |
| 5 | DS4 HAC sup | 1.78 | 1.78 | pasa |
| 5 | DS5 tasa convertida | 0.86 | 0.86 | pasa |
| 5 | DS5 HAC inf | 0.7 | 0.7 | pasa |
| 5 | DS5 HAC sup | 1.01 | 1.01 | pasa |
| 5 | DS6 tasa convertida | 1.41 | 1.41 | pasa |
| 5 | DS6 HAC inf | 0.02 | 0.02 | pasa |
| 5 | DS6 HAC sup | 2.62 | 2.62 | pasa |
| 5 | DS7 tasa convertida | 9.45 | 9.45 | pasa |
| 5 | DS7 HAC inf | 8.0 | 8.0 | pasa |
| 5 | DS7 HAC sup | 10.59 | 10.59 | pasa |
| 5 | DS8 tasa convertida | 0.93 | 0.93 | pasa |
| 5 | DS8 HAC inf | -2.47 | -2.47 | pasa |
| 5 | DS8 HAC sup | 3.44 | 3.44 | pasa |
| 5 | DS9 tasa convertida | 7.46 | 7.46 | pasa |
| 5 | DS9 HAC inf | 0.37 | 0.37 | pasa |
| 5 | DS9 HAC sup | 10.79 | 10.79 | pasa |
| 5 | DS10 tasa convertida | 10.0 | 10.0 | pasa |
| 5 | DS10 HAC inf | 8.82 | 8.82 | pasa |
| 5 | DS10 HAC sup | 11.05 | 11.05 | pasa |
| 5 | DS11 tasa convertida | 4.69 | 4.69 | pasa |
| 5 | DS11 HAC inf | 2.6 | 2.6 | pasa |
| 5 | DS11 HAC sup | 6.33 | 6.33 | pasa |
| 5 | DS12 tasa convertida | 1.96 | 1.96 | pasa |
| 5 | DS12 HAC inf | -0.01 | -0.01 | pasa |
| 5 | DS12 HAC sup | 3.68 | 3.68 | pasa |
| 5 | DS13 tasa convertida | 2.24 | 2.24 | pasa |
| 5 | DS13 HAC inf | 0.61 | 0.61 | pasa |
| 5 | DS13 HAC sup | 3.61 | 3.61 | pasa |
| 5 | DS14 tasa convertida | 2.06 | 2.06 | pasa |
| 5 | DS14 HAC inf | 0.2 | 0.2 | pasa |
| 5 | DS14 HAC sup | 3.61 | 3.61 | pasa |
| 5 | DS15 tasa convertida | 10.98 | 10.98 | pasa |
| 5 | DS15 HAC inf | 7.91 | 7.91 | pasa |
| 5 | DS15 HAC sup | 13.48 | 13.48 | pasa |
| 5 | DS16 tasa convertida | 10.59 | 10.59 | pasa |
| 5 | DS16 HAC inf | 7.42 | 7.42 | pasa |
| 5 | DS16 HAC sup | 13.16 | 13.16 | pasa |
| 5 | DS17 tasa convertida | -2.5 | -2.5 | pasa |
| 5 | DS17 HAC inf | -5.19 | -5.19 | pasa |
| 5 | DS17 HAC sup | -0.12 | -0.12 | pasa |
| 5 | DS18 tasa convertida | 5.77 | 5.77 | pasa |
| 5 | DS18 HAC inf | -0.05 | -0.05 | pasa |
| 5 | DS18 HAC sup | 10.09 | 10.09 | pasa |
| 5 | DS19 tasa convertida | 5.65 | 5.65 | pasa |
| 5 | DS19 HAC inf | 0.22 | 0.22 | pasa |
| 5 | DS19 HAC sup | 9.71 | 9.71 | pasa |
| 5 | DS20 tasa convertida | 4.88 | 4.88 | pasa |
| 5 | DS20 HAC inf | -0.74 | -0.74 | pasa |
| 5 | DS20 HAC sup | 9.08 | 9.08 | pasa |
| 5 | DS21 tasa convertida | 6.22 | 6.22 | pasa |
| 5 | DS21 HAC inf | 1.39 | 1.39 | pasa |
| 5 | DS21 HAC sup | 9.93 | 9.93 | pasa |
| 6 | alice lineal_1 verdad | 1.01 | 1.01 | pasa |
| 6 | alice lineal_1 DML | 0.79 | 0.79 | pasa |
| 6 | alice lineal_1 regresion | 0.8 | 0.8 | pasa |
| 6 | alice lineal_1 contrafactual | 0.83 | 0.83 | pasa |
| 6 | alice lineal_1 YoY | 1.0 | 1.0 | pasa |
| 6 | alice parada verdad | 1.19 | 1.19 | pasa |
| 6 | alice parada DML | 0.98 | 0.98 | pasa |
| 6 | alice parada regresion | 0.94 | 0.94 | pasa |
| 6 | alice parada contrafactual | 1.03 | 1.03 | pasa |
| 6 | alice parada YoY | 0.51 | 0.51 | pasa |
| 6 | yulara salto verdad | 3.8 | 3.8 | pasa |
| 6 | yulara salto DML | 3.39 | 3.39 | pasa |
| 6 | yulara salto regresion | 3.4 | 3.4 | pasa |
| 6 | yulara salto contrafactual | 3.41 | 3.41 | pasa |
| 6 | yulara salto YoY | 1.49 | 1.49 | pasa |
| 7 | alice rf nominal | 13-14 | 13-14 | pasa |
| 7 | alice rf hac365 | 35-36 | 35-36 | pasa |
| 7 | yulara ridge jackknife | 97-98 | 97-98 | pasa |
| 7 | alice ridge bootstrap | 69-73 | 69-73 | pasa |
| 8 | alice lineal_0 L base | -0.23 | -0.23 | pasa |
| 8 | alice lineal_0 L estacional | -0.07 | -0.07 | pasa |
| 8 | alice lineal_0 L interaccion | -0.02 | -0.02 | pasa |
| 8 | alice lineal_0 DML base | -0.23 | -0.23 | pasa |
| 8 | alice lineal_0 DML estacional | -0.01 | -0.01 | pasa |
| 8 | alice parada DML estacional | 1.48 | 1.48 | pasa |
| 8 | yulara lineal_0 DML base | -0.38 | -0.38 | pasa |
| 8 | yulara lineal_0 DML estacional | -0.18 | -0.18 | pasa |
| 9 | DS1 IC inf | 1.52 | 1.52 | pasa |
| 9 | DS1 IC sup | 2.2 | 2.2 | pasa |
| 9 | DS1 RdTools | 1.83 | 1.83 | pasa |
| 9 | DS1 RdTools | 1.83 | 1.83 | pasa |
| 9 | DS1 DML estacion | 2.13 | 2.13 | pasa |
| 9 | DS1 DML satelite | 1.92 | 1.92 | pasa |
| 9 | DS4 RdTools | 1.0 | 1.0 | pasa |
| 9 | DS4 DML estacion | 1.9 | 1.9 | pasa |
| 9 | DS4 DML satelite | 1.62 | 1.62 | pasa |
| 9 | DS10 RdTools | 1.31 | 1.31 | pasa |
| 9 | DS10 DML estacion | 9.62 | 9.62 | pasa |
| 9 | DS10 DML satelite | 9.48 | 9.48 | pasa |
| 10 | lineal_1 RdTools min | 0.85 | 0.85 | pasa |
| 10 | lineal_1 RdTools max | 0.96 | 0.96 | pasa |
| 10 | lineal_1 DML min | 0.84 | 0.84 | pasa |
| 10 | lineal_1 DML max | 0.93 | 0.93 | pasa |
| 10 | parada_total RdTools min | -0.44 | -0.44 | pasa |
| 10 | parada_total RdTools max | -0.34 | -0.34 | pasa |
| 10 | parada_total DML min | 2.47 | 2.47 | pasa |
| 10 | parada_total DML max | 2.74 | 2.74 | pasa |
| 10 | DS17 parada_total RdTools | 1.29 | 1.29 | pasa |
| 10 | DS17 parada_total DML | 5.93 | 5.93 | pasa |
| 11 | DS2 estacion 2011_2021 | 0.86 | 0.86 | pasa |
| 11 | DS2 estacion 2011_2016 | 0.02 | 0.02 | pasa |
| 11 | DS2 estacion 2011_2017 | 0.33 | 0.33 | pasa |
| 11 | DS2 estacion 2013_2021 | 1.26 | 1.26 | pasa |
| 11 | DS2 estacion 2016_2021 | 1.78 | 1.78 | pasa |
| 11 | DS2 satelite 2011_2021 | 0.59 | 0.59 | pasa |
| 11 | DS2 satelite 2011_2016 | -0.38 | -0.38 | pasa |
| 11 | DS2 satelite 2011_2017 | -0.1 | -0.1 | pasa |
| 11 | DS2 satelite 2013_2021 | 1.03 | 1.03 | pasa |
| 11 | DS2 satelite 2016_2021 | 1.38 | 1.38 | pasa |
| 12 | DS3 C_base | 0.72 | 0.72 | pasa |
| 12 | DS3 C_estacional | 0.71 | 0.71 | pasa |
| 12 | DS3 C_sat_base | 0.44 | 0.44 | pasa |
| 12 | DS3 C_sat_estacional | 0.52 | 0.52 | pasa |
| 12 | DS3 L_estacional | 0.84 | 0.84 | pasa |
| 12 | DS3 L_sat_estacional | 0.57 | 0.57 | pasa |
| 12 | DS3 rango | 0.44-0.72 | 0.44-0.72 | pasa |
| 13 | fiabilidad alta | DS1,DS2,DS3,DS4,DS5 | exacto | pasa |
| 13 | alarma | DS7,DS9,DS10,DS15,DS16,DS18,DS19,DS21 | exacto | pasa |
| 13 | IC robusto no excluye 0 | DS8,DS12,DS18,DS20 | exacto | pasa |
| 14 | DS15 YoY original | -1.66 | -1.66 | pasa |
| 14 | DS15 YoY mismas lecturas | -2.48 | -2.48 | pasa |
| 14 | DS17 YoY original | -16.29 | -16.29 | pasa |
| 14 | DS17 YoY mismas lecturas | 2.21 | 2.21 | pasa |
| 14 | DS1 DML enviada = reconciliacion | 1.74 | 1.74 | pasa |
| 14 | DS2 DML enviada = reconciliacion | 0.94 | 0.94 | pasa |
| 14 | DS3 DML enviada = reconciliacion | 0.79 | 0.79 | pasa |
| 14 | DS4 DML enviada = reconciliacion | 1.65 | 1.65 | pasa |
| 14 | DS5 DML enviada = reconciliacion | 0.91 | 0.91 | pasa |
| 14 | DS6 DML enviada = reconciliacion | 1.56 | 1.56 | pasa |
| 14 | DS7 DML enviada = reconciliacion | 18.63 | 18.63 | pasa |
| 14 | DS8 DML enviada = reconciliacion | 7.93 | 7.93 | pasa |
| 14 | DS9 DML enviada = reconciliacion | 0.13 | 0.13 | pasa |
| 14 | DS10 DML enviada = reconciliacion | 15.6 | 15.6 | pasa |
| 14 | DS11 DML enviada = reconciliacion | 6.14 | 6.14 | pasa |
| 14 | DS12 DML enviada = reconciliacion | 2.09 | 2.09 | pasa |
| 14 | DS13 DML enviada = reconciliacion | 2.51 | 2.51 | pasa |
| 14 | DS14 DML enviada = reconciliacion | 2.22 | 2.22 | pasa |
| 14 | DS15 DML enviada = reconciliacion | 15.35 | 15.35 | pasa |
| 14 | DS16 DML enviada = reconciliacion | 14.7 | 14.7 | pasa |
| 14 | DS17 DML enviada = reconciliacion | -2.6 | -2.6 | pasa |
| 14 | DS18 DML enviada = reconciliacion | 6.56 | 6.56 | pasa |
| 14 | DS19 DML enviada = reconciliacion | 6.52 | 6.52 | pasa |
| 14 | DS20 DML enviada = reconciliacion | 5.36 | 5.36 | pasa |
| 14 | DS21 DML enviada = reconciliacion | 12.41 | 12.41 | pasa |
| 14 | signo opuesto YoY / DML revisada | DS2,DS3,DS9,DS15,DS16,DS18,DS19,DS20,DS21 | DS2,DS3,DS9,DS15,DS16,DS18,DS19,DS20,DS21 | pasa |
| 15 | alice 2011 k_ineichen | 1.037 | 1.037 | pasa |
| 15 | alice 2019 k_ineichen | 1.119 | 1.119 | pasa |
| 15 | alice 2019 estacion_sobre_satelite | 1.073 | 1.073 | pasa |
| 15 | yulara 2016 k_ineichen | 1.042 | 1.042 | pasa |
| 15 | yulara 2021 k_ineichen | 1.044 | 1.044 | pasa |
| 15 | dias despejados alice / yulara | 1546 / 1050 | 1546 / 1050 | pasa |

Total: 236 comprobaciones, 0 fallos.
