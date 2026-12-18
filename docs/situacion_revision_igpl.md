# Situación de la revisión del artículo IGPL

Fecha: 18 de diciembre de 2026. Rama `revision-igpl`.

Artículo: *Counterfactual and Double Machine Learning for Weather-Adjusted Performance Drift in Photovoltaic Systems* (envío 7, *Logic Journal of the IGPL*), ampliación del trabajo de SOCO 2025.

Este documento resume dónde estamos, qué ha salido de los análisis y qué decisiones dependen de ti. El detalle completo, con todas las tablas, está en [plan_revision_igpl.qmd](plan_revision_igpl.qmd). Todas las tasas van en %/año con pérdida positiva.

## 1. Lo esencial

1. **Los análisis que piden los revisores están hechos, salvo la simulación, que está corriendo.** Falta escribir el manuscrito revisado y la carta de respuesta (oleada 4), que no he empezado.
2. **La versión enviada tenía dos errores de datos.** Uno lo señaló el revisor 2 (códigos de error de sensores en Yulara) y no cambia el estimador principal. El otro lo hemos encontrado nosotros: la meteorología diaria se promediaba solo sobre las filas con potencia válida. Este sí cambia tres tasas: DS8 pasa de 7,93 a 0,98, DS9 de 0,13 a 11,85 y DS21 de 12,41 a 7,44.
3. **Las diez alarmas no son degradación.** Las seis de Yulara son una parada simultánea de junio a noviembre de 2020. En Alice Springs, DS7 y DS10 son pérdidas reales de capacidad documentadas por el operador, y DS9 y DS11 son paradas.
4. **El revisor 2 tiene razón en su objeción central, a medias.** Una regresión lineal sencilla da casi la misma tasa que DML en estos datos. La residualización del tiempo sí hace algo concreto (corrige una inflación del 22 %), pero lo que mueve la tasa es el ajuste meteorológico, no el aprendizaje automático.
5. **Solo cinco sistemas (DS1–DS5) tienen una tasa fiable**, entre 0,75 y 1,87 %/año.
6. **Hay dos fuentes de sesgo de signo contrario en esas tasas moderadas**, cada una de 0,2–0,3 puntos:
   - el sensor de irradiancia de Alice Springs lee cada vez más alto (un 7 % en la década), lo que infla la pérdida;
   - la simulación muestra que DML se queda corto cuando la irradiancia tiene tendencia (resultado parcial, de hoy).
7. **El mensaje del artículo cambia de tono, no de tesis.** La tesis enviada (DML como capa de diagnóstico, no como estimador de degradación física) sale reforzada. Lo que cambia es que ahora lo demostramos, y que hay que reconocer limitaciones que el envío no veía.

Las decisiones que necesito de ti están en el apartado 7. Las tres que bloquean la redacción son: validar el cambio de mensaje con los coautores, decidir cómo se presenta la aportación de DML y decidir si se añade el análisis de estacionalidad que sugiere la simulación.

## 2. De dónde venimos

| | Revisor 1 | Revisor 2 |
| --- | --- | --- |
| Valoración | 1, aceptación débil | 0, dudoso |
| Observaciones | 6, generales | 24, concretas |
| Tono | Reconoce el interés y la cautela de los autores | Bien escrito y cauto, pero con carencias importantes en la justificación de DML, la validación y los resultados anómalos |

El resultado depende sobre todo del revisor 2. Sus objeciones de fondo son cinco:

- La residualización del tiempo no parece aportar nada: el tiempo no se predice con la meteorología (R² negativo en 20 de 21 sistemas).
- Los resultados de Yulara en la tabla 5 parecen un error de cálculo (ceros exactos, −387,7 %/año).
- Los intervalos ignoran la autocorrelación y aun así se usan para clasificar.
- No hay validación con degradación conocida ni comparación con RdTools.
- La clasificación es incoherente y las derivas «moderadas» superan los valores típicos de degradación.

El texto literal está en [review_letter.md](../review_letter.md). El plan numera las observaciones como R1.1–R1.6 y R2.1–R2.24.

## 3. Cómo se ha trabajado

Me pediste responder a todo «más que satisfactoriamente» y a la vez ser congruentes con el primer envío. Eso se tradujo en reglas fijadas antes de ver resultados:

- **Tres especificaciones con nombre.**
  - *Enviada*: la que produjo el PDF. Está congelada y se reproduce (838 de 840 comparaciones con tolerancia 10⁻⁹; las dos restantes son diferencias numéricas de 10⁻⁸ en un error estándar).
  - *Filtrada*: la enviada más un filtro de rango físico sobre cada lectura de sensor.
  - *Revisada*: la filtrada con la meteorología diaria promediada sobre todas las filas del día. Es la principal desde tu decisión del 18 de diciembre.
- **Solo los errores cambian la especificación principal.** Todo lo demás (otros modelos, pliegues, covariables, escala temporal, denominador) es análisis de sensibilidad.
- **Parámetros fijados de antemano.** Umbrales, retardos, filtros y reglas de clasificación están escritos en el plan con la fecha en que se fijaron, para que ninguno se elija mirando la tasa que produce.
- **Los resultados negativos se publican.**
- **El código enviado no se toca.** `src/soco_pv/double_ml/pipeline.py` es la especificación enviada; el código nuevo está en `src/soco_pv/revision/` y lo importa.

