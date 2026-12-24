# Comprobaciones con los 21 CSV originales — 24/12/2026

Este paquete documenta una nueva pasada computacional, posterior a la revisión editorial del 23/12. No sustituye silenciosamente las tablas anteriores del artículo. Las nuevas tablas y figuras se identifican en el Apéndice I. No se han recalculado los intervalos ni calibrado la inferencia del nuevo panel.

## Procedencia y alcance

- 21 CSV facilitados por los autores mediante su carpeta OneDrive; los originales no se modifican.
- Archivo, bytes, SHA-256, filas en la ventana, extremos temporales, duplicados, lecturas fuera de rejilla y potencias negativas: `real-validation-summary-24/raw_input_manifest.json`.
- Ventana objetivo: 2011–2021. Yulara empieza en 2016; no se inventan años anteriores.
- Código base: `jossanlop/counter-dml-pv`, commit `64ad05fbb4cac8e84a75a1e2a41f060103448dc7`. La copia de los módulos usados está en `repo/src`.
- No se añaden ni descargan registros operativos de mantenimiento, calibración o curtailment.

## Tres análisis distintos

1. `run_real_panels.py`: reconstruye el panel revisado anterior, contrasta RF/RF con DoubleML y prueba el PRIMER filtro candidato. Este filtro cuenta solo potencia no negativa como cobertura y se descarta como criterio general: penaliza lecturas nocturnas registradas y deja Yulara sin años suficientes. Sus resultados se conservan para auditoría; no se recomiendan como nuevos resultados principales.
2. `telemetry_validation.py` + `run_telemetry_panels.py`: distinguen telemetría (potencia finita, también negativa) de calidad diurna (potencia finita no negativa con GHI>50 W/m²). Comparan umbrales de 80/90/95%, con meteorología >=90% y >=200 días/año. El umbral 100% se audita solo en recuentos. Se conserva la suma de potencia no negativa del artículo; faltantes no se imputan y negativos no se convierten en observaciones cero. Es una sensibilidad conjunta a cobertura y calidad diurna, NO una selección puramente de telemetría ni una estimación de energía neta. Los ceros medidos no se descartan por ser cero. Los días incompletos aceptados siguen siendo sumas parciales.
3. `check_cf_reference_real.py`: seis sistemas representativos (DS1, DS3, DS7, DS10, DS17, DS21), tres semillas (42,73,2026). Para cada semilla usa exactamente los mismos modelos anuales y el mismo conjunto reservado; compara referencia común frente a excluir el año propio. Aísla así la elección de referencia del cambio de entrenamiento. Las tres semillas son sensibilidad exploratoria, no un intervalo de confianza.

En cada panel las tasas DML y OLS son -100*theta/(span*E0), con E0=media(Y)-theta*media(D). La variable D es el año normalizado; no se cambia a fecha continua. La referencia CF común reserva 20% por año y da igual peso total a cada año, con bosques de 300 árboles. Se informa de puntos fuera de los rangos marginales anuales; esto no garantiza soporte conjunto.

Los bosques DML conservan 200 árboles y semilla 42. Se fija `n_jobs=1` dentro de cada bosque para evitar paralelismo anidado. Los sistemas se ejecutan en paralelo. Diferencias pequeñas respecto de exportaciones CSV anteriores pueden deberse a redondeo de datos y detalles de cálculo de árboles; la comparación con DoubleML usa exactamente el mismo panel y particiones.

## Ejecución

Python 3.12; instalar `requirements_real_validation.txt` en un entorno aislado. Ejecutar desde la raíz de este paquete (se conserva su estructura):

```bash
python telemetry_validation.py
python run_real_panels.py --data-dir /ruta/data_australia --out real-all-2026-12-24 --wait-seconds 0
python run_telemetry_panels.py --data-dir /ruta/data_australia --out telemetry-all-2026-12-24 --wait-seconds 0
python check_cf_reference_real.py
python check_matched_coverage_years.py
python summarize_real_validation.py
```

`data_australia` debe contener `dkasc`, `dkasc_other` y `yulara`, con los nombres del manifiesto. El primer programa mantiene los resultados previos y omite sistemas con `complete.json`; usar una carpeta de salida nueva para una ejecución desde cero. El segundo también puede continuar paneles terminados. Se requieren los CSV externos: el paquete no duplica los ~5 GB originales.

Si se descargan únicamente los scripts desde Overleaf, hace falta además el código base: clonar el repositorio en `repo` y fijarlo al commit indicado. El paquete completo adjunto a la revisión ya incluye `repo/src`.

`check_matched_coverage_years.py` vuelve a ajustar las variantes sobre la intersección de años cuando los filtros retienen años distintos. Iguala años, no días; no es el benchmark emparejado con RdTools.

## Entregables y límites

- Resúmenes: sensibilidad por sistema y umbral, recuentos, equivalencia DoubleML y formas temporales.
- Resultados por sistema: paneles, auditorías de cada día, predicciones fuera de muestra, tasas y referencias CF.
- Figura: trayectorias mensuales de residuos; misma escala por sistema para las dos selecciones, huecos no conectados.
- Comprobaciones sintéticas del filtro nuevo: lecturas negativas nocturnas observadas, ceros retenidos, huecos diurnos excluidos y energía totalmente ausente conservada como ausente.
- Las particiones y modelos de DoubleML se suministran idénticos al estimador propio; se contrasta el coeficiente, el error estándar nominal y ambas predicciones auxiliares. Esto no valida causalidad, exactitud de la deriva ni cobertura HAC/bootstrap.
- No se selecciona un umbral porque acerque una tasa a la literatura. El cambio de años se informa; las diferencias pueden deberse tanto a selección de días como a ventana.
- Este archivo documenta la pasada inicial del Apéndice I. El cierre posterior y sus decisiones están en README_CIERRE_2026-12-24.md y PENDIENTES_REVISION.md: comparación diaria exacta RdTools y evaluación OLS ejecutadas; infracobertura reconocida; queda pendiente la publicación del paquete adicional.

## Particularidad de DS20

La rejilla original contiene 300 filas auxiliares a las 00:00:01: solo lluvia (295 ceros y cinco valores positivos), sin potencia, irradiancia ni temperatura. El primer filtro las rechazó. El filtro final las separa de la rejilla sin contarlas como intervalos de cobertura, pero conserva sus valores de lluvia en la media diaria. Guarda el recuento en `excluded_auxiliary_rows` y rechaza cualquier otra medición fuera de rejilla. No redondea tiempos ni genera observaciones. La batería de comprobaciones verifica ambas conductas. La auditoría original mantiene las 300 filas detectadas.
