# Avance de validación — 23/12/2026

Se han ejecutado pruebas adicionales sobre el código del repositorio. Son pruebas sintéticas de implementación, no una nueva estimación de las 21 plantas. Los CSV crudos no están accesibles en esta sesión.

## Resultados obtenidos

| Prueba | Resultado | Qué permite concluir |
|---|---|---|
| Custom DML frente a DoubleML 0.11.1 | Coincidencia en 6 configuraciones; máxima diferencia absoluta en theta 1,22 × 10⁻¹⁵; en SE 3,12 × 10⁻¹⁷ | La implementación del score y el cross-fitting coincide con la referencia en estos casos. No valida inferencia temporal. |
| Contrafactual, planta sin deriva | Método existente: 0,14330 %/año; referencia fija candidata: 0,00000 %/año | Se reproduce una tendencia artificial por cambiar la distribución meteorológica de referencia, y se elimina en este control. |
| Contrafactual, pérdida impuesta del 1 %/año | Método existente: 1,12921 %/año; referencia fija candidata: 1,00000 %/año | El candidato recupera la tasa en este escenario deliberadamente simple y sin ruido. No demuestra ese rendimiento con datos reales. |
| Cobertura diaria | Conserva día completo y parada con cero medido; excluye hueco del 50 % de las horas diurnas; ausencia completa sigue siendo NaN; rechaza duplicados | El candidato distingue falta de datos y cero observado en cinco controles básicos. |

## Detalles reproducibles

**DML.** Panel sintético de 2.190 días, tres covariables, asociación entre irradiancia y tiempo y una componente no lineal en energía. RF/RF y Ridge/Ridge, cada uno con cinco bloques cronológicos, años completos y años completos con separación de 30 días. Se reutilizan las mismas particiones e hiperparámetros del código inspeccionado y se comparan theta, error estándar y predicciones nuisance fuera de muestra. Máxima discrepancia de predicción de energía: 3,55 × 10⁻¹⁴. La coincidencia de SE reproduce el estimador sin autocorrelación, no acredita su cobertura.

**Contrafactual.** Once años, 300 días por año, dos niveles meteorológicos con soporte común y frecuencias cambiantes; se prueban tasas verdaderas de 0 y 1 %/año. El candidato reserva el 20 % de cada año como referencia meteorológica, no usa sus respuestas para entrenar y evalúa todos los modelos sobre esa misma referencia de 660 observaciones, ponderando por igual los años. Entrena RF de 300 árboles con semilla 42. Esta elección reduce los datos de entrenamiento; hay que estudiar esa pérdida de eficiencia, los pesos y el soporte conjunto antes de adoptarla en las plantas. La comprobación de rangos marginales no garantiza soporte conjunto.

**Cobertura.** Calendario explícito de cinco minutos, zona Australia/Darwin. Energía registrada sin imputación ni extrapolación por la fracción de cobertura. Datos meteorológicos agregados con independencia de la potencia. Por defecto, cobertura mínima del 90 % tanto diaria como diurna y meteorológica; la función permite estudiar 80/90/95/100 %. Los ceros medidos no se eliminan por falta de producción. La potencia negativa no se corrige silenciosamente: el tratamiento de pequeñas importaciones nocturnas requiere una tolerancia explícita. Duplicados y marcas fuera de rejilla detienen la ejecución para resolverlos. Los umbrales son candidatos que deben contrastarse sobre los CSV.

## Qué está preparado para la ejecución real

`validation_additional.py` contiene las funciones candidatas y los controles. Con `--data-dir` comprueba primero los 21 nombres esperados y escribe inventario; si falta alguno, se detiene sin producir resultados reales. Si están, genera paneles y auditorías para los cuatro umbrales. Esta opción NO recalcula todavía RdTools, inferencia ni la clasificación. La salida debe ser una carpeta nueva: el script escribe nombres fijos y puede sobrescribir resultados si se reutiliza el destino.

Fuente inspeccionada: commit 64ad05fbb4cac8e84a75a1e2a41f060103448dc7 de la rama review-jose. Entorno de comprobación: Python 3.12; NumPy 2.3.5; pandas 2.2.3; scikit-learn 1.8.0; DoubleML 0.11.1; statsmodels 0.14.6. No es el entorno completo del manuscrito; deben repetirse los controles en ese entorno para el cierre.

Documentación de referencia: https://docs.doubleml.org/stable/guide/models.html y https://docs.doubleml.org/stable/guide/resampling.html.

## Datos que faltan para continuar

La ubicación comunicada es `C:\Users\Josem\OneDrive - UNIVERSIDAD DE SEVILLA\Proyectos\2026-11 - SOCO 25 Extensión`. Este entorno Linux no tiene montada esa carpeta ni dispone de una conexión a ese Windows. El README del repositorio confirma que los datos y resultados intermedios se conservan localmente; `.gitignore` excluye `/data_australia/**/*.csv` y los resultados de la revisión. Los tres ZIP adjuntos no contienen CSV ni paneles Parquet.

Se necesita un enlace accesible a la carpeta de OneDrive o el contenido de `data_australia/dkasc`, `data_australia/dkasc_other` y `data_australia/yulara`. Si solo se dispone de los paneles diarios, se pueden avanzar CF y DML, pero no comprobar la cobertura de las lecturas originales ni rehacer la cadena de sensores de RdTools.

## Estado de pendientes

- **P01:** candidato implementado y controles básicos superados; falta evaluar y seleccionar la política sobre datos reales.
- **P02:** defecto reproducido y candidato de referencia común validado en dos controles; faltan sensibilidad, ruido, soporte y ejecución sobre las 21 plantas.
- **P06:** contraste de implementación superado en seis casos sintéticos; falta repetirlo sobre paneles reales y cerrar la reproducción completa.
- **P03, P04 y P05:** permanecen abiertos; no se ha ejecutado un benchmark real nuevo ni calibrado IC ni recalculado clasificación.

Estas comprobaciones son posteriores a la pasada editorial marcada. Las cifras de las plantas y los PDF de esa pasada no se han cambiado con estos resultados sintéticos. El resultado de DoubleML puede incorporarse a R2.19 como comprobación parcial, identificando explícitamente su alcance sintético.

Integración posterior: las comprobaciones se incorporan al Apéndice H y a las respuestas R1.1/R1.6/R2.7/R2.8/R2.17/R2.18/R2.19; se mantienen pendientes y no se cambian tasas de plantas. La copia Windows comunicada más recientemente es C:\Users\Josem\Desktop\datasets y tampoco es accesible desde esta sesión.