Reparto del trabajo: las decisiones de método y la interpretación las hago en la sesión principal; la implementación ya especificada va a subagentes. Todo lo delegado lo he revisado antes de darlo por bueno, y en los resultados que entran en la documentación he recalculado por mi cuenta al menos un caso (paneles revisados de DS8, DS14 y DS21 desde los datos de cinco minutos; estimadores de DS4; errores HAC de DS3 y DS18 con statsmodels; tasas reajustadas de DS3 y DS10 en la tabla conjunta).

## 4. Estado de los paquetes de trabajo

| Paquete | Contenido | Estado |
| --- | --- | --- |
| WP0 | Reproducción de la versión enviada y base de ejecución | Terminado |
| WP1 | Auditoría de datos, especificación revisada, identidad de los sistemas | Terminado |
| WP2 | Aportación de DML (cuatro estimadores) y robustez | Terminado, salvo la comprobación con el paquete DoubleML (requiere instalarlo) |
| WP3 | Intervalos robustos | Terminado; falta su cobertura en simulación |
| WP4 | Validación con pérdida conocida | Inyección terminada. Simulación en curso: 6 de 16 combinaciones a las 16:00, fin previsto hacia las 17:30 |
| WP5 | Diagnóstico de alarmas, covariables adicionales, sensor de irradiancia | Terminado. Queda leer la página de avisos del operador anterior a mayo de 2020 |
| WP6 | Contrafactual y RdTools en los 21 sistemas, tabla conjunta | Terminado |
| WP7 | Clasificación en dos ejes | Terminado con las reglas actuales; pendiente tu decisión sobre el criterio de R² |
| WP8 | Manuscrito y carta | Hechas las erratas y tres referencias en `revision_igpl/manuscrito/revision/` (con las cifras enviadas) y la verificación bibliográfica. El resto, sin empezar |

El trabajo está en la rama `revision-igpl`, con un commit por bloque. Los resultados numéricos (`revision_igpl/resultados/`) no están en Git por decisión previa; se regeneran con los scripts `scripts/wp*.py`.

## 5. Qué hemos encontrado

### 5.1 Errores de datos en la versión enviada

**Códigos de error de sensores (lo señaló el revisor 2).** Los archivos de Yulara traen lecturas imposibles (irradiancia de más de 90.000 W/m², temperatura de menos de −1.000 millones de °C). Explican los ceros de RF/Ridge y el −387,7 %/año de Ridge/Ridge. Al pasarlas a ausentes, Ridge deja de fallar (DS17: de −387,7 a −2,3) y **ninguna tasa del estimador principal RF/RF cambia más de 0,07 puntos**. Las alarmas de Yulara no venían de ahí.

**Meteorología condicionada a la potencia (lo hemos encontrado nosotros).** El preprocesamiento calculaba la irradiancia y la temperatura medias del día solo con las filas de potencia no negativa. De noche unos inversores registran cero y otros un valor ligeramente negativo, así que la «irradiancia media» era unas veces de 24 horas y otras solo diurna, según el inversor y el año. En DS8 la irradiancia que veía el modelo pasaba de 247 W/m² en 2011 a 626 en 2019, cuando la real se mantuvo entre 241 y 290. La covariable codificaba el estado del inversor.

Efecto de corregirlo (especificación revisada):

| Sistema | Enviada | Revisada | Qué ocurría |
| --- | --- | --- | --- |
| DS8 | 7,93 | 0,98 | La alarma era un artefacto. La energía de 2019–2021 es similar a la de 2011 |
| DS9 | 0,13 | 11,85 | El sistema estuvo desconectado en 2014–2016 y 2020. La covariable codificaba el apagado y lo ocultaba |
| DS21 | 12,41 | 7,44 | El primer año registra ceros nocturnos y los siguientes no |
| Los otros 18 | | | Cambios inferiores a 0,8 puntos; en 17, inferiores a 0,25 |

Con el umbral de 5 %/año siguen siendo diez las alarmas, pero no las mismas: sale DS8 y entra DS9. La media de las 21 tasas apenas cambia (5,77 a 5,75).

Esto hay que contarlo en la carta sin rodeos. Juega a favor: el método contrafactual, que promedia la meteorología sobre todas las filas, ya daba 1,76 en DS8, 6,93 en DS9 y 7,59 en DS21. Los dos métodos discrepaban justo en esos tres sistemas y ahora coinciden.

**Erratas y metadatos.** Media de la tabla 2 (5,769 y no 5,439), varianzas de DS8 y DS9 en la tabla 6, rango de alarmas de §5.2 (DS17 no es alarma), y siete identidades erróneas en la tabla 7, confirmadas con las fichas del operador. DS17 es Desert Gardens, no Connellan Airport. DS7 y DS9 figuran como seguidores de dos ejes pero estuvieron fijos durante la ventana.

### 5.2 Las 21 tasas, con su fiabilidad

