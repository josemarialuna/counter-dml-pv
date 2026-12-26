# Estado de revisión — 26/12/2026

El manuscrito y la carta incorporan los cálculos nuevos. No se afirma que la infracobertura o la atribución física estén resueltas: se han evaluado y se han retirado las conclusiones que no sostienen.

| Punto | Decisión o resultado incorporado | Estado |
|---|---|---|
| P01 · Panel y huecos | Se fija el panel principal como energía no negativa **registrada**, no generación completa o energía neta. Los negativos finitos cuentan como telemetría. Se conservan ceros medidos, no se imputan huecos. Sensibilidad 80/90/95% y ventanas comunes en los siete Yulara. | Especificación cerrada; persiste la limitación física de los registros. |
| P02 · Contrafactual | El CF principal queda identificado como construcción histórica auditada, con artefacto de referencia; se retira su uso como validación independiente. Referencia fija en 21 sistemas y contraste de idénticos modelos en seis × tres semillas. | Alcance cerrado; no se presenta la variante como estimador validado universalmente. |
| P03 · RdTools | 42 comparaciones: 21 sistemas × dos selecciones con las mismas fechas diarias para RdTools, DML y OLS. Se muestran años, n y pares YoY; se mantienen explícitas las diferencias intradiarias y de denominador. | Ejecutado e integrado en Apéndice J. |
| P04 · Inferencia | 3.200 series × dos regresiones = 6.400 ajustes; sesgo, cobertura y anchura de HAC90/HAC365. Verificación numérica contra statsmodels y suma directa sobre calendario con huecos. | Evaluación completada: **no** se consigue calibración nominal. Se retiran inferencias y etiquetas de fiabilidad que la requieren. |
| P05 · Clasificación | Magnitud, ajuste, sensibilidad, intervalo nominal y forma temporal por separado. Sin pass/fail de fiabilidad. | Corregido. |
| P06 · Publicación | Código, paneles y resultados publicados en el fork josemarialuna/counter-dml-pv, commit 32188bcd8367a7c0e1fda517410a90fb5e7e6343. Enlace incorporado en manuscrito y respuestas. | Cerrado. |
| P07 · Editorial | Respuestas a los 30 comentarios; bibliografía contrastada con metadatos primarios; título original recuperado; alcance comparativo explícito; autoría y financiación existentes preservadas. | Compilado y revisado. |

## Qué ocurre en Yulara

Quitar 2020 no elimina el segundo episodio de DS15/DS16 a finales de 2021. Quitar ambos periodos reduce las pendientes, pero también cambia DS17 de ganancia a pérdida. La regresión reproduce la sensibilidad porque el problema incluye cambios operativos y de ventana, no solo el estimador. Muchos registros de esos periodos están presentes y muestran producción casi nula: no son huecos de telemetría. DS18 además tiene un hueco real en febrero–mayo de 2020.

No se elige el recorte que produzca una degradación «normal». Se presentan las pruebas de influencia y se limita la interpretación del resultado principal a diagnóstico descriptivo.

## Entrega

PDF conjunto actualizado: 9 páginas de respuestas y 38 de manuscrito (47 total). Sin notas P06 ni referencias sin resolver. Se mantienen los cambios azules y las limitaciones científicas descritas. No se ha realizado ningún envío editorial.

## Revisión adversarial final

Se han corregido contradicciones sobre DS18, los modelos temporales de plantas con meteorología compartida, la interpretación de simulaciones y las referencias de las respuestas. Se han retirado repeticiones y detalles de implementación del PDF; permanecen en el repositorio. Véase `Auditoria_revisor_2_2026-12-25.md`.

Permanecen riesgos científicos que podrían motivar otra major revision: infracobertura de los intervalos, ausencia de ventaja práctica demostrada de DML sobre OLS, atribución física no identificada y limitaciones del CF histórico. La compilación correcta y la coherencia editorial no equivalen a resolverlos.
## Pasada de estilo — 26/12/2026

Se han simplificado frases y eliminado explicaciones repetidas en ambos documentos, conservando resultados, ecuaciones, tablas, limitaciones y los 30 comentarios originales de los revisores. Las marcas azules y las referencias R1/R2 se conservan. Se retiraron las etiquetas internas `Style` de la versión para envío. Esta pasada no incorpora nuevos cálculos ni modifica el estado de los riesgos científicos anteriores.

## Archivo para envío

`Revision_IGPL_envio_2026-12-26.pdf`: 47 páginas, respuestas primero (9), manuscrito después (38). Sin etiquetas internas Style. Ambos documentos recompilados en Overleaf sin errores ni referencias sin resolver. No se ha realizado el envío editorial.
