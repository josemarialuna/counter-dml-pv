# Plan de mejora del manuscrito y la respuesta a revisores

**Fecha: 23 de diciembre de 2026. Entrega editorial: 10 de enero de 2027.**

## Punto de partida

La base de trabajo será el proyecto de [Overleaf](https://www.overleaf.com/project/6a14513dae39e9477cf6c7e8), completado con los archivos de `revision.zip`. Los PDF y los dos archivos principales del ZIP coinciden con la versión revisada que ya se había auditado. La nueva aportación son las secciones, tablas, figuras y bibliografía editables.

El proyecto contenía `main_original.tex` y una carga parcial de la revisión. Faltaban las carpetas esperadas por los comandos de inclusión. Se han cargado las cinco secciones y los 18 archivos de tablas/figuras/documentación, además del resto de los archivos del ZIP. Se ha comprobado en Overleaf la compilación del manuscrito (32 páginas) y de la carta (10 páginas), sin errores y con un aviso tipográfico `Command \\showhyphens has changed`. La copia original `main_original.tex` se conserva.

Esta fase monta la base de trabajo y planifica las mejoras. **No se han corregido todavía las afirmaciones científicas ni recalculado resultados.** El ZIP no contiene los datos originales ni los CSV de resultados. La fuente de las tablas está identificada en `tablas/LEEME.md`, pero disponer del TEX generado no permite repetir el análisis.

## Recomendación

Hacer una revisión focalizada: mejorar ya la claridad y la precisión, y completar un pequeño conjunto de análisis que cierre las objeciones decisivas. La contribución debe apoyarse en una comparación transparente de tendencias meteorológicamente ajustadas y sus límites, sin depender de que DML sea superior ni de que una pendiente mida energía perdida acumulada.

No se puede estimar una probabilidad de aceptación fiable. Sí se puede valorar qué problemas elimina cada vía:

| Vía | Trabajo | Mejoría esperable | Límite |
|---|---|---|---|
| A. Corrección editorial | Reescribir respuestas, notación, alcance, referencias y coherencia. | Alta en claridad y rigor de las afirmaciones. | Deja abiertos problemas de datos, contrafactual e incertidumbre. No basta para cerrar la revisión. |
| **B. Revisión focalizada, recomendada** | A más corrección de cobertura, referencia común CF, comparación emparejada y validación de la especificación defendida. | La mayor mejora científica con un alcance controlado y aprovechando el trabajo existente. | Requiere datos y regenerar resultados afectados. |
| C. Ampliación metodológica | Añadir un modelo nuevo de cambios de régimen, medición de déficit energético o reconstrucción física más completa. | Podría ampliar la contribución. | Aumenta el alcance, las hipótesis y la validación. No la propongo como requisito para esta revisión. |

## Fase 1. Fijar objetivo y mensaje

**Archivos:** `main.tex`, `secciones/sec_intro_related.tex`, `secciones/sec_data_methods.tex` y `secciones/sec_discussion.tex`.

1. Definir la salida como una pendiente de producción ajustada a meteorología durante una ventana concreta, con su convención de signo y normalización.
2. Separar esa pendiente de degradación física, déficit acumulado en kWh y disponibilidad. La diferencia entre dos muestras filtradas será una sensibilidad, no una descomposición causal.
3. Presentar CF, DML y regresión como métodos comparados. No afirmar que siempre estiman la misma cantidad sin establecer supuestos, muestras y pesos comunes.
4. Reescribir la introducción alrededor del problema y los resultados. Trasladar a la carta el relato de lo que pidieron los revisores y de cómo cambió el envío.
5. Reducir las contribuciones a tres: comparación, validación y diagnóstico. No sostener la novedad en ser el primer uso de una regresión diaria sin una búsqueda que lo respalde.
6. Describir la proximidad empírica entre DML y regresión dentro de las configuraciones estudiadas. No convertirla en equivalencia general ni en prueba de que los modelos flexibles nunca son necesarios.

**Criterio de cierre:** resumen, introducción y conclusiones describen el mismo objetivo y no prometen identificación física o causal que los datos no permiten.

## Fase 2. Reescribir las respuestas más débiles

Cada respuesta seguirá una estructura breve: **qué preocupación aceptamos, qué cambio concreto hicimos, qué evidencia aporta y dónde está**. Si queda una limitación relevante, se dirá expresamente. No se anunciarán como hechos cálculos todavía pendientes.

| Comentarios | Problema de la respuesta actual | Mejora prevista | Dependencia |
|---|---|---|---|
| R1.1, R2.17 | Confunde energía no medida con energía no producida y atribuye diferencias a disponibilidad. | Separar cobertura y producción; explicar selección, faltantes y limitaciones de atribución. | Redacción y recálculo. |
| R1.2, R2.6 | Añadir HAC se presenta como respuesta suficiente, pese a su cobertura baja. | Informar la cobertura del intervalo finalmente utilizado y sus consecuencias para clasificación e inferencia. | Validación de la especificación final. |
| R1.3, R2.10 | Afirma muestras comunes y recuperación íntegra de pérdidas. | Precisar muestra, filtros y objetivo de cada método; presentar resultados comparables sin confundir pendiente y energía acumulada. | Rehacer comparación emparejada. |
| R1.4, R2.5 | Excluye degradación de forma absoluta y promete una cota del 100 %. | Distinguir episodios observados y causas documentadas; retirar la cota falsa; explicar cambios abruptos y dependencia de la ventana. | Principalmente redacción; actualizar cifras si cambia la muestra. |
| R1.5, R2.2, R2.3 | Hay evidencia útil de los errores, pero algunas conclusiones son demasiado categóricas. | Mostrar el efecto antes/después y distinguir corrección de datos de robustez del método. | Conservar y reconciliar la evidencia existente. |
| R1.6, R2.19 | Quedan marcadores y faltan detalles exactos de implementación. | Configuración, semillas, versiones, comandos y versión citable del código. | Verificar repositorio y disponibilidad real. |
| R2.1 | Reduce demasiado el papel de la ortogonalización a compensar los pliegues. | Separar la explicación teórica de DML, el ejemplo de pliegues cronológicos y el resultado empírico frente a regresión. | Corrección conceptual y comprobación con el código. |
| R2.4 | «Se mantiene porque no es un error» no justifica bien los pliegues. | Empezar por la comparación con años completos y separación temporal; distinguir esa sensibilidad del sesgo estacional. | Evidencia ya disponible, sujeta a la muestra final. |
| R2.7 | Presenta la simulación como recuperación completa de pérdidas. | Definir la verdad de referencia y distinguir estimación de tendencia, detección de episodios y déficit energético. | Revisión de simulación y escenarios. |
| R2.8, R2.18 | El contrafactual cambia de meteorología de referencia entre modelos anuales. | Describir referencia común y pesos; conservar la reproducción del congreso como comparación histórica. | Corrección y nueva ejecución de CF. |
| R2.9 | La explicación de YoY es útil, pero debe mantenerse ligada a su objetivo. | Explicar cambios de signo con muestras y unidades claras; distinguir YoY ingenuo del flujo RdTools. | Comprobar coherencia tras recálculo. |
| R2.11, R2.12, R2.14 | Hay afirmaciones excesivas sobre trackers, R² negativo y deriva del sensor. | Corregir metadatos/fechas y cuentas; separar evidencia, explicación compatible e hipótesis no confirmada. | Redacción y contraste documental dirigido. |
| R2.13 | La etiqueta de fiabilidad mezcla ajuste, significación y forma de la tendencia. | Separar calidad, evidencia y magnitud; considerar el modelo de dos segmentos y la mala cobertura. | Revisar regla y regenerar clasificación. |
| R2.15, R2.16 | Erratas ya atendidas, con cuentas nuevas que deben reconciliarse. | Respuestas breves y exactas; comprobar todas las listas de sistemas y cifras. | Comprobación final. |
| R2.20 | «No pudimos justificar» la normalización media es demasiado absoluto. | Explicar qué referencia hace interpretable cada escala; no presentar el cambio como una garantía física. | Redacción matemática. |
| R2.21, R2.22 | Cambios razonablemente resueltos. | Conservar y verificar referencias y pies tras la maquetación definitiva. | Comprobación final. |
| R2.23, R2.24 | Novedad y bibliografía aún necesitan precisión. | Comparación específica con métodos de regresión; verificar entradas y retirar promesas bibliográficas incumplidas. | Comprobación dirigida de fuentes primarias. |

**Criterio de cierre:** las 30 respuestas tienen respaldo identificable en la versión final. Ninguna dice simplemente «Done» si persiste una limitación que afecta a la objeción.

## Fase 3. Análisis mínimos que sí pueden cambiar las conclusiones

Antes de ejecutar, registrar las decisiones y guardar la versión anterior como referencia. Las decisiones tomadas ahora deben identificarse como revisión posterior, sin presentarlas retrospectivamente como preespecificadas.

### 3.1 Cobertura de medición

Separar días suficientemente observados de días con producción alta. Conservar ceros medidos de forma fiable. Documentar cuántos días y años quedan por instalación y repetir tasas y comparaciones afectadas. Una sensibilidad a umbrales de cobertura debe mostrar si la selección cambia materialmente los resultados.

### 3.2 Referencia común del contrafactual

Evaluar todos los modelos anuales sobre la misma distribución meteorológica y los mismos pesos, evitando favorecer evaluaciones dentro de muestra. Usar un caso de rendimiento constante y meteorología cambiante como comprobación del objetivo. Repetir las tablas y simulaciones que dependan del CF corregido.

### 3.3 Comparación justa con RdTools

Fijar primero años comunes y documentar días y filtros efectivos. Recalcular los métodos sobre esa base y separar las variantes que utilizan otras ventanas. Corregir la última columna de la tabla 7 y los años de DS10/DS12. No confundir las diferencias propias del estimando con diferencias por selección de muestra.

### 3.4 Inferencia y clasificación

Evaluar sesgo, RMSE, cobertura y falsas detecciones de la especificación que se recomiende, incluida regresión si se mantiene esa recomendación. Informar incertidumbre Monte Carlo. No elegir retardos únicamente para conseguir cobertura favorable. Si la calibración sigue siendo deficiente, presentar intervalos nominales y clasificación exploratoria, sin etiquetas que impliquen fiabilidad demostrada.

Añadir un contraste acotado de posición de las paradas: inicio, mitad y final, manteniendo el déficit energético comparable. Esto hace visible por qué una pendiente y la energía acumulada responden a preguntas distintas. No hace falta convertirlo en un nuevo método.

**Necesario para ejecutar esta fase:** datos originales o paneles e intermedios suficientes, configuración y resultados por observación. Los 21 sistemas comparten dos estaciones meteorológicas; el alcance de la generalización debe reflejarlo.

## Fase 4. Integración y entrega

1. Regenerar las tablas desde sus scripts cuando cambien resultados. Una corrección manual de un rótulo también debe trasladarse al generador para que no reaparezca.
2. Sincronizar las cifras de resumen, resultados, conclusiones y carta con una tabla de referencia única.
3. Resolver los marcadores de título y repositorio; verificar bibliografía, unidades, fechas de trackers y recuentos de alarmas.
4. Mantener el manuscrito legible: frases más cortas, menos repeticiones y detalles secundarios en apéndices. La carta puede ser más explícita sobre correcciones del envío anterior.
5. Compilar manuscrito y carta; comprobar referencias y el aspecto de figuras/tablas. Preparar una versión limpia y un registro de cambios verificable.
6. Generar el **PDF único** con carta y manuscrito que pide el editor. La carga actual en Overleaf es una base de trabajo, no una declaración de que ya está listo para envío.

## Reparto entre tres personas

| Persona | Responsabilidad principal | Revisión cruzada |
|---|---|---|
| 1. Datos y comparación | Cobertura, CF, RdTools, regeneración de resultados. | Comprueba cada cifra citada en la carta. |
| 2. Estadística | Objetivo, notación DML, simulación, incertidumbre y clasificación. | Valida muestras, pesos e interpretación de las comparaciones. |
| 3. Redacción y entrega | Introducción, resumen, discusión, carta, referencias y compilación. | Comprueba que cada objeción tiene respuesta y cambio visible. |

Orden de trabajo: acordar objetivo/muestra, adelantar correcciones textuales seguras, ejecutar los análisis mínimos y cerrar la carta con los resultados definitivos. No es necesario añadir muchas técnicas nuevas para mejorar sustancialmente esta revisión.