| Sistema | Etiqueta enviada | Enviada | Revisada | Intervalo robusto (HAC 365 días) | Solo días con producción completa | Fiabilidad | Condiciones que incumple |
| --- | --- | --- | --- | --- | --- | --- | --- |
| DS1 | estable | 1,74 | 1,87 | 1,59 a 2,16 | 1,90 | alta | |
| DS2 | estable | 0,94 | 0,90 | 0,56 a 1,25 | 0,92 | alta | |
| DS3 | estable | 0,79 | 0,75 | 0,54 a 0,95 | 0,76 | alta | |
| DS4 | estable | 1,65 | 1,61 | 1,27 a 1,95 | 1,60 | alta | |
| DS5 | moderada | 0,91 | 0,90 | 0,73 a 1,07 | 0,87 | alta | |
| DS6 | moderada | 1,56 | 1,52 | 0,02 a 3,01 | 0,54 | baja | R² de energía, forma |
| DS7 | alarma | 18,63 | 17,84 | 13,28 a 22,40 | 17,91 | baja | R² de energía |
| DS8 | alarma | 7,93 | 0,98 | −2,20 a 4,16 | 1,60 | baja | R² de energía, intervalo, forma |
| DS9 | sin evidencia | 0,13 | 11,85 | 0,38 a 23,33 | 1,07 | baja | R² de energía, forma |
| DS10 | alarma | 15,60 | 15,35 | 12,73 a 17,98 | 15,32 | baja | R² de energía |
| DS11 | alarma | 6,14 | 6,12 | 2,99 a 9,25 | 3,86 | baja | R² de energía, forma |
| DS12 | moderada | 2,09 | 2,11 | −0,01 a 4,22 | 2,09 | baja | R² de energía, intervalo, forma |
| DS13 | moderada | 2,51 | 2,52 | 0,63 a 4,40 | 1,02 | baja | R² de energía, forma |
| DS14 | moderada | 2,22 | 2,30 | 0,20 a 4,40 | 2,51 | baja | forma |
| DS15 | alarma | 15,35 | 15,44 | 9,99 a 20,89 | 1,15 | baja | R² de energía, forma |
| DS16 | alarma | 14,70 | 14,67 | 9,22 a 20,11 | 0,75 | baja | R² de energía, forma |
| DS17 | ganancia aparente | −2,60 | −2,34 | −4,57 a −0,12 | −1,99 | baja | forma |
| DS18 | alarma | 6,56 | 6,77 | −0,05 a 13,59 | 0,74 | baja | R² de energía, intervalo, forma |
| DS19 | alarma | 6,52 | 6,63 | 0,22 a 13,04 | 0,37 | baja | R² de energía, forma |
| DS20 | alarma | 5,36 | 5,59 | −0,73 a 11,92 | −0,59 | baja | R² de energía, intervalo, forma |
| DS21 | alarma | 12,41 | 7,44 | 1,44 a 13,44 | 0,76 | baja | R² de energía, forma |

Fuente: `revision_igpl/resultados/wp7_clasificacion/clasificacion.csv`. DS1–DS14 son de Alice Springs (2011–2021, salvo DS10 y DS12 desde 2014) y DS15–DS21 de Yulara (2016–2021).

Regla de fiabilidad alta, fijada de antemano: R² de energía de al menos 0,4 (el corte que usa el propio revisor 2); variación entre especificaciones de como mucho 0,5 puntos o el 25 % de la tasa; intervalo robusto que excluye el cero; y recta preferida al salto de nivel.

Con el umbral de alarma en 3 %/año salen las mismas diez alarmas que con 5; con 7 quedan seis.

### 5.3 Qué aporta DML (observación central del revisor 2)

Se compararon cuatro estimadores sobre exactamente los mismos días:

| Sistema | A: tendencia bruta | L: regresión lineal con meteorología | B: sin residualizar el tiempo | C: DML |
| --- | --- | --- | --- | --- |
| DS1 | 1,10 | 1,88 | 2,25 | 1,87 |
| DS2 | 0,11 | 0,90 | 1,09 | 0,90 |
| DS3 | −0,06 | 0,75 | 0,89 | 0,75 |
| DS4 | 0,82 | 1,57 | 1,92 | 1,61 |
| DS5 | 0,00 | 0,85 | 1,07 | 0,90 |
| DS7 | 16,98 | 17,87 | 21,51 | 17,84 |
| DS15 | 14,09 | 14,63 | 19,48 | 15,44 |

Tres lecturas:

- **El R² negativo del tiempo es mecánico, no un fallo.** Con cinco bloques cronológicos, el modelo del tiempo solo puede predecir la media de los años que ha visto. Un cálculo aritmético hecho antes de mirar los datos daba R² = −0,53 para un modelo que predijera exactamente esa media; con los datos, ese predictor trivial da −0,53 de media, y el bosque aleatorio queda algo peor (−0,65) porque añade ruido. El R² del tiempo es casi idéntico en todos los sistemas de un emplazamiento (−0,65 en Alice Springs, −0,80 en Yulara).
- **La residualización del tiempo corrige la escala.** Sin ella (estimador B) la tasa se infla entre un 17 % y un 28 %, un 22,5 % de media, frente al 24 % previsto. La inyección de una pérdida conocida lo confirma: A, L y C la recuperan con menos de 0,03 puntos de error; B se pasa un 20 %.
- **Pero una regresión lineal sencilla da lo mismo.** L y C difieren menos de 0,06 puntos en DS1–DS5 y menos de 0,25 en 18 sistemas. Lo que cambia la tasa es ajustar por meteorología (de A a C hay 0,75–0,9 puntos), no el aprendizaje automático.

