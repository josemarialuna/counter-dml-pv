# Registro de cambios del manuscrito (WP8-A)

Cambios sobre `main.tex` y `sample.bib` respecto a `../enviado/`. Las cifras proceden de `double_ml/dml_results.csv` (en adelante, el CSV de resultados), salvo indicación.

| Observación | Sección o tabla | Texto anterior | Texto nuevo | Origen |
|---|---|---|---|---|
| R2.15 | Tabla 2 (`tab:retained-sample`), fila Total, columna «Mean drift» | 5.439 | 5.769 | Media de `plr_pct` de los 21 sistemas del CSV de resultados (5,7685) |
| R2.16 | Tabla 6 (`tab:nuisance`), fila DS8, columna Var(D~) | 0.155 | 0.085 | CSV de resultados, fila DS8, columna `var_d_tilde` (0,0845) |
| R2.16 | Tabla 6 (`tab:nuisance`), fila DS9, columna Var(D~) | 0.184 | 0.181 | CSV de resultados, fila DS9, columna `var_d_tilde` (0,1815) |
| R2.22 | §5.2 «Interpretive grouping», tercera categoría | «DS7, DS8, DS10, DS11, and DS15--DS21 show large apparent losses» | «DS7, DS8, DS10, DS11, DS15--DS16, and DS18--DS21 show large apparent losses» | Tabla de categorías (`tab:categories`) y tabla base: DS17 tiene tasa −2,600 (CSV de resultados, fila DS17, `plr_pct`). Es el único lugar con ese rango; resumen, discusión, conclusiones, textos alternativos y pies de figura no lo usan. Los 10 sistemas del grupo de alarmas coinciden con `tab:categories`. |
| R2.24 | Introducción, párrafo de organización | No mencionaba la sección Data | Se añade «Section~\ref{sec:data} describes the data and the quality-control procedure.» entre las secciones de trabajos relacionados y metodología | Etiqueta `sec:data` ya existente |
| R2.24 | Bibliografía, `meyers2019scsf` | Sin identificador visible en la referencia compilada | `howpublished = {arXiv preprint arXiv:1907.08279}` y `url = {https://arxiv.org/abs/1907.08279}` | Campo `eprint` ya presente en el `.bib` |
| R2.24 | Bibliografía, `rdtools` | Sin versión | `note = {Version 3.1.1. ...}` | Versión indicada en el encargo |
| R2.24 | Bibliografía, `sanchez2025counterfactual` | Solo título de las actas y año | Se añaden `pages = {171--181}`, `publisher = {Springer}` y `doi = {10.1007/978-3-032-19763-4_16}` | `revision_igpl/trazabilidad/ANALISIS_SOCO_IGPL.md`, línea 19 (páginas y enlace a la ficha de Springer, de cuya URL sale el DOI). Los PDF locales no traen datos editoriales. Quedan sin completar: título de las actas, serie, volumen, lugar de edición. |

# Reescritura del 22 de diciembre de 2026

La tabla anterior recoge las erratas corregidas el 17 de diciembre sobre el texto enviado. El 22 de diciembre el manuscrito se reescribió entero con la orientación decidida ese día. El texto de antes de la reescritura está en `main_antes_reescritura_2026-12-22.tex` y `sample_antes_reescritura_2026-12-22.bib`. La carpeta `../enviado/` no se ha tocado.

## Archivos

| Archivo | Contenido |
|---|---|
| `main.tex` | Preámbulo, título de trabajo, resumen, agradecimientos, disponibilidad de datos y código, y los `\input` de las secciones |
| `secciones/sec_intro_related.tex` | §1 Introducción y §2 Trabajos relacionados (con el apartado nuevo 2.2 de métodos de regresión) |
| `secciones/sec_data_methods.tex` | §3 Datos y §4 Metodología |
| `secciones/sec_results.tex` | §5 Resultados (diez apartados) |
| `secciones/sec_discussion.tex` | §6 Discusión y §7 Conclusiones |
| `secciones/sec_appendix.tex` | Apéndices A a G |
| `tablas/` | 15 tablas y 2 figuras generadas por `scripts/wp8_tablas_manuscrito.py`, con su `LEEME.md` |
| `sample.bib` | 27 referencias: las 18 del envío menos una no citada, más diez nuevas |
| `response_to_reviewers.tex` | Carta de respuesta: resumen de cambios, 6 respuestas al revisor 1 y 24 al revisor 2 |
| `main.pdf`, `response_to_reviewers.pdf` | Compilados el 22 de diciembre: 32 y 10 páginas, sin avisos |

## Cambios de fondo respecto al envío

| Qué | Envío | Revisión | Observaciones |
|---|---|---|---|
| Objeto del artículo | DML | Esquema de ajuste por meteorología con tres estimadores; la regresión basta | R2.1 |
| Título | «Counterfactual and Double Machine Learning for…» | Título de trabajo nuevo, marcado en rojo | R2.1 |
| Preparación de datos | Códigos de error promediados; meteorología solo sobre filas con potencia válida | Filtro de rango por lectura; meteorología sobre todas las filas del día | R2.2, R1.5, R2.12 |
| Unidad de la tasa | Respecto a la energía media | Respecto al nivel inicial; la unidad enviada se conserva en la tabla 12 | R2.5, R2.20 |
| Cifras por sistema | Una | Dos: todos los días y días de producción completa | R1.1, R1.4 |
| Intervalos | Nominales | Nominal, HAC, remuestreo por bloques y jackknife por años, con su cobertura en la simulación | R1.2, R2.6 |
| Validación | Coincidencia de rangos con el congreso | Simulación (3.200 series) y pérdidas impuestas a series reales | R2.7 |
| Comparadores | YoY sobre energía anual sin definir | RdTools 3.1.1 completo; contrafactual en los 21 sistemas; el YoY enviado queda en el apéndice G | R1.3, R2.8, R2.9, R2.10 |
| Clasificación | Grupos interpretativos | Dos ejes con reglas fijadas de antemano | R2.13 |
| Metadatos | Tabla 7 del apéndice | Tabla 1 en el cuerpo, con siete filas corregidas (apéndice B) | R2.11, R2.15 |
| Tablas y figuras | Escritas a mano | Generadas por script desde los CSV de resultados, con 236 comprobaciones | R2.16 |
| Figura 1 | Repetía la tabla 3 | Tres estimadores con el intervalo HAC | R2.21 |
| Figura 2 | Diagrama del método | Residuos mensuales de cuatro sistemas | R2.5, R2.21 |
| Textos alternativos de las figuras | En los pies | Eliminados | R2.21 |

## Lo que desaparece del envío

- La tabla 2 con la media de las 21 tasas (el error 5,439 por 5,769 se reconoce en la carta).
- La tabla 6 de diagnósticos, sustituida por la tabla 13 (las varianzas de DS8 y DS9 se reconocen en la carta).
- La agrupación interpretativa del apartado 5.2 y la etiqueta «stable».
- El diagrama del método.

## Puntos marcados en rojo (`\pending`)

- `main.tex`: el título nuevo y la URL del repositorio del código.
- `response_to_reviewers.tex`: el título nuevo, la decisión sobre el repositorio (resumen y R1.6) y los datos de las actas de SOCO 2025 que faltan (R2.24).

## Cómo compilar

En esta máquina, sin dejar que MiKTeX instale paquetes: `pdflatex -interaction=nonstopmode -halt-on-error --disable-installer main.tex`, `bibtex --disable-installer main`, y `pdflatex` dos veces más. Para regenerar las tablas: `.venv\Scripts\python.exe scripts\wp8_tablas_manuscrito.py` desde la raíz del repositorio.
