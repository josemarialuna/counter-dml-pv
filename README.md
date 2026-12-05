# Revisión del manuscrito IGPL

Abre el [plan de trabajo del revisor 2](revision_igpl/revisores/PLAN_REVISOR_2.docx) y consulta el [registro de trazabilidad](revision_igpl/trazabilidad/ANALISIS_SOCO_IGPL.md) para localizar datos, código y resultados.

| Material | Ubicación |
| --- | --- |
| Versión enviada | [PDF del manuscrito IGPL](revision_igpl/manuscrito/SOCO_Special_Issue___Logic_Journal_of_the_IGPL.pdf) |
| Comentarios y plan | [Análisis del revisor 1](revision_igpl/revisores/ANALISIS_REVISOR_1.docx) · [Análisis del revisor 2](revision_igpl/revisores/ANALISIS_REVISOR_2.docx) · [Plan del revisor 2](revision_igpl/revisores/PLAN_REVISOR_2.docx) |
| Evidencia para la revisión | `revision_igpl/resultados/` · `revision_igpl/referencias/` |
| Análisis de IGPL | [Código recuperado de DML](double_ml/double_ML.py) · [Tablas y documentación de referencia](double_ml/) |
| Comparación adicional con RdTools | [Configuraciones](config/) · [Scripts](scripts/) · [Implementación](src/soco2025_rdatools/pipeline.py) · resultados históricos en `outputs/` |
| Material histórico | Artículo SOCO 2025, paquete de RdTools, figuras RF300 y 7z original en `archivo/` · repositorio histórico en `forecasting-solution/` |

Guarda las nuevas tablas y figuras en `revision_igpl/resultados/` y los borradores del manuscrito y de la carta en [manuscrito](revision_igpl/manuscrito/) y [revisores](revision_igpl/revisores/), respectivamente. Queda por incorporar los fuentes LaTeX/BibTeX de la versión enviada y los dictámenes originales si están disponibles.

## Preparar una copia clonada

Git guarda el código, la configuración, las tablas de referencia de DML y los documentos de trabajo de la revisión. Los datos crudos, las salidas generadas, la bibliografía y el material histórico se gestionan como archivos locales. El repositorio histórico de SOCO 2025 tiene su propio historial en `forecasting-solution/`.

Para ejecutar los análisis en otra máquina, recupera los 21 CSV del archivo original `SOCO 2026 - Double ML.7z` y coloca sus carpetas `dkasc/`, `dkasc_other/` y `yulara/` dentro de `data_australia/`. Para consultar las corridas históricas o regenerar su paquete de transferencia, recupera también `outputs/` de la copia de trabajo. El informe de trazabilidad enlaza a estos materiales locales.

## Datos compartidos

Los 21 CSV tienen una copia de trabajo en [data_australia](data_australia/). Los cuatro sistemas del congreso están en `dkasc/`, los otros diez de Alice Springs en `dkasc_other/` y los siete de Yulara en `yulara/`. El [inventario recibido](data_australia/datasets.txt) registra las ventanas de trabajo. Cada configuración determina las series y los años de su ejecución.

## Ejecutar los análisis

Ejecuta los comandos de PowerShell desde la raíz. Para recrear el entorno, usa una instalación de Python 3.12.

```powershell
py -3.12 -m venv .venv
```

Instala las dependencias fijadas en el entorno del proyecto.

```powershell
& ".\.venv\Scripts\python.exe" -m pip install -r requirements.txt
```

El [script DML](double_ml/double_ML.py) usa las 21 series y escribe tablas, gráficas e informes en `revision_igpl/resultados/dml/`. Los resultados de referencia siguen en [double_ml](double_ml/).

```powershell
& ".\.venv\Scripts\python.exe" .\double_ml\double_ML.py
```

Para el estudio contrafactual y RdTools, elige una configuración y un directorio nuevo. La ventana de referencia de Alice Springs es 2011–2021.

| Configuración | Series y ventana |
| --- | --- |
| [datasets.json](config/datasets.json) | Cuatro sistemas originales, 2011–2021 |
| [data_australia_dkasc.json](config/data_australia_dkasc.json) | Nueve sistemas de Alice Springs, 2011–2021 |
| [data_australia_yulara.json](config/data_australia_yulara.json) | Siete sistemas de Yulara, 2017–2021 |
| [data_australia_yulara_2017_2022.json](config/data_australia_yulara_2017_2022.json) | Yulara, 2017–2022 |
| [data_australia_yulara_2017_2024.json](config/data_australia_yulara_2017_2024.json) | Yulara, ventana exploratoria 2017–2024 |

```powershell
& ".\.venv\Scripts\python.exe" .\scripts\run_comparison_pipeline.py --config .\config\data_australia_dkasc.json --output-dir .\revision_igpl\resultados\rdtools_dkasc
```

Cada corrida produce resúmenes de cobertura, predicciones contrafactuales diarias y anuales, resultados RdTools, tablas comparativas, figuras y metadatos. RdTools utiliza `Radiation_Global_Tilted` y recurre a `Pyranometer_1` cuando falta la primera columna. La configuración admite una potencia nominal conocida. El cálculo usa el percentil 99,5 de la potencia positiva por defecto, con coeficiente de temperatura de −0,0045 °C⁻¹ y modelo `open_rack_glass_polymer`.

El resumen conjunto lee las corridas históricas de RdTools y las tablas DML guardadas. El paquete de transferencia toma por defecto la corrida histórica de nueve sistemas. Usa `--input-dir` si quieres empaquetar una ejecución nueva. El manifiesto del paquete archivado conserva las rutas registradas cuando se generó.

```powershell
& ".\.venv\Scripts\python.exe" .\scripts\generate_rdtools_double_ml_summary.py --output .\revision_igpl\resultados\rdtools_double_ml_experiment_summary.csv
& ".\.venv\Scripts\python.exe" .\scripts\generate_rdtools_handoff.py
```