Un detalle con consecuencias: **en DS2, DS3 y DS5 la energía bruta no tiene tendencia**. Toda su pérdida estimada procede de que la irradiancia medida sube. Por eso la estabilidad del sensor (apartado 5.7) es decisiva para ellos.

### 5.4 Robustez

- Cinco combinaciones de modelos: rango mediano de 0,28 puntos por sistema; máximo 2,7 en DS15.
- Pliegues por año natural, con o sin franja de 30 días: menos de 0,05 puntos en DS1–DS5.
- Fecha continua en lugar de año entero: menos de 0,04 puntos en DS1–DS5.
- Diez semillas: entre 0,005 y 0,17 puntos. Las tasas RF/RF tienen además un ruido numérico de centésimas, así que se publicarán con dos decimales.
- Mínimo de días por año: estable entre 150 y 250.
- Covariables adicionales (días desde la última lluvia, viento, humedad, irradiancia inclinada o difusa, piranómetro): cambian las tasas de DS1–DS5 menos de 0,1 puntos o no son utilizables. El viento falta en Alice Springs desde 2017 y el contador de lluvia de Yulara no pasa de 0,29 mm.

Dos sensibilidades que sí importan:

- **Denominador.** Si la tasa se refiere a la energía del primer año en vez de a la media de la ventana, DS1–DS6 no cambian pero las alarmas bajan mucho: DS7 de 17,8 a 8,1, DS9 de 11,9 a 4,9, DS10 de 15,4 a 11,2.
- **Ventana.** Con 2011–2016, DS2 y DS3 dan −0,1 %/año; con 2013–2021, 1,4 y 1,1. La pérdida de los sistemas estables no es constante en el tiempo, o no es toda pérdida (ver 5.7).

### 5.5 Incertidumbre

Los intervalos enviados eran demasiado estrechos: el error estándar robusto a la autocorrelación (HAC con retardo de 365 días) es entre 1,9 y 10,9 veces el nominal.

- DS1–DS5 excluyen el cero con todos los intervalos, incluido el más exigente (jackknife por años: DS3 de 0,33 a 1,17).
- DS7, DS10, DS15 y DS16 también lo excluyen con todos.
- Con HAC de 365 días incluyen el cero DS8, DS12, DS18 y DS20. Con el jackknife, doce sistemas.

### 5.6 Qué son las alarmas

**Yulara: una parada simultánea, no una pendiente.** De junio a noviembre de 2020, DS15, DS16, DS18, DS19, DS20 y DS21 producen entre el 0,4 % y el 1,7 % de lo esperado, con los datos presentes. A mediodía y con irradiancia superior a 600 W/m², la potencia mediana es cero. En esos mismos meses DS17, la planta de 1 MW, produce entre un 9 % y un 91 % más de lo esperado. DS15 y DS16 vuelven a pararse de septiembre a diciembre de 2021.

- Con solo los días de producción completa, las seis tasas quedan entre −0,6 y 1,2 %/año.
- Al quitar un año cada vez, la tasa de DS18–DS21 va de 0,0–1,7 (sin 2020) a 13,3–16,8 (sin 2021). Una tasa que depende así de un año no es una pendiente.
- **La causa no está documentada.** El patrón es el de una red aislada que reparte la producción entre plantas. La conjetura de un recorte por baja demanda durante la pandemia es mía y no tiene evidencia; no debe ir al manuscrito.

**Alice Springs: dos pérdidas reales y varias paradas.**

| Sistema | Tasa | Solo días con producción completa | Qué muestran los datos y las fichas del operador |
| --- | --- | --- | --- |
| DS7 | 17,84 | 17,91 | De 167 kWh/día en 2011 a 22 en 2017. Seguidor desactivado en 2012, cadena dañada en 2015, dos de tres inversores parados en 2018 |
| DS10 | 15,35 | 15,32 | Estable en 2014–2016 y después baja cada año. Inversores averiados y seguidores que fallan |
| DS9 | 11,85 | 1,07 | Desconectado para otro proyecto entre mayo de 2013 y octubre de 2017; sin producción en 2020 |
| DS11 | 6,12 | 3,86 | Baja, se recupera y se para en 2021 |
| DS8 | 0,98 | 1,60 | Dos averías de inversor; sin ellas, 0,15 |

La recta solo es el modelo preferido en DS5. En el resto, los datos prefieren un salto de nivel o dos tramos. El revisor acierta en que la deriva no es lineal.

### 5.7 El sensor de irradiancia de Alice Springs deriva al alza

Apareció al revisar la simulación y se ha confirmado con dos referencias independientes:

- **Frente a un modelo de cielo claro.** En días despejados a mediodía, la lectura pasa de 1,04 veces el modelo en 2011 a 1,11–1,12 en 2019–2021: +0,64 %/año, con escalones en 2018 y 2019. No depende de ningún dato externo.
- **Frente al satélite (NASA POWER).** En esos mismos días el cociente estación/satélite sube +0,59 %/año; con todos los días, +0,55.
- **Yulara es estable** (1,03–1,04 veces el modelo en todos los años).

