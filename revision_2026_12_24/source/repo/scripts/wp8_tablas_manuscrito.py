"""Genera las tablas y figuras LaTeX del manuscrito revisado a partir de CSV existentes.

No calcula resultados nuevos: lee, convierte de unidad, formatea y comprueba.
Uso: python scripts/wp8_tablas_manuscrito.py [--salida RUTA]
"""
import argparse
import ast
import sys
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
R = RAIZ / "revision_igpl" / "resultados"
SISTEMAS = [f"DS{i}" for i in range(1, 22)]
COMPROBACIONES = []  # (tabla, descripcion, valor, esperado, resultado)


# ---------------------------------------------------------------- formato
def redondear(x, d=2):
    return Decimal(repr(float(x))).quantize(Decimal(1).scaleb(-d), rounding=ROUND_HALF_UP)


def num(x, d=2):
    if x is None or (isinstance(x, float) and np.isnan(x)) or pd.isna(x):
        return "--"
    q = redondear(x, d)
    if q < 0:
        return "$-$" + str(-q)
    return str(abs(q)) if q == 0 else str(q)


def ic(inf, sup, d=2):
    if pd.isna(inf) or pd.isna(sup):
        return "--"
    return f"[{num(inf, d)}, {num(sup, d)}]"


def rango(lo, hi, d=2):
    a, b = redondear(lo, d), redondear(hi, d)
    if a == b:
        return num(lo, d)
    if a < 0 or b < 0:
        return f"{num(lo, d)} to {num(hi, d)}"
    return f"{a}--{b}"


def comprobar(tabla, desc, valor, esperado, tol=0.005):
    r = float(redondear(valor, 2))
    ok = abs(r - esperado) <= tol + 1e-9
    COMPROBACIONES.append((tabla, desc, r, esperado, "pasa" if ok else "FALLA"))
    assert ok, f"[{tabla}] {desc}: {r} frente a {esperado}"


def hdr(*lineas):
    if len(lineas) == 1:
        return lineas[0]
    return "\\begin{tabular}[b]{@{}c@{}}" + "\\\\".join(lineas) + "\\end{tabular}"


def a_unidad_ini(r, anos, dbar):
    return r / (1 + r * anos * dbar / 100)


def longtable(label, caption, colspec, cabecera, filas, tam=None, fin_extra=None):
    ncol = len(cabecera)
    cab = " & ".join(cabecera) + " \\\\"
    s = []
    if tam:
        s.append("{\\" + tam + "\\setlength{\\tabcolsep}{3.5pt}")
    s.append("\\begin{longtable}{" + colspec + "}")
    s.append(f"\\caption{{{caption}}}\\label{{{label}}}\\\\")
    s.append("\\toprule")
    s.append(cab)
    s.append("\\midrule")
    s.append("\\endfirsthead")
    s.append(f"\\multicolumn{{{ncol}}}{{l}}{{\\tablename~\\thetable{{}} (continued)}}\\\\")
    s.append("\\toprule")
    s.append(cab)
    s.append("\\midrule")
    s.append("\\endhead")
    s.append("\\midrule")
    s.append(f"\\multicolumn{{{ncol}}}{{r}}{{\\emph{{Continued on next page}}}}\\\\")
    s.append("\\endfoot")
    s.append("\\bottomrule")
    s.append("\\endlastfoot")
    for f in filas:
        s.append(" & ".join(f) + " \\\\")
    s.append("\\end{longtable}")
    if tam:
        s.append("}")
    return "\n".join(s) + "\n"


def tabla_normal(label, caption, colspec, cabecera_lineas, filas, tam=None, resize=False, midrules=()):
    """filas: lista de listas de celdas; midrules: indices de fila antes de los que va \\midrule."""
    s = ["\\begin{table}[ht]", "\\centering"]
    if tam:
        s.append("\\" + tam)
    s.append(f"\\caption{{{caption}}}\\label{{{label}}}")
    if resize:
        s.append("\\resizebox{\\textwidth}{!}{%")
    s.append("\\begin{tabular}{" + colspec + "}")
    s.append("\\toprule")
    s.extend(cabecera_lineas)
    s.append("\\midrule")
    for i, f in enumerate(filas):
        if i in midrules:
            s.append("\\midrule")
        s.append(" & ".join(f) + " \\\\")
    s.append("\\bottomrule")
    s.append("\\end{tabular}")
    if resize:
        s.append("}")
    s.append("\\end{table}")
    return "\n".join(s) + "\n"


# ---------------------------------------------------------------- lectura
def leer(ruta):
    return pd.read_csv(R / ruta)