Los catorce sistemas de Alice Springs comparten ese sensor. Efecto en los cinco sistemas fiables:

| Sistema | DML con irradiancia de la estación | DML con irradiancia del satélite | Potencia de mediodía en días despejados, normalizada por el modelo de cielo claro |
| --- | --- | --- | --- |
| DS1 | 1,87 | 1,58 | 1,16 |
| DS2 | 0,90 | 0,61 | 0,66 |
| DS3 | 0,75 | 0,45 | 0,65 |
| DS4 | 1,61 | 1,28 | 1,82 |
| DS5 | 0,90 | 0,57 | 0,63 |

- Con el satélite las tasas bajan unos 0,3 puntos. DS2, DS3 y DS5 quedan en 0,45–0,61 %/año, dentro de los valores típicos publicados, lo que responde en parte a la observación R2.14.
- La tercera columna mide otra cosa (potencia de mediodía, no energía diaria) y no es intercambiable con las otras dos. Sirve como contraste: DS2, DS3 y DS5 pierden entre 0,45 y 0,90 %/año con cualquier referencia.
- El satélite tiene su propia incertidumbre y ajusta algo peor la energía (R² de DS3: 0,83 frente a 0,90).

### 5.8 Comparación entre métodos

Tabla conjunta sobre años comunes, en `revision_igpl/resultados/wp6_metodos/comparacion_conjunta.csv`:

- **DML y el contrafactual coinciden donde la pérdida es regular.** En DS1–DS5, con los mismos años, la diferencia no pasa de 0,11 puntos. En los 21 sistemas el orden es casi idéntico (correlación de rangos 0,99) y ningún par tiene signo opuesto. Las magnitudes se separan en los sistemas con paradas (DS7: 17,8 frente a 9,4).
- **RdTools no ve las alarmas de Yulara** (−0,4 a 1,5 %/año). DML tampoco cuando se limita a los días con producción completa (−0,6 a 1,2). Los dos métodos miden cosas distintas: RdTools, la pérdida del sistema cuando funciona; DML, la producción total, incluida la que se pierde por paradas.
- **En DS1–DS5, DML queda 0,5 puntos de media por encima de RdTools** con los mismos años, con el mismo orden salvo un par.
- **El YoY del artículo no concuerda con ningún método** (signo opuesto a DML en 9 sistemas). Es la mediana de los cambios anuales de la energía bruta, sin ajuste meteorológico. Hay que presentarlo como referencia ingenua, no como validación.
- El −699 %/año que da RdTools en DS9 con uno de sus dos casos es un resultado degenerado (el año base es un año sin producción) y no se cita.

### 5.9 Validación con pérdida conocida

**Inyección sobre series reales (terminada).** Al añadir 0,5 o 1 %/año a los paneles de DS1–DS4, A, L y C recuperan el cambio con menos de 0,03 puntos de error.

**Simulación (parcial).** Meteorología real, producción de un modelo físico sencillo y ruido tomado de los residuos reales. A las 16:00 habían terminado seis escenarios de Alice Springs, con 200 repeticiones cada uno:

| Escenario | Pérdida verdadera | A: tendencia bruta | L: regresión lineal | B, RF | C: DML, RF | C: DML, Ridge |
| --- | --- | --- | --- | --- | --- | --- |
| Sin pérdida | 0,00 | −1,10 | −0,22 | −0,29 | −0,23 | −0,20 |
| Lineal 0,5 | 0,51 | −0,59 | 0,29 | 0,33 | 0,28 | 0,32 |
| Lineal 1 | 1,06 | −0,05 | 0,83 | 0,98 | 0,82 | 0,86 |
| Lineal 2 | 2,25 | 1,14 | 2,02 | 2,40 | 2,00 | 2,06 |
| Parada temporal | 1,27 | 0,15 | 0,99 | 1,21 | 1,03 | 1,15 |
| Salto del 15 % | 2,22 | 1,12 | 2,00 | 2,35 | 1,95 | 2,03 |

Desviación típica entre repeticiones: 0,12 puntos para A, L y C.

- **El ajuste meteorológico es imprescindible.** La tendencia bruta se equivoca en 1,1 puntos porque la irradiancia sube en la ventana.
- **Ninguna repetición supera el 3 %/año** en ningún escenario: una pérdida moderada o un salto del 15 % no generan falsas alarmas.
- **DML y la regresión lineal se quedan 0,23 puntos por debajo de la pérdida verdadera**, de forma sistemática. He diagnosticado la causa:
  - Sin ruido, todos los estimadores dan 0,00: el sesgo no viene del estimador ni del ajuste cruzado.
  - Con el ruido barajado al azar tampoco hay sesgo.
  - El ruido real tiene un patrón estacional fuerte: la energía real es 0,88 veces la del modelo físico en diciembre y enero y 1,18 veces en junio. Es lo esperable de módulos inclinados cuando se usa irradiancia horizontal.
  - Ese patrón reduce un 13 % el coeficiente de la irradiancia que estima el modelo. Como la irradiancia sube a lo largo de la ventana, el modelo le atribuye menos subida de energía de la debida y la diferencia aparece como ganancia.
  - Al añadir armónicos estacionales a la regresión lineal, el sesgo baja de −0,24 a −0,09 (20 repeticiones).
- **Los intervalos cubren mal el valor verdadero** por ese sesgo. En los cuatro escenarios lineales, el nominal lo contiene en el 13 % de las repeticiones, el HAC de 365 días en el 35 % (RF) y el 56–66 % (Ridge), y el jackknife por años en el 84–89 %. Con pérdida nula, el intervalo nominal excluye el cero en el 86 % de las repeticiones.

Faltan los escenarios de sensor con deriva y de huecos de datos, y los ocho de Yulara. Estas cifras son provisionales hasta que termine la corrida y las revise completas.

**Qué significa.** El mecanismo no es un artificio de la simulación: afecta a cualquier estimador que ajuste por irradiancia horizontal diaria cuando la irradiancia tiene tendencia, y en Alice Springs la tiene. Va en sentido contrario al sesgo del sensor. La lectura honesta es que las tasas moderadas llevan una incertidumbre sistemática de unos ±0,3 puntos que los intervalos estadísticos no recogen.

## 6. Cómo queda el artículo

### Qué se mantiene

- La tesis: DML como capa de diagnóstico de la deriva ajustada por meteorología, complementaria a los flujos de pérdida de rendimiento establecidos, y no un estimador de degradación física.
- El estimador y su configuración principal (RF/RF, cinco pliegues cronológicos).
- Las tasas de 18 de los 21 sistemas, que cambian menos de 0,8 puntos.
- La coincidencia con el trabajo del congreso en DS1–DS4.

### Qué cambia

| Aspecto | Versión enviada | Versión revisada |
| --- | --- | --- |
| Tasas de DS8, DS9 y DS21 | 7,93 / 0,13 / 12,41 | 0,98 / 11,85 / 7,44, con la causa explicada |
| Alarmas | Diez sistemas con «pérdida aparente grande» | Las mismas diez salvo DS8 por DS9, cada una con su causa: parada, pérdida de capacidad o desconexión |
| Aportación de DML | Ortogonalización frente a la meteorología | Corrige una inflación del 22 % debida a los pliegues cronológicos; en estos datos una regresión lineal da tasas equivalentes |
| Incertidumbre | Intervalos nominales | Intervalos robustos, de 2 a 11 veces más anchos |
| Clasificación | Una etiqueta por sistema | Dos ejes: magnitud y fiabilidad. Solo DS1–DS5 con fiabilidad alta |
| Validación | Coincidencia de rango con el congreso | Inyección, simulación, contrafactual y RdTools en los 21 sistemas |
| Limitaciones | Covariables limitadas | Además: deriva del sensor de Alice Springs, sesgo por estacionalidad, dependencia de la ventana |

### Estado de la respuesta a cada observación

| Observación | Tema | Estado del análisis | Qué sale |
| --- | --- | --- | --- |
| R1.1 | Covariables limitadas | Hecho | Las covariables disponibles apenas mueven las tasas fiables; las de disponibilidad sirven para descomponer las alarmas |
| R1.2, R2.6 | Autocorrelación | Hecho | Intervalos mucho más anchos; DS1–DS5 siguen siendo significativos |
| R1.3, R2.10 | RdTools | Hecho | Coincide en orden en DS1–DS5; no ve las alarmas de Yulara, y se explica por qué |
| R1.4 | Tasas extremas | Hecho | Causa identificada en Alice Springs; en Yulara, parada de 2020 sin causa documentada |
| R1.5 | Sensibilidad a los modelos | Hecho | Era un error de datos; corregido, las configuraciones concuerdan |
| R1.6 | Reproducibilidad | Pendiente de tu decisión | Ver decisión 5 |
| R2.1 | La residualización no aporta | Hecho | Aporta la corrección de escala; el revisor acierta en que algo más sencillo basta |
| R2.2 | Yulara, tabla 5 | Hecho | Códigos de error; no afectan a RF/RF |
| R2.3 | Robustez mal demostrada | Hecho | Rejilla de modelos y conjuntos de covariables |
| R2.4 | Pliegues y años | Hecho | Pliegues por año natural: cambio inferior a 0,05 puntos en DS1–DS5 |
| R2.5 | Deriva lineal, DS7 | Hecho | La forma no es lineal en 20 de 21 sistemas; se muestra y se dice |
| R2.7 | Degradación conocida | Inyección hecha; simulación en curso | Recupera incrementos; sesgo de −0,2 puntos con irradiancia con tendencia |
| R2.8 | Comparación sistema a sistema | Hecho | Contrafactual en los 21 |
| R2.9 | Definición del YoY | Hecho antes; falta integrar en LaTeX | Signo opuesto en 9 sistemas con las tasas revisadas |
| R2.11 | Seguidores y concentración | Hecho en parte | Metadatos corregidos; la irradiancia inclinada no es concluyente |
| R2.12 | Ajuste pobre y origen de los datos | Hecho | La disponibilidad se filtraba a las covariables; corregido |
| R2.13 | Clasificación incoherente | Hecho | Dos ejes; pendiente la decisión 4 |
| R2.14 | Moderadas por encima de lo típico | Hecho | Sensor, días completos y ventana; falta el contexto bibliográfico |
| R2.15, R2.16, R2.22 | Erratas | Aplicadas en LaTeX con cifras enviadas | Hay que regenerarlas con las cifras revisadas |
| R2.17 | Preprocesamiento | Análisis hecho; falta el texto | |
| R2.18 | De la ecuación (3) a la tasa | Sin confirmar en el cuaderno del congreso | |
| R2.19 | Hiperparámetros y DoubleML | Hiperparámetros documentados | La comprobación con el paquete depende de la decisión 6 |
| R2.20 | Normalización, «puntos porcentuales» | Sensibilidad hecha; falta el rotulado | |
| R2.21 | Figuras | Sin hacer | Existen las figuras de diagnóstico por sistema |
| R2.23, R2.24 | Trabajos relacionados y referencias | Nueve referencias verificadas; falta el texto | |