def por_sistema(df):
    d = df.set_index("system")
    assert d.index.is_unique, "sistema repetido"
    assert set(SISTEMAS) <= set(d.index), "faltan sistemas"
    return d.loc[SISTEMAS]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--salida", default=str(R.parent / "manuscrito" / "revision" / "tablas"))
    args = ap.parse_args()
    out = Path(args.salida)
    out.mkdir(parents=True, exist_ok=True)
    archivos = {}

    cla = por_sistema(leer("wp7_clasificacion/clasificacion_unidad_comun.csv"))
    tuc = por_sistema(leer("wp6_metodos/tabla_unidad_comun.csv"))
    mis = por_sistema(leer("wp6_metodos/mismos_anos_resumen.csv"))
    rec = por_sistema(leer("wp1_auditoria/especificaciones/reconciliacion.csv"))
    est = leer("wp2_robustez/estimadores.csv")
    est = por_sistema(est[(est.especificacion == "revisada") & (est.config == "A_RF_RF")])
    dia = leer("wp2_robustez/diagnostico_tiempo.csv")
    dia = por_sistema(dia[(dia.especificacion == "revisada") & (dia.config == "A_RF_RF")])
    inc = por_sistema(leer("wp3_incertidumbre/resumen.csv"))
    ea = leer("wp6_metodos/epoca_ano/epoca_ano.csv")
    ea = por_sistema(ea[(ea.conjunto == "panel_completo") & (ea.irradiancia == "estacion") & (ea.variante == "base")])
    rdi = leer("wp6_metodos/rdtools_intervalos/intervalos.csv")
    rdi = por_sistema(rdi[rdi.caso == "poa55"])
    anos, dbar = cla["anos"], cla["dbar"]

    # ------------------------------------------------ Tabla 1
    filas = []
    for s in SISTEMAS:
        lista = ast.literal_eval(ea.loc[s, "anos_lista"])
        filas.append([s, f"{min(lista)}--{max(lista)}", str(int(tuc.loc[s, "dias_todos"])),
                      num(tuc.loc[s, "plr_C_inicial_todos"]),
                      ic(cla.loc[s, "ic_hac365_inf_inicial"], cla.loc[s, "ic_hac365_sup_inicial"]),
                      num(tuc.loc[s, "plr_L_inicial_todos"]), num(mis.loc[s, "cf_media_200"]),
                      num(tuc.loc[s, "plr_C_inicial_completos"]), num(tuc.loc[s, "rd_poa55_tasa"])])
    for s, (a, b, c, d, e) in {"DS1": (1.71, 1.72, 1.78, 1.73, 1.83)}.items():
        comprobar("1", "DS1 DML", tuc.loc[s, "plr_C_inicial_todos"], a)
        comprobar("1", "DS1 regresion", tuc.loc[s, "plr_L_inicial_todos"], b)
        comprobar("1", "DS1 contrafactual", mis.loc[s, "cf_media_200"], c)
        comprobar("1", "DS1 dias completos", tuc.loc[s, "plr_C_inicial_completos"], d)
        comprobar("1", "DS1 RdTools", tuc.loc[s, "rd_poa55_tasa"], e)
    comprobar("1", "DS7 DML", tuc.loc["DS7", "plr_C_inicial_todos"], 9.45)
    comprobar("1", "DS7 HAC inf", cla.loc["DS7", "ic_hac365_inf_inicial"], 8.00)
    comprobar("1", "DS7 HAC sup", cla.loc["DS7", "ic_hac365_sup_inicial"], 10.59)
    comprobar("1", "DS17 DML", tuc.loc["DS17", "plr_C_inicial_todos"], -2.50)
    comprobar("1", "DS17 contrafactual", mis.loc["DS17", "cf_media_200"], -1.25)
    comprobar("1", "DS18 contrafactual", mis.loc["DS18", "cf_media_200"], 7.80)
    tasas_t1 = {s: (tuc.loc[s, "plr_C_inicial_todos"], cla.loc[s, "ic_hac365_inf_inicial"],
                    cla.loc[s, "ic_hac365_sup_inicial"], tuc.loc[s, "plr_L_inicial_todos"],
                    mis.loc[s, "cf_media_200"]) for s in SISTEMAS}
    archivos["tab_main_rates.tex"] = longtable(
        "tab:main-rates",
        "Weather-adjusted drift of the 21 systems in the revised specification, in \\%/year relative to the initial level (positive values are losses). DML: RF/RF estimate with its 95\\% HAC interval (365-day lag). Regression and counterfactual: the other two estimators on the same days. Full-production days: DML restricted to days with complete data coverage and production. RdTools: sensor-based year-on-year estimate on its own selection of years.",
        "lcrrcrrrr",
        ["System", "Years", "$n$", "DML", "95\\% HAC CI", "Regression", "Counterfactual",
         hdr("DML, full-", "production days"), "RdTools"], filas, tam="footnotesize")

    # ------------------------------------------------ Tabla 2
    filas = []
    for s in SISTEMAS:
        filas.append([s, num(rec.loc[s, "plr_enviada"]), num(rec.loc[s, "plr_filtrada"]), num(rec.loc[s, "plr_revisada"]),
                      num(cla.loc[s, "plr_revisada_inicial"]), num(rec.loc[s, "r2_energia_enviada"]),
                      num(rec.loc[s, "r2_energia_revisada"]), str(int(rec.loc[s, "n_obs_enviada"])),
                      str(int(rec.loc[s, "n_obs_revisada"]))])
    for s, v in {"DS8": (7.93, 7.96, 0.98, 0.93), "DS9": (0.13, 0.12, 11.85, 7.46), "DS21": (12.41, 12.40, 7.44, 6.22)}.items():
        comprobar("2", f"{s} enviada", rec.loc[s, "plr_enviada"], v[0])
        comprobar("2", f"{s} filtrada", rec.loc[s, "plr_filtrada"], v[1])
        comprobar("2", f"{s} revisada", rec.loc[s, "plr_revisada"], v[2])
        comprobar("2", f"{s} revisada inicial", cla.loc[s, "plr_revisada_inicial"], v[3])
    archivos["tab_reconciliation.tex"] = longtable(
        "tab:reconciliation",
        "Reconciliation between the submitted and the revised estimates (RF/RF). Submitted, filtered and revised rates are relative to mean energy, the unit of the submitted version; the last rate column gives the revised rate relative to the initial level, the unit used in this paper. $R^2_Y$ is the out-of-fold fit of the energy model.",
        "lrrrrrrrr",
        ["System", "Submitted", "Filtered", "Revised", hdr("Revised,", "initial level"),
         hdr("$R^2_Y$", "submitted"), hdr("$R^2_Y$", "revised"), hdr("$n$", "submitted"), hdr("$n$", "revised")],
        filas, tam="footnotesize")

    # ------------------------------------------------ Tabla 3
    conv = {k: pd.Series({s: a_unidad_ini(est.loc[s, k], anos[s], dbar[s]) for s in SISTEMAS})
            for k in ["plr_A", "plr_L", "plr_B", "plr_C"]}
    for k, v in zip(["A", "L", "B", "C"], (1.10, 1.88, 2.25, 1.87)):
        comprobar("3", f"DS1 {k} (unidad enviada, antes de convertir)", est.loc["DS1", "plr_" + k], v)
    for s in SISTEMAS:
        comprobar("3", f"{s} C convertida = plr_revisada_inicial", conv["plr_C"][s], float(redondear(cla.loc[s, "plr_revisada_inicial"])))
        comprobar("3", f"{s} L convertida = plr_L_inicial_todos", conv["plr_L"][s], float(redondear(tuc.loc[s, "plr_L_inicial_todos"])))
    filas = [[s, num(conv["plr_A"][s]), num(conv["plr_L"][s]), num(conv["plr_B"][s]), num(conv["plr_C"][s]),
              num(est.loc[s, "ratio_B_sobre_C"])] for s in SISTEMAS]
    archivos["tab_estimators.tex"] = longtable(
        "tab:estimators",
        "Four estimators on the same days (revised specification, random forests). A: raw trend of daily energy on time. L: linear regression of energy on time and weather. B: out-of-fold energy residual regressed on centred time, without residualizing time. C: DML. Rates in \\%/year relative to the initial level; B/C is the ratio of the two slopes.",
        "lrrrrr", ["System", "A", "L", "B", "C (DML)", "B/C"], filas)

    # ------------------------------------------------ Tabla 4
    comprobar("4", "DS1 R2_Y", cla.loc["DS1", "r2_energia"], 0.78)
    comprobar("4", "DS1 R2_D", dia.loc["DS1", "r2_tiempo"], -0.65)
    comprobar("4", "DS7 full-model", cla.loc["DS7", "r2_modelo_completo"], 0.52)
    filas = [[s, num(cla.loc[s, "r2_energia"]), num(dia.loc[s, "r2_tiempo"]), num(dia.loc[s, "r2_trivial"]),
              num(est.loc[s, "var_D"], 3), num(dia.loc[s, "var_d_tilde"], 3), num(cla.loc[s, "r2_modelo_completo"])]
             for s in SISTEMAS]
    archivos["tab_nuisance.tex"] = longtable(
        "tab:nuisance",
        "Out-of-fold diagnostics of the nuisance models in the revised specification (RF/RF). $R^2_Y$: energy model. $R^2_D$: time model. Trivial $R^2_D$: the value obtained by predicting the mean time of the training folds. Full-model $R^2$: energy model plus the estimated time term.",
        "lrrrrrr",
        ["System", "$R^2_Y$", "$R^2_D$", "Trivial $R^2_D$", "$\\mathrm{Var}(D)$", "$\\mathrm{Var}(\\widetilde{D})$", "Full-model $R^2$"],
        filas)

    # ------------------------------------------------ Tabla 5
    ext = ["ic_nominal", "ic_hac365", "ic_bootstrap", "ic_jackknife"]
    filas = []
    for s in SISTEMAS:
        f = [s, num(a_unidad_ini(inc.loc[s, "plr_pct"], anos[s], dbar[s]))]
        comprobar("5", f"{s} tasa convertida", a_unidad_ini(inc.loc[s, "plr_pct"], anos[s], dbar[s]),
                  float(redondear(cla.loc[s, "plr_revisada_inicial"])))
        for e in ext:
            lo = a_unidad_ini(inc.loc[s, e + "_inf"], anos[s], dbar[s])
            hi = a_unidad_ini(inc.loc[s, e + "_sup"], anos[s], dbar[s])
            assert lo <= hi, f"[5] {s} {e}: inf > sup tras convertir"
            if e == "ic_hac365":
                comprobar("5", f"{s} HAC inf", lo, float(redondear(cla.loc[s, "ic_hac365_inf_inicial"])))
                comprobar("5", f"{s} HAC sup", hi, float(redondear(cla.loc[s, "ic_hac365_sup_inicial"])))
            f.append(ic(lo, hi))
        f.append(num(inc.loc[s, "cociente_se_hac365_nominal"], 1))
        filas.append(f)
    archivos["tab_intervals.tex"] = longtable(
        "tab:intervals",
        "95\\% intervals of the DML rate (RF/RF, revised specification), in \\%/year relative to the initial level. Nominal: heteroskedasticity-robust. HAC: Newey--West with a 365-day lag. Block bootstrap: 90-day moving blocks. Jackknife: leave-one-year-out with full refitting. SE ratio: HAC-365 standard error divided by the nominal one.",
        "lrccccr", ["System", "Rate", "Nominal", "HAC, 365 days", "Block bootstrap", "Jackknife by year", "SE ratio"],
        filas, tam="footnotesize")

    # ------------------------------------------------ simulacion (6 y 8)
    ESC = [("lineal_0", "No loss"), ("lineal_05", "Linear 0.5\\%/yr"), ("lineal_1", "Linear 1\\%/yr"),
           ("lineal_2", "Linear 2\\%/yr"), ("parada", "Outage"), ("salto", "15\\% step"),
           ("sensor", "Sensor drift"), ("huecos", "Data gaps")]
    SIT = [("alice", "Alice Springs"), ("yulara", "Yulara")]

    def pivot(df, col, filtro, valor):
        d = df[filtro(df)]
        assert not d.duplicated(["emplazamiento", "escenario"]).any(), f"duplicados en {col}"
        return d.set_index(["emplazamiento", "escenario"])[valor]

    uc = leer("wp4_simulacion/unidad_comun/resumen_estimadores_unidad_comun.csv")
    cf = leer("wp4_simulacion/contrafactual/resumen_contrafactual.csv")
    yy = leer("wp4_simulacion/yoy/resumen_yoy.csv")
    verdad = pivot(uc, "v", lambda d: d.estimador == "C_rf", "verdad_total")
    dml = pivot(uc, "dml", lambda d: d.estimador == "C_rf", "media")
    dml_sd = pivot(uc, "dmlsd", lambda d: d.estimador == "C_rf", "desv_tipica")
    reg = pivot(uc, "reg", lambda d: d.estimador == "L", "media")
    cfm = pivot(cf, "cf", lambda d: d.variante == "cf_media_200", "media")
    yym = pivot(yy, "yoy", lambda d: d.estimador == "yoy", "media")
    yysd = pivot(yy, "yoysd", lambda d: d.estimador == "yoy", "desv_tipica")
    for (k, nm), v in {("alice", "lineal_1"): (1.01, 0.79, 0.80, 0.83, 1.00),
                       ("alice", "parada"): (1.19, 0.98, 0.94, 1.03, 0.51),
                       ("yulara", "salto"): (3.80, 3.39, 3.40, 3.41, 1.49)}.items():
        for lab, ser, ev in zip(["verdad", "DML", "regresion", "contrafactual", "YoY"],
                                [verdad, dml, reg, cfm, yym], v):
            comprobar("6", f"{k} {nm} {lab}", ser[(k, nm)], ev)
    filas = []
    mid = []
    for i, (k, nk) in enumerate(SIT):
        if i:
            mid.append(len(filas))
        for e, ne in ESC:
            idx = (k, e)
            filas.append([nk, ne, num(verdad[idx]), num(dml[idx]), num(reg[idx]), num(cfm[idx]),
                          num(yym[idx]), num(dml_sd[idx]), num(yysd[idx])])
    archivos["tab_simulation.tex"] = tabla_normal(
        "tab:simulation",
        "Simulation with known loss: mean of 200 repetitions per scenario, in \\%/year relative to the initial level. True loss is the total loss of the scenario. YoY is the RdTools year-on-year estimator applied to the simulated daily performance ratio. SD: standard deviation across repetitions.",
        "llrrrrrrr",
        ["Site & Scenario & True loss & DML & Regression & Counterfactual & YoY & SD DML & SD YoY \\\\"],
        filas, tam="small", resize=True, midrules=mid)

    # ------------------------------------------------ Tabla 7
    cob = leer("wp4_simulacion/corridas/resumen_intervalos.csv")
    lin = ["lineal_0", "lineal_05", "lineal_1", "lineal_2"]
    INT = [("nominal", "Nominal"), ("hac365", "HAC, 365 days"), ("hac90", "HAC, 90 days"),
           ("hac_auto", "HAC, automatic lag"), ("bootstrap", "Block bootstrap"), ("jackknife", "Jackknife by year")]
    cols7 = [("alice", "rf"), ("alice", "ridge"), ("yulara", "rf"), ("yulara", "ridge")]
    esc_fr = cob.cobertura_total.max() <= 1.0
    rng = {}
    filas = []
    for i, n in INT:
        f = [n]
        for k, cfg in cols7:
            d = cob[(cob.emplazamiento == k) & (cob.configuracion == cfg) & (cob.intervalo == i) & cob.escenario.isin(lin)]
            if d.empty:
                f.append("--")
                continue
            v = d.cobertura_total * (100 if esc_fr else 1)
            # Redondeo half-up, como en el resto de tablas (12,5 -> 13)
            lo, hi = int(redondear(v.min(), 0)), int(redondear(v.max(), 0))
            rng[(i, k, cfg)] = (lo, hi)
            f.append(str(lo) if lo == hi else f"{lo}--{hi}")
        filas.append(f)
    for (i, k, cfg), (a, b) in {("nominal", "alice", "rf"): (13, 14), ("hac365", "alice", "rf"): (35, 36),
                                ("jackknife", "yulara", "ridge"): (97, 98), ("bootstrap", "alice", "ridge"): (69, 73)}.items():
        lo, hi = rng[(i, k, cfg)]
        COMPROBACIONES.append(("7", f"{k} {cfg} {i}", f"{lo}-{hi}", f"{a}-{b}", "pasa" if (lo, hi) == (a, b) else "FALLA"))
        assert (lo, hi) == (a, b), f"[7] {k} {cfg} {i}: {lo}-{hi} frente a {a}-{b}"
    archivos["tab_coverage.tex"] = tabla_normal(
        "tab:coverage",
        "Share of repetitions (\\%) in which the 95\\% interval contains the true total loss, in the four scenarios with linear loss (range across scenarios).",
        "lcccc", ["Interval & Alice Springs, RF & Alice Springs, Ridge & Yulara, RF & Yulara, Ridge \\\\"], filas)

    # ------------------------------------------------ Tabla 8
    sea = leer("wp4_simulacion/epoca_ano/resumen_epoca_ano.csv")

    def pe(estim):
        return pivot(sea, estim, lambda d: d.estimador == estim, "media")

    ver8 = pivot(sea, "v", lambda d: d.estimador == "L_base", "verdad_total_inicial")
    s8 = {k: pe(k) for k in ["L_base", "L_estacional", "L_interaccion", "C_rf_base", "C_rf_estacional"]}
    for lab, k, ev in zip(["L base", "L estacional", "L interaccion", "DML base", "DML estacional"],
                          ["L_base", "L_estacional", "L_interaccion", "C_rf_base", "C_rf_estacional"],
                          (-0.23, -0.07, -0.02, -0.23, -0.01)):
        comprobar("8", f"alice lineal_0 {lab}", s8[k][("alice", "lineal_0")], ev)
    comprobar("8", "alice parada DML estacional", s8["C_rf_estacional"][("alice", "parada")], 1.48)
    comprobar("8", "yulara lineal_0 DML base", s8["C_rf_base"][("yulara", "lineal_0")], -0.38)
    comprobar("8", "yulara lineal_0 DML estacional", s8["C_rf_estacional"][("yulara", "lineal_0")], -0.18)
    filas = []
    mid = []
    for i, (k, nk) in enumerate(SIT):
        if i:
            mid.append(len(filas))
        for e, ne in ESC:
            idx = (k, e)
            filas.append([nk, ne, num(ver8[idx])] + [num(s8[x][idx]) for x in
                          ["L_base", "L_estacional", "L_interaccion", "C_rf_base", "C_rf_estacional"]])
    archivos["tab_season_sim.tex"] = tabla_normal(
        "tab:season-sim",
        "Sensitivity to time-of-year terms in the simulation: mean of 200 repetitions, in \\%/year relative to the initial level. Base: weather covariates only. Seasonal: adding the sine and cosine of the day of the year. Interaction: adding irradiance times each harmonic (regression only).",
        "llrrrrrr",
        ["Site & Scenario & True loss & \\multicolumn{3}{c}{Regression} & \\multicolumn{2}{c}{DML} \\\\",
         "\\cmidrule(lr){4-6}\\cmidrule(lr){7-8}",
         " & & & Base & Seasonal & Interaction & Base & Seasonal \\\\"],
        filas, tam="small", resize=True, midrules=mid)

    # ------------------------------------------------ Tabla 9
    for s in SISTEMAS:
        assert rdi.loc[s, "ic_bloques30_95_inf"] <= rdi.loc[s, "ic_bloques30_95_sup"], f"[9] {s} inf > sup"
    comprobar("9", "DS1 IC inf", rdi.loc["DS1", "ic_bloques30_95_inf"], 1.52)
    comprobar("9", "DS1 IC sup", rdi.loc["DS1", "ic_bloques30_95_sup"], 2.20)
    comprobar("9", "DS1 RdTools", tuc.loc["DS1", "rd_poa55_tasa"], 1.83)
    for s, v in {"DS1": (1.83, 2.13, 1.92), "DS4": (1.00, 1.90, 1.62), "DS10": (1.31, 9.62, 9.48)}.items():
        comprobar("9", f"{s} RdTools", tuc.loc[s, "rd_poa55_tasa"], v[0])
        comprobar("9", f"{s} DML estacion", mis.loc[s, "C_anos_rd"], v[1])
        comprobar("9", f"{s} DML satelite", mis.loc[s, "C_sat_anos_rd"], v[2])
    filas = []
    for s in SISTEMAS:
        filas.append([s, str(tuc.loc[s, "rd_poa55_anos"]).replace("-", "--"), num(tuc.loc[s, "rd_poa55_tasa"]),
                      ic(rdi.loc[s, "ic_bloques30_95_inf"], rdi.loc[s, "ic_bloques30_95_sup"]),
                      num(mis.loc[s, "C_anos_rd"]), num(mis.loc[s, "C_sat_anos_rd"]), num(tuc.loc[s, "plr_C_inicial_completos"])])
    archivos["tab_rdtools.tex"] = longtable(
        "tab:rdtools",
        "RdTools and DML on the years selected by RdTools, in \\%/year relative to the initial level. RdTools interval: 95\\% circular block bootstrap with 30-day blocks. DML is refitted on the same years with the station irradiance and with the satellite irradiance.",
        "lcrcrrr",
        ["System", hdr("Years used", "by RdTools"), "RdTools", hdr("RdTools", "95\\% CI"), hdr("DML,", "station"),
         hdr("DML,", "satellite"), hdr("DML, full-", "production days")], filas, tam="footnotesize")

    # ------------------------------------------------ Tabla 10
    iy = leer("wp6_metodos/rdtools_inyeccion/inyeccion.csv")
    esperadas = ["base", "lineal_05", "lineal_1", "salto", "parada", "parada_total"]
    assert set(iy.inyeccion.unique()) == set(esperadas), iy.inyeccion.unique()
    INY = [("lineal_05", "Linear 0.5\\%/yr"), ("lineal_1", "Linear 1\\%/yr"), ("salto", "15\\% step at mid-window"),
           ("parada", "270 days at 30\\%"), ("parada_total", "Total outage, Jun--Nov 2020")]
    filas = []
    val = {}
    for k, nk in INY:
        d = iy[iy.inyeccion == k].set_index("system")
        a = d.loc[["DS1", "DS2", "DS3", "DS4"]]
        v17 = d.loc["DS17"]
        val[k] = (a, v17)
        filas.append([nk, rango(a.referencia_factor.min(), a.referencia_factor.max()),
                      rango(a.rd_cambio.min(), a.rd_cambio.max()), rango(a.C_cambio.min(), a.C_cambio.max()),
                      rango(a.CF_cambio.min(), a.CF_cambio.max()), num(v17.rd_cambio), num(v17.C_cambio)])
    a, v17 = val["lineal_1"]
    comprobar("10", "lineal_1 RdTools min", a.rd_cambio.min(), 0.85); comprobar("10", "lineal_1 RdTools max", a.rd_cambio.max(), 0.96)
    comprobar("10", "lineal_1 DML min", a.C_cambio.min(), 0.84); comprobar("10", "lineal_1 DML max", a.C_cambio.max(), 0.93)
    a, v17 = val["parada_total"]
    comprobar("10", "parada_total RdTools min", a.rd_cambio.min(), -0.44); comprobar("10", "parada_total RdTools max", a.rd_cambio.max(), -0.34)
    comprobar("10", "parada_total DML min", a.C_cambio.min(), 2.47); comprobar("10", "parada_total DML max", a.C_cambio.max(), 2.74)
    comprobar("10", "DS17 parada_total RdTools", v17.rd_cambio, 1.29); comprobar("10", "DS17 parada_total DML", v17.C_cambio, 5.93)
    archivos["tab_injection.tex"] = tabla_normal(
        "tab:injection",
        "Known losses imposed on the five-minute power of real systems and run through the complete RdTools chain: change of each rate with respect to the run without imposed loss, in \\%/year. Ranges are over DS1--DS4. Imposed: rate of the imposed factor itself.",
        "lcccccc",
        ["Imposed loss & \\multicolumn{4}{c}{DS1--DS4} & \\multicolumn{2}{c}{DS17} \\\\",
         "\\cmidrule(lr){2-5}\\cmidrule(lr){6-7}",
         " & Imposed & RdTools & DML & Counterfactual & RdTools & DML \\\\"],
        filas, tam="footnotesize")

    # ------------------------------------------------ Tabla 11
    per = leer("wp5_referencia_satelite/periodos/tasas_periodos.csv")
    VENT = ["2011_2021", "2011_2016", "2011_2017", "2013_2021", "2016_2021"]
    pv = per.set_index(["system", "ventana", "irradiancia"]).plr_C_inicial
    assert pv.index.is_unique
    for k, vals in {"estacion": (0.86, 0.02, 0.33, 1.26, 1.78), "satelite": (0.59, -0.38, -0.10, 1.03, 1.38)}.items():
        for w, ev in zip(VENT, vals):
            comprobar("11", f"DS2 {k} {w}", pv[("DS2", w, k)], ev)
    filas = []
    for s in SISTEMAS[:5]:
        f = [s]
        for w in VENT:
            f += [num(pv[(s, w, "estacion")]), num(pv[(s, w, "satelite")])]
        filas.append(f)
    cab = "System" + "".join(f" & \\multicolumn{{2}}{{c}}{{{w.replace('_', '--')}}}" for w in VENT) + " \\\\"
    cm = "".join(f"\\cmidrule(lr){{{2 + 2 * i}-{3 + 2 * i}}}" for i in range(5))
    sub = " & " + " & ".join(["Station", "Satellite"] * 5) + " \\\\"
    archivos["tab_periods.tex"] = tabla_normal(
        "tab:periods",
        "DML rates of the five high-reliability systems by period, with the station and the satellite irradiance (\\%/year relative to the initial level of each period).",
        "l" + "rr" * 5, [cab, cm, sub], filas, tam="small", resize=True)

    # ------------------------------------------------ Tabla 12
    er = por_sistema(leer("wp6_metodos/epoca_ano/epoca_ano_resumen.csv"))
    for k, ev in zip(["C_base", "C_estacional", "C_sat_base", "C_sat_estacional", "L_estacional", "L_sat_estacional"],
                     (0.72, 0.71, 0.44, 0.52, 0.84, 0.57)):
        comprobar("12", f"DS3 {k}", er.loc["DS3", k], ev)
    filas = []
    for s in SISTEMAS[:5]:
        cs = [er.loc[s, k] for k in ["C_base", "C_estacional", "C_sat_base", "C_sat_estacional"]]
        rr = [float(redondear(c)) for c in cs]
        if s == "DS3":
            assert (min(rr), max(rr)) == (0.44, 0.72), "[12] rango DS3"
        filas.append([s] + [num(c) for c in cs] + [num(er.loc[s, "L_estacional"]), num(er.loc[s, "L_sat_estacional"]),
                                                   rango(min(cs), max(cs))])
    COMPROBACIONES.append(("12", "DS3 rango", "0.44-0.72", "0.44-0.72", "pasa"))
    archivos["tab_range.tex"] = tabla_normal(
        "tab:range",
        "Sensitivity of the five high-reliability systems to the irradiance source and to time-of-year terms, in \\%/year relative to the initial level. Range: minimum and maximum of the four DML variants (station or satellite, with or without time-of-year terms).",
        "lrrrrrrc",
        ["System & \\multicolumn{4}{c}{DML} & \\multicolumn{2}{c}{Regression, seasonal} & Range \\\\",
         "\\cmidrule(lr){2-5}\\cmidrule(lr){6-7}",
         " & " + " & ".join([hdr("Station", "(main)"), hdr("Station,", "seasonal"), "Satellite",
                             hdr("Satellite,", "seasonal"), "Station", "Satellite", "of DML"]) + " \\\\"],
        filas, tam="small")

    # ------------------------------------------------ Tabla 13
    FORMA = {"M1": "line", "M2": "level shift", "M3": "two segments"}
    MAG = {"moderada": "moderate", "alarma": "alarm", "ganancia aparente": "apparent gain"}
    FIA = {"alta": "high", "baja": "low"}
    assert set(cla.modelo_preferido_forma) <= set(FORMA), set(cla.modelo_preferido_forma)
    assert set(cla.magnitud_umbral_5) <= set(MAG) and set(cla.fiabilidad) <= set(FIA)
    assert cla.cumple_intervalo_robusto.dtype == bool
    alta = set(cla.index[cla.fiabilidad == "alta"])
    alarma = set(cla.index[cla.magnitud_umbral_5 == "alarma"])
    nocero = set(cla.index[~cla.cumple_intervalo_robusto])
    for desc, got, exp in [("fiabilidad alta", alta, {f"DS{i}" for i in range(1, 6)}),
                           ("alarma", alarma, {"DS7", "DS9", "DS10", "DS15", "DS16", "DS18", "DS19", "DS21"}),
                           ("IC robusto no excluye 0", nocero, {"DS8", "DS12", "DS18", "DS20"})]:
        COMPROBACIONES.append(("13", desc, ",".join(sorted(got, key=lambda x: int(x[2:]))), "exacto", "pasa" if got == exp else "FALLA"))
        assert got == exp, f"[13] {desc}: {sorted(got)} frente a {sorted(exp)}"
    filas = []
    for s in SISTEMAS:
        c = cla.loc[s]
        filas.append([s, num(c.plr_revisada_inicial), MAG[c.magnitud_umbral_5], num(c.r2_energia),
                      f"{num(c.rango_especificaciones_inicial)} / {num(c.limite_rango_inicial)}",
                      "yes" if c.cumple_intervalo_robusto else "no", FORMA[c.modelo_preferido_forma],
                      FIA[c.fiabilidad], num(c.plr_dias_produccion_completa_inicial)])
    archivos["tab_classification.tex"] = longtable(
        "tab:classification",
        "Two-axis classification with the rules fixed in advance. Magnitude: alarm above 5\\%/year. Reliability is high only if all four conditions hold: $R^2_Y \\geq 0.4$; variation across 13 specifications within the larger of 0.5 points and 25\\% of the rate; robust interval excluding zero; and a straight line preferred to a level shift. Rates in \\%/year relative to the initial level.",
        "lrlrcclcr",
        ["System", "Rate", "Magnitude", "$R^2_Y$", hdr("Spec. range", "/ limit"), hdr("Robust CI", "excludes zero"),
         hdr("Preferred", "shape"), "Reliability", hdr("Full-production", "days")], filas, tam="footnotesize")

    # ------------------------------------------------ Tabla 14 (apendice, YoY del envio)
    yo = por_sistema(leer("comparacion_interanual/resumen_por_sistema.csv"))
    comprobar("14", "DS15 YoY original", yo.loc["DS15", "original_yoy_pct"], -1.66)
    comprobar("14", "DS15 YoY mismas lecturas", yo.loc["DS15", "matched_times_yoy_pct"], -2.48)
    comprobar("14", "DS17 YoY original", yo.loc["DS17", "original_yoy_pct"], -16.29)
    comprobar("14", "DS17 YoY mismas lecturas", yo.loc["DS17", "matched_times_yoy_pct"], 2.21)
    for s in SISTEMAS:
        comprobar("14", f"{s} DML enviada = reconciliacion", yo.loc[s, "archived_dml_loss_pct"],
                  float(redondear(rec.loc[s, "plr_enviada"])))
    opuestos = [s for s in SISTEMAS if yo.loc[s, "original_yoy_pct"] * cla.loc[s, "plr_revisada_inicial"] < 0]
    esperados = ["DS2", "DS3", "DS9", "DS15", "DS16", "DS18", "DS19", "DS20", "DS21"]
    COMPROBACIONES.append(("14", "signo opuesto YoY / DML revisada", ",".join(opuestos), ",".join(esperados),
                           "pasa" if opuestos == esperados else "FALLA"))
    assert opuestos == esperados, f"[14] signos opuestos: {opuestos}"
    filas = [[s, num(yo.loc[s, "original_yoy_pct"]), num(yo.loc[s, "matched_days_yoy_pct"]),
              num(yo.loc[s, "matched_times_yoy_pct"]), num(yo.loc[s, "archived_dml_loss_pct"]),
              num(cla.loc[s, "plr_revisada_inicial"])] for s in SISTEMAS]
    archivos["tab_yoy.tex"] = longtable(
        "tab:yoy",
        "The year-on-year comparator of the submitted version (\\%/year, positive values are losses): median of the changes of recorded annual energy between consecutive years, without weather adjustment. Same days and same readings: the two totals of each pair are recomputed on the days, or on the individual readings, present in both years. Submitted DML is relative to mean energy; revised DML is relative to the initial level.",
        "lrrrrr",
        ["System", "YoY", "Same days", "Same readings", hdr("DML,", "submitted"), hdr("DML,", "revised")], filas)

    # ------------------------------------------------ Tabla 15 (apendice, sensor a mediodia)
    sen = leer("wp5_referencia_satelite/sensor_mediodia_anual.csv")
    sa = sen[sen.system == "DS3"].set_index("year")
    sy = sen[sen.system == "DS17"].set_index("year")
    assert sa.index.is_unique and sy.index.is_unique
    assert list(sa.index) == list(range(2011, 2022)) and list(sy.index) == list(range(2016, 2022))
    for (ser, y, col), ev in {("a", 2011, "k_ineichen"): 1.037, ("a", 2019, "k_ineichen"): 1.119,
                              ("a", 2019, "estacion_sobre_satelite"): 1.073, ("y", 2016, "k_ineichen"): 1.042,
                              ("y", 2021, "k_ineichen"): 1.044}.items():
        v = (sa if ser == "a" else sy).loc[y, col]
        r = float(redondear(v, 3))
        COMPROBACIONES.append(("15", f"{'alice' if ser == 'a' else 'yulara'} {y} {col}", r, ev, "pasa" if abs(r - ev) < 1e-9 else "FALLA"))
        assert abs(r - ev) < 1e-9, f"[15] {ser} {y} {col}: {r} frente a {ev}"
    assert int(sa.dias_despejados.sum()) == 1546 and int(sy.dias_despejados.sum()) == 1050
    COMPROBACIONES.append(("15", "dias despejados alice / yulara", "1546 / 1050", "1546 / 1050", "pasa"))
    filas = []
    for y in range(2011, 2022):
        f = [str(y), str(int(sa.loc[y, "dias_despejados"])), num(sa.loc[y, "k_ineichen"], 3),
             num(sa.loc[y, "estacion_sobre_satelite"], 3)]
        f += [str(int(sy.loc[y, "dias_despejados"])), num(sy.loc[y, "k_ineichen"], 3)] if y in sy.index else ["--", "--"]
        filas.append(f)
    archivos["tab_sensor.tex"] = tabla_normal(
        "tab:sensor",
        "Stability of the global horizontal irradiance sensors on clear days. Reading/model: annual median of the ratio between the irradiance read between 11:30 and 13:30 and the Ineichen clear-sky model. Station/satellite: annual median, on the same days, of the ratio between the daily station irradiance and the satellite irradiance.",
        "lrrrrr",
        ["Year & \\multicolumn{3}{c}{Alice Springs} & \\multicolumn{2}{c}{Yulara} \\\\",
         "\\cmidrule(lr){2-4}\\cmidrule(lr){5-6}",
         " & Clear days & Reading/model & Station/satellite & Clear days & Reading/model \\\\"],
        filas, tam="small")

    # ------------------------------------------------ Figura 16
    base, mrk = [], []
    dat = {"dml": [], "reg": [], "cf": []}
    for i, s in enumerate(SISTEMAS, 1):
        c, lo, hi, l, cfv = tasas_t1[s]
        r3 = lambda x: f"{float(redondear(x, 3)):.3f}"
        dat["dml"].append(f"({i - 0.22},{r3(c)}) += (0,{r3(hi - c)}) -= (0,{r3(c - lo)})")
        dat["reg"].append(f"({i},{r3(l)})")
        dat["cf"].append(f"({i + 0.22},{r3(cfv)})")
    fig = ["\\begin{tikzpicture}", "\\begin{axis}[width=\\textwidth, height=7.5cm,",
           "  xmin=0.4, xmax=21.6, ymin=-6, ymax=14, grid=major,",
           "  xtick={" + ",".join(str(i) for i in range(1, 22)) + "},",
           "  xticklabels={" + ",".join(SISTEMAS) + "},",
           "  x tick label style={rotate=60, anchor=east, font=\\scriptsize},",
           "  ylabel={Weather-adjusted drift (\\%/year)}, ylabel style={font=\\small},",
           "  y tick label style={font=\\scriptsize},",
           "  legend style={at={(0.02,0.98)}, anchor=north west, font=\\scriptsize, draw=black!60},",
           "  legend cell align=left]",
           "\\addplot[only marks, mark=*, mark size=1.6pt, black, fill=black, error bars/.cd, y dir=both, y explicit,",
           "  error bar style={black, line width=0.5pt}] coordinates {",
           "  " + "\n  ".join(dat["dml"]) + "};",
           "\\addlegendentry{DML (95\\% HAC interval)}",
           "\\addplot[only marks, mark=square, mark size=1.8pt, black!70, fill=white] coordinates {" + " ".join(dat["reg"]) + "};",
           "\\addlegendentry{Regression}",
           "\\addplot[only marks, mark=triangle*, mark size=2.2pt, black!50, fill=black!50] coordinates {" + " ".join(dat["cf"]) + "};",
           "\\addlegendentry{Counterfactual}",
           "\\draw[black, solid, line width=0.6pt] (axis cs:0.4,0) -- (axis cs:21.6,0);",
           "\\draw[black, dashed, line width=0.6pt] (axis cs:0.4,5) -- (axis cs:21.6,5);",
           "\\end{axis}", "\\end{tikzpicture}"]
    archivos["fig_rates.tex"] = "\n".join(fig) + "\n"

    # ------------------------------------------------ Figura 17
    sm = leer("wp5_diagnostico/series_mensuales.csv")
    sm = sm[sm.n_dias >= 10]
    g = ["\\usepgfplotslibrary{groupplots}", "\\begin{tikzpicture}",
         "\\begin{groupplot}[group style={group size=2 by 2, horizontal sep=1.6cm, vertical sep=1.5cm},",
         "  width=0.48\\textwidth, height=5cm, xmin=2011, xmax=2022, xtick={2011,2013,2015,2017,2019,2021},",
         "  tick label style={font=\\scriptsize}, xticklabel style={/pgf/number format/.cd, 1000 sep={}}, title style={font=\\small}, grid=major,",
         "  ylabel={Energy residual (\\% of mean energy)}, ylabel style={font=\\scriptsize}]"]
    for s in ["DS3", "DS7", "DS15", "DS17"]:
        d = sm[sm.system == s].copy()
        assert len(d) > 0, f"[17] {s} sin meses"
        f = pd.to_datetime(d.mes)
        x = f.dt.year + (f.dt.month - 1) / 12
        y = 100 * d.Y_tilde_media / tuc.loc[s, "energia_media_todos"]
        pts = " ".join(f"({a:.4f},{b:.2f})" for a, b in zip(x, y))
        g += [f"\\nextgroupplot[title={{{s}}}]",
              "\\draw[gray, line width=0.4pt] (axis cs:2011,0) -- (axis cs:2022,0);",
              f"\\addplot[black, line width=0.4pt, no marks] coordinates {{{pts}}};"]
    g += ["\\end{groupplot}", "\\end{tikzpicture}"]
    archivos["fig_residuals.tex"] = "\n".join(g) + "\n"

    # ------------------------------------------------ escritura
    assert len(archivos) == 17
    for n, c in archivos.items():
        (out / n).write_text(c, encoding="utf-8")
    fuentes = {
        "tab_main_rates.tex": "wp6_metodos/tabla_unidad_comun.csv, wp7_clasificacion/clasificacion_unidad_comun.csv, wp6_metodos/mismos_anos_resumen.csv, wp6_metodos/epoca_ano/epoca_ano.csv",
        "tab_reconciliation.tex": "wp1_auditoria/especificaciones/reconciliacion.csv, wp7_clasificacion/clasificacion_unidad_comun.csv",
        "tab_estimators.tex": "wp2_robustez/estimadores.csv (revisada, A_RF_RF; convertido con anos y dbar de clasificacion_unidad_comun.csv)",
        "tab_nuisance.tex": "wp7_clasificacion/clasificacion_unidad_comun.csv, wp2_robustez/diagnostico_tiempo.csv, wp2_robustez/estimadores.csv",
        "tab_intervals.tex": "wp3_incertidumbre/resumen.csv (convertido a unidad inicial)",
        "tab_simulation.tex": "wp4_simulacion/unidad_comun/resumen_estimadores_unidad_comun.csv, contrafactual/resumen_contrafactual.csv, yoy/resumen_yoy.csv",
        "tab_coverage.tex": "wp4_simulacion/corridas/resumen_intervalos.csv",
        "tab_season_sim.tex": "wp4_simulacion/epoca_ano/resumen_epoca_ano.csv",
        "tab_rdtools.tex": "wp6_metodos/tabla_unidad_comun.csv, wp6_metodos/rdtools_intervalos/intervalos.csv, wp6_metodos/mismos_anos_resumen.csv",
        "tab_injection.tex": "wp6_metodos/rdtools_inyeccion/inyeccion.csv",
        "tab_periods.tex": "wp5_referencia_satelite/periodos/tasas_periodos.csv",
        "tab_range.tex": "wp6_metodos/epoca_ano/epoca_ano_resumen.csv",
        "tab_classification.tex": "wp7_clasificacion/clasificacion_unidad_comun.csv",
        "tab_yoy.tex": "comparacion_interanual/resumen_por_sistema.csv, wp7_clasificacion/clasificacion_unidad_comun.csv",
        "tab_sensor.tex": "wp5_referencia_satelite/sensor_mediodia_anual.csv (DS3 para Alice Springs, DS17 para Yulara)",
        "fig_rates.tex": "los mismos datos que tab_main_rates.tex (3 decimales)",
        "fig_residuals.tex": "wp5_diagnostico/series_mensuales.csv, wp6_metodos/tabla_unidad_comun.csv (energia_media_todos)",
    }
    L = ["# Tablas y figuras del manuscrito revisado", "",
         "Generado por `scripts/wp8_tablas_manuscrito.py` (sin argumentos obligatorios). Todas las rutas son relativas a `revision_igpl/resultados/`.", "",
         "## Fuentes", ""]
    L += [f"- `{n}`: {fuentes[n]}" for n in archivos]
    L += ["", "## Comprobaciones", "", "| Tabla | Comprobacion | Valor | Esperado | Resultado |", "|---|---|---|---|---|"]
    L += [f"| {a} | {b} | {c} | {d} | {e} |" for a, b, c, d, e in COMPROBACIONES]
    L += ["", f"Total: {len(COMPROBACIONES)} comprobaciones, "
          f"{sum(1 for c in COMPROBACIONES if c[4] != 'pasa')} fallos.", ""]
    (out / "LEEME.md").write_text("\n".join(L), encoding="utf-8")
    print(f"{len(archivos)} archivos y LEEME escritos en {out}; {len(COMPROBACIONES)} comprobaciones pasan.")


if __name__ == "__main__":
    sys.exit(main())