## 7. Decisiones que dependen de ti

### Decisión 1 · Validar el cambio de mensaje con los coautores

Es la que bloquea la redacción. Lo que tendrían que aceptar:

- que tres tasas publicadas en el envío estaban mal por un defecto del preprocesamiento;
- que solo cinco de los 21 sistemas dan una tasa fiable;
- que en estos datos DML no mejora a una regresión lineal con las mismas covariables.

Mi recomendación es contarlo todo. El revisor 2 ya sospechaba de los datos de Yulara y de la aportación de DML; una respuesta que lo confirme con evidencia y además aporte hallazgos propios (la contaminación de las covariables, la parada de 2020, la deriva del sensor) es más sólida que una defensa. El riesgo es que el artículo se lea como «el método no aporta»; lo trata la decisión 2.

### Decisión 2 · Cómo se presenta la aportación de DML

| Opción | Qué dice el artículo | Riesgo |
| --- | --- | --- |
| A | DML es el estimador; la regresión lineal y el contrafactual son contrastes que lo confirman | El revisor 2 puede insistir en que no se justifica la complejidad |
| B | La aportación es el marco de diagnóstico: ajuste meteorológico, residualización con pliegues cronológicos, intervalos robustos y clasificación por fiabilidad. DML es una implementación flexible, y se muestra que en estos datos la versión lineal basta | Rebaja el protagonismo del método del título |
| C | Cambiar el estimador principal a la regresión lineal | Rompe la congruencia con el envío; no lo recomiendo |

Recomiendo la B. Es coherente con la tesis enviada («capa de diagnóstico») y con la regla de publicar los resultados negativos.

### Decisión 3 · Sesgo por estacionalidad detectado en la simulación

Es nuevo, de hoy, y no estaba en el plan. Opciones:

- **Solo documentarlo** como limitación, con la cifra de la simulación.
- **Añadir un análisis de sensibilidad** con términos estacionales como covariables, en la simulación y en los 21 sistemas reales. Es barato de calcular. Habría que fijar su definición antes de ejecutarlo, como el resto de parámetros.
- **Cambiar la especificación principal** para incluir la estacionalidad. No lo recomiendo: no es un error de la versión enviada sino una limitación del modelo.

Recomiendo la segunda, después de ver la simulación completa. Si confirmas, fijo los parámetros en el plan y lo lanzo.

### Decisión 4 · Criterio de R² de energía en la clasificación

El corte de 0,4 es el que usa el revisor. Deja a DS7 y DS10 con fiabilidad baja, aunque son pérdidas reales y documentadas: su R² es negativo por construcción, porque el modelo de energía no ve el tiempo y la pérdida es grande. El R² del modelo completo es 0,52 en DS7 y 0,68 en DS10, frente a 0,04–0,11 en las alarmas de Yulara.

- **Mantener el corte tal cual.** Más simple y sin sospecha de ajuste a posteriori. DS7 y DS10 quedan como «alarma, fiabilidad baja» con su causa explicada en el texto.
- **Complementarlo** con el R² del modelo completo como segundo indicador descriptivo, sin cambiar la regla.

Recomiendo complementarlo sin cambiar la regla, porque la regla se fijó antes de ver los resultados.

### Decisión 5 · Publicación del código y de los resultados

El revisor 1 pide acceso al código. Hay que decidir si el repositorio se hace público, con qué contenido, y si los resultados de `revision_igpl/resultados/` entran en Git (hoy están excluidos). Los datos originales son públicos pero pesan 5,2 GB y no se redistribuirían.

### Decisión 6 · Instalar DoubleML

La comprobación cruzada de R2.19 (que el paquete da la misma estimación con los mismos pliegues) requiere instalarlo en el entorno. No he instalado nada sin tu permiso.

### Decisión 7 · Deriva del sensor: cuánto entra en el artículo

Propongo el contraste a mediodía en el artículo, como limitación de los datos de Alice Springs, porque solo usa la propia estación y un modelo de cielo claro. El contraste con el satélite, que añade una fuente externa, iría a la carta o al suplemento. Alternativa: ambos en el suplemento y una frase en el cuerpo.

### Decisión 8 · Plazo, extensión y reparto de la redacción

- La carta de los revisores no trae fecha límite ni límite de páginas. La revisión añade al menos cinco tablas y dos figuras; conviene saber qué cabe en el cuerpo.
- Quién escribe qué. Puedo preparar el manuscrito revisado y la carta completos, o un borrador por secciones para que lo repartáis.

### Decisión 9 · Conocimiento de las plantas

La parada de Yulara de 2020 no tiene causa documentada. Si algún coautor conoce las instalaciones o tiene contacto con el operador, una confirmación convertiría «parada sin causa identificada» en un hecho. Sin ella, el artículo describe lo observado y deja la causa abierta.

### Asuntos menores

- `CLAUDE.md` no está en Git y hace referencia a un `AGENTS.md` que no existe.
- `review_letter.md` y el zip de LaTeX están en la raíz sin seguimiento; su sitio natural es `revision_igpl/`.
- El apartado 6 de `revision_igpl/trazabilidad/ANALISIS_SOCO_IGPL.md` ha quedado desfasado.

## 8. Puntos débiles que quedan

Conviene tenerlos presentes al decidir, porque un revisor atento los puede encontrar:

1. **Las tasas moderadas dependen de la ventana.** DS2 y DS3 dan −0,1 %/año con 2011–2016 y más de 1 con 2013–2021. Los escalones del sensor de 2018 y 2019 caen en la segunda mitad. No he comprobado todavía qué dan el satélite y el modelo de cielo claro por subventanas; es una comprobación barata y la recomiendo antes de escribir.
2. **En DS2, DS3 y DS5 la energía bruta no cae.** Su pérdida es enteramente el resultado del ajuste por irradiancia. Con el satélite, que también sube, la pérdida sigue siendo positiva (0,45–0,61), pero el argumento descansa en la calidad de la referencia de irradiancia.
3. **Dos sesgos de signo contrario y tamaño parecido** (sensor y estacionalidad) no se compensan por diseño. Solo se puede acotar cada uno.
4. **RdTools da tasas más bajas que DML en DS4 y DS5** con los mismos años (1,00 frente a 2,04 y 0,55 frente a 0,88), sin una explicación cerrada.
5. **Los intervalos robustos no son comparables entre emplazamientos.** Con seis años, el jackknife de Yulara es poco informativo.
6. **La simulación usa un modelo físico sencillo.** Su ajuste es bueno en Alice Springs (R² 0,69) y pobre en Yulara (0,36), así que la validación de Yulara pesa menos.
7. **La irradiancia inclinada**, que sería la adecuada para los módulos, no es utilizable: empieza en 2013, tiene poca cobertura en 2013–2014 y falla en 2019.

## 9. Qué falta y en qué orden

1. Termina la simulación (hoy). La reviso completa y añado sus resultados al plan: sesgo, error, falsas alarmas y cobertura de los intervalos en los dos emplazamientos, incluidos los escenarios de sensor y de huecos.
2. Tus decisiones 1 a 4. Con ellas cierro el guion del manuscrito.
3. Si lo apruebas: sensibilidad con estacionalidad (decisión 3) y comprobación de la ventana con el satélite (punto débil 1).
4. Oleada 4: manuscrito revisado y carta de respuesta. Incluye regenerar todas las tablas con la especificación revisada, las dos figuras nuevas, la tabla de reconciliación, el preprocesamiento, los trabajos relacionados y las referencias.
5. Cabos sueltos: fórmula del congreso para la ecuación (3), página de avisos del operador anterior a mayo de 2020, comprobación con DoubleML si se instala.

## 10. Dónde está cada cosa

| Qué | Dónde |
| --- | --- |
| Plan completo, con todas las tablas y los parámetros fijados | [plan_revision_igpl.qmd](plan_revision_igpl.qmd) |
| Carta de los revisores | [review_letter.md](../review_letter.md) |
| Manuscrito enviado y copia de trabajo con las erratas | `revision_igpl/manuscrito/enviado/` y `revision_igpl/manuscrito/revision/` (cambios en `CAMBIOS.md`) |
| Código de la revisión | `src/soco_pv/revision/` y `scripts/wp*.py` |
| Especificaciones y reconciliación | `revision_igpl/resultados/wp1_auditoria/especificaciones/` |
| Estimadores y robustez | `revision_igpl/resultados/wp2_robustez/` |
| Intervalos | `revision_igpl/resultados/wp3_incertidumbre/` |
| Simulación e inyección | `revision_igpl/resultados/wp4_simulacion/` |
| Diagnóstico de alarmas y figuras por sistema | `revision_igpl/resultados/wp5_diagnostico/` |
| Covariables adicionales | `revision_igpl/resultados/wp5_covariables/` |
| Sensor de irradiancia y satélite | `revision_igpl/resultados/wp5_referencia_satelite/` |
| Comparación entre métodos | `revision_igpl/resultados/wp6_metodos/` |
| Clasificación | `revision_igpl/resultados/wp7_clasificacion/` |
| Verificación bibliográfica | `revision_igpl/resultados/wp8_manuscrito/verificacion_referencias.md` |

Cada carpeta de resultados tiene un `LEEME.md` con la definición de sus columnas.
