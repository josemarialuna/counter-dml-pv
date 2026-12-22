# Situación de la revisión del artículo IGPL, explicada paso a paso

Fecha: 18 de diciembre de 2026. Actualizado el 21 de diciembre de 2026 con las decisiones de ese día (parte 6) y el 22 de diciembre con los resultados de los análisis que quedaban (apartado 6.10) y las decisiones de ese día (apartado 6.12).

Artículo: *Counterfactual and Double Machine Learning for Weather-Adjusted Performance Drift in Photovoltaic Systems* (envío 7, *Logic Journal of the IGPL*), ampliación del trabajo presentado en SOCO 2025.

## Cómo leer este documento

Está escrito para que se entienda sin haber seguido el trabajo de estos días. Tiene seis partes:

- **Parte 1.** Lo mínimo para situarse: qué pregunta hace el artículo, cómo la responde y qué han dicho los revisores.
- **Parte 2.** Lo que hemos encontrado, en diez hallazgos. Cada uno sigue el mismo esquema: qué queríamos saber, qué salió, un ejemplo y qué implica.
- **Parte 3.** Cómo queda el artículo: qué se mantiene y qué cambia.
- **Parte 4.** Las decisiones que dependen de ti, con sus opciones y mi recomendación.
- **Parte 5.** Los puntos débiles que quedan y lo que falta por hacer.
- **Parte 6.** Las decisiones tomadas el 21 de diciembre, lo que cambia con ellas y los resultados de los análisis hechos desde entonces (apartados 6.9 y 6.10). Las partes 1 a 5 describen la situación del 18 de diciembre.

Al final hay un glosario con los términos técnicos. Las cifras completas y las tablas de los 21 sistemas están en [plan_revision_igpl.qmd](plan_revision_igpl.qmd).

Si solo tienes cinco minutos, lee el resumen que sigue y los apartados 6.11, 6.12 y 6.13.

## Resumen

1. Los revisores pidieron, en el fondo, dos cosas: demostrar que las cifras del artículo son fiables y demostrar que el método aporta algo frente a alternativas más sencillas.
2. Hemos hecho casi todos los análisis que pedían, incluida la simulación, que ya ha terminado. Queda escribir el manuscrito revisado y la carta de respuesta.
3. Al hacerlos hemos descubierto que tres de las 21 cifras del artículo enviado estaban mal, por un defecto en la preparación de los datos que nadie había visto. Las otras 18 apenas cambian.
4. Las «alarmas» del artículo (sistemas que parecían perder mucho rendimiento) no son degradación de los paneles. Son paradas de las plantas o averías, y en la mayoría sabemos cuáles.
5. El revisor más crítico decía que nuestro método (DML) no aportaba nada frente a algo más sencillo. Tiene razón en parte: un método sencillo da casi las mismas cifras en estos datos.
6. Solo cinco de los 21 sistemas dan una cifra en la que se puede confiar.
7. Incluso en esos cinco hay dos fuentes de error que no conocíamos: el sensor de sol de uno de los emplazamientos se ha ido descalibrando, y el método se queda algo corto cuando la radiación solar cambia de un año a otro.
8. La idea central del artículo no cambia, y de hecho sale reforzada: el método sirve para detectar que algo pasa en una planta, no para medir cuánto se degradan los paneles.
9. Lo que cambia es el tono: el artículo revisado tiene que reconocer errores y limitaciones que el primero no veía.
10. Necesito que decidas, con los coautores, si estáis de acuerdo con contar todo esto, y cómo presentar el papel del método. Hasta entonces no empiezo a escribir el manuscrito.
11. **Actualización del 21 de diciembre.** Has tomado cuatro decisiones provisionales: dar dos cifras por instalación, expresar la tasa respecto a la producción del principio del periodo, mantener el umbral de alarma en 5 %/año y proponer que el artículo deje de girar en torno a DML. Con la nueva unidad, DS7 pasa de 17,8 a 9,5 %/año y las alarmas bajan de diez a ocho. Está en la parte 6.
12. **Resultados del 21 de diciembre.** Sobre los mismos días y años, la regresión sencilla, DML y el método del congreso dan lo mismo, también en la simulación. RdTools no ve las alarmas por su forma de resumir los datos, no porque filtre las paradas. Está en el apartado 6.9.
13. **Resultados del 22 de diciembre.** Están hechos todos los análisis que quedaban. En DS1 a DS4 la pérdida no es constante: es casi nula hasta 2016 y de 0,8 a 2,4 %/año después, y no se debe al sensor. Para medir una degradación constante, el cálculo de RdTools es mejor que los nuestros; lo que los nuestros recogen y RdTools no es la energía perdida por caídas bruscas y paradas. Añadir la época del año corrige el defecto de 0,2 puntos, pero deja al descubierto el error del sensor. Está en los apartados 6.10 y 6.11.
14. **Decisiones del 22 de diciembre.** Has decidido contar todo lo encontrado, seguir la orientación que propusiste el día 21 y presentar la época del año como comprobación, con la regresión y con una horquilla para DS1 a DS5. Con eso ya se puede escribir. Falta saber quién escribe, cuánto cabe y qué título lleva. Está en el apartado 6.12.
15. **Manuscrito y carta escritos (22 de diciembre).** Me pediste que los preparase yo. El manuscrito revisado tiene 32 páginas y la carta 10; los dos compilan sin avisos. Falta que los leáis tú y los coautores, y cuatro datos que solo vosotros podéis dar, marcados en rojo. Está en el apartado 6.13.

---

## Parte 1. Lo mínimo para situarse

### 1.1 Qué pregunta hace el artículo

El artículo estudia 21 instalaciones fotovoltaicas de Australia, con datos públicos:

- **Alice Springs**: 14 instalaciones, que el artículo llama DS1 a DS14. Datos de 2011 a 2021.
- **Yulara**: 7 instalaciones, DS15 a DS21. Datos de 2016 a 2021.

De cada instalación tenemos la potencia que produce cada cinco minutos. De cada emplazamiento tenemos una estación meteorológica que mide la radiación solar, la temperatura y la lluvia. Esa estación es la misma para todas las instalaciones del emplazamiento. Este detalle importa más adelante.

La pregunta es: **¿cuánto menos produce cada instalación cada año, una vez descontado el efecto del tiempo meteorológico?** Si un año hace más sol, la planta produce más, y eso no significa que haya mejorado. Hay que separar las dos cosas.

La respuesta es una cifra por instalación, que llamamos **tasa**, en porcentaje por año. Una tasa de 1 %/año significa que, a igualdad de meteorología, la instalación produce cada año un 1 % menos. En todo este documento un número positivo es una pérdida y uno negativo una ganancia.

Como referencia, la degradación normal de los paneles solares está entre 0,5 y 1 %/año. Una tasa de 15 %/año no puede ser degradación de paneles: tiene que ser otra cosa.

### 1.2 Cómo calcula el artículo esa tasa

El método se llama Double Machine Learning, abreviado DML. Dicho en llano, hace esto:

1. **Prepara los datos por días.** Para cada instalación y cada día calcula la energía producida y la radiación, temperatura y lluvia medias.
2. **Un primer modelo aprende a predecir la energía a partir de la meteorología.** Lo que ese modelo no consigue explicar (la energía real menos la predicha) se llama *residuo de energía*. Es la parte de la producción que no se debe al tiempo meteorológico.
3. **Un segundo modelo intenta predecir la fecha a partir de la meteorología.** Parece extraño, pero sirve para comprobar si la meteorología ha ido cambiando con los años. Lo que no consigue explicar es el *residuo del tiempo*.
4. **Se compara un residuo con otro.** Si el residuo de energía baja a medida que avanza el tiempo, la instalación está perdiendo rendimiento. La pendiente de esa relación, dividida por la energía media, es la tasa.

Dos detalles técnicos que aparecen después:

- **Los modelos se prueban con datos que no han visto.** Los años se dividen en cinco bloques consecutivos; cada bloque se predice con modelos entrenados en los otros cuatro. A esos bloques los llamamos *pliegues*.
- **Hay dos tipos de modelo.** El *bosque aleatorio* es flexible y capta relaciones complicadas. *Ridge* es una regresión lineal, más rígida. El artículo usa bosque aleatorio para los dos modelos como configuración principal, y prueba las otras combinaciones como contraste.

### 1.3 Los otros métodos que aparecen en la discusión

- **El método contrafactual.** Es el del trabajo de SOCO 2025. Entrena un modelo con los primeros años y le pregunta cuánto habría producido la instalación después si siguiera como al principio. La diferencia con lo que produjo de verdad es la pérdida.
- **RdTools.** Es la herramienta de referencia en el sector, del laboratorio estadounidense de energías renovables. Divide la producción por la radiación medida en el plano de los paneles, descarta los periodos anómalos y calcula la mediana de los cambios de un año al siguiente.
- **El YoY del artículo.** Es una comparación muy simple que se incluyó en el envío: la mediana de los cambios de energía de un año al siguiente, sin descontar la meteorología.

### 1.4 Qué dijeron los revisores

| | Revisor 1 | Revisor 2 |
| --- | --- | --- |
| Nota | Aceptación débil | Dudoso, en el límite |
| Extensión | 6 observaciones generales | 24 observaciones concretas |

El resultado depende sobre todo del revisor 2. Sus objeciones importantes, en llano:

1. **«El método no parece aportar nada.»** El segundo modelo intenta adivinar la fecha con la meteorología y no lo consigue, como era de esperar. Entonces, ¿para qué sirve? ¿No daría lo mismo algo más sencillo?
2. **«Hay resultados que parecen un error.»** En una tabla de Yulara aparecen ceros exactos y un valor de −387,7 %/año.
3. **«Los márgenes de error están mal calculados.»** No tienen en cuenta que los días consecutivos se parecen entre sí, y aun así se usan para clasificar las instalaciones.
4. **«No habéis comprobado el método con un caso de respuesta conocida»**, ni lo habéis comparado con RdTools, que es público.
5. **«Tasas de 18 %/año son físicamente imposibles»**, y la clasificación de las instalaciones no sigue reglas claras.
6. **«Incluso las tasas moderadas, de 1,5 a 2,5 %/año, están por encima de lo normal.»**

El revisor 1 pide cosas parecidas en términos más generales: más variables explicativas, márgenes de error mejores, comparación con RdTools, explicación de las tasas extremas y acceso al código. El texto literal de ambos está en [review_letter.md](../review_letter.md).

### 1.5 Las reglas con que hemos trabajado

Pediste responder a todo de forma más que satisfactoria y a la vez ser congruentes con lo enviado. Para cumplir las dos cosas fijamos varias reglas antes de mirar ningún resultado nuevo:

- **La versión enviada no se toca.** El código que produjo el artículo está congelado y hemos comprobado que reproduce sus cifras. Todo lo nuevo se añade aparte y se presenta junto a lo enviado.
- **Solo un error justifica cambiar una cifra.** Si algo estaba mal, se corrige y se explica. Todo lo demás (probar otros modelos, otras variables, otras formas de dividir los años) se presenta como comprobación adicional, no como sustituto.
- **Los criterios se fijan antes de ver el resultado.** Los umbrales y las reglas de clasificación están escritos en el plan con la fecha en que se fijaron. Así nadie puede decir que los elegimos para que saliera lo que nos convenía.
- **Si un resultado nos perjudica, se publica igual.**

De aquí salen tres versiones de los datos, que conviene distinguir porque aparecen en todo el documento:

| Nombre | Qué es |
| --- | --- |
| **Enviada** | Los datos tal como se prepararon para el artículo que se envió |
| **Filtrada** | La enviada, quitando las lecturas imposibles de los sensores (hallazgo 2) |
| **Revisada** | La filtrada, corrigiendo además cómo se calcula la meteorología de cada día (hallazgo 3). Es la que proponemos como principal |

---

## Parte 2. Lo que hemos encontrado

### Hallazgo 1. La versión enviada se puede reproducir

**Qué queríamos saber.** El trabajo lo hicieron varias personas y el material estaba repartido. Antes de cambiar nada había que comprobar que con el código y los datos que tenemos salen las cifras del artículo.

**Qué salió.** Salen. De 840 números comparados, 838 coinciden hasta el noveno decimal y los otros dos difieren en el octavo, por redondeo.

**Qué implica.** Tenemos una base firme. Cualquier diferencia entre lo enviado y lo revisado se puede atribuir a un cambio concreto y explicarlo.

### Hallazgo 2. Los resultados extraños de Yulara eran lecturas imposibles de los sensores

**Qué queríamos saber.** El revisor 2 señaló ceros exactos y un −387,7 %/año en una tabla de Yulara, y sospechaba un error de cálculo.

**Qué salió.** No era el cálculo, eran los datos. Los archivos de Yulara contienen lecturas que son códigos de error del sensor: radiación de más de 90.000 W/m² (el máximo real ronda los 1.300) y una temperatura de menos de mil millones de grados bajo cero. Un solo día con un valor así desbarata el modelo lineal (Ridge).

Al tratar esas lecturas como dato ausente:

- Ridge deja de dar valores absurdos. En DS17, por ejemplo, pasa de −387,7 a −2,3 %/año.
- La configuración principal del artículo, con bosque aleatorio, **no cambia en ninguna instalación más de 0,07 puntos**. El bosque aleatorio es poco sensible a valores extremos.

**Qué implica.** El revisor acertó al sospechar, y se le da la razón. Pero las alarmas de Yulara no venían de ahí: siguen estando después de limpiar los datos. Su explicación está en el hallazgo 4.

### Hallazgo 3. La meteorología de cada día estaba mal calculada, y eso falseaba tres cifras

Este es el hallazgo de más consecuencia y no lo había señalado ningún revisor.

**Qué pasaba.** Para calcular la radiación media de un día, el programa usaba solo los instantes en que la potencia registrada era válida, es decir, no negativa. El problema es lo que ocurre de noche:

- Algunos inversores registran de noche una potencia de exactamente cero. Esos instantes se conservan, y la radiación media del día es la media de las 24 horas, noche incluida. Sale un valor en torno a 250 W/m².
- Otros inversores registran de noche una potencia ligeramente negativa, por su propio consumo. Esos instantes se descartan, y la radiación media del día es solo la de las horas de luz. Sale un valor en torno a 600 W/m².

Es decir, la «radiación media» que veía el modelo dependía del tipo de inversor y no solo del sol. Y cuando a una instalación le cambiaban el inversor, o cuando se paraba, la radiación aparente cambiaba de golpe sin que el sol hubiera cambiado.

**Ejemplo: DS8.** A esta instalación le cambiaron el inversor en junio de 2018. La radiación media que veía el modelo pasó de 247 W/m² en 2011 a 626 en 2019. La real se mantuvo todo el tiempo entre 241 y 290. El modelo razonó así: «ahora hay el doble de sol y la planta produce lo mismo, luego ha perdido muchísimo rendimiento». Resultado: una alarma de 7,93 %/año que era falsa. La energía que produjo en 2019–2021 es prácticamente la misma que en 2011.

**Ejemplo contrario: DS9.** Esta instalación estuvo desconectada de 2014 a 2016 y en 2020. Durante las paradas, la radiación aparente también cambiaba, y el modelo aprendió a «explicar» la falta de producción con esa falsa meteorología. Resultado: una tasa de 0,13 %/año, como si no pasara nada, cuando en realidad la instalación estuvo años sin producir.

**La corrección.** Calcular la meteorología de cada día con todos los instantes del día, tengan o no potencia válida. Es lo que llamamos versión revisada. Tú aprobaste esta opción el 18 de diciembre.

| Instalación | Enviada | Revisada | Qué ocurría |
| --- | --- | --- | --- |
| DS8 | 7,93 | 0,98 | Falsa alarma creada por el cambio de inversor |
| DS9 | 0,13 | 11,85 | Parada de varios años que quedaba oculta |
| DS21 | 12,41 | 7,44 | El primer año registra ceros nocturnos y los siguientes no |
| Las otras 18 | | | Cambian menos de 0,8 puntos; 17 de ellas, menos de 0,25 |

**Cómo sabemos que la corrección es la buena.** El método contrafactual, el del congreso, siempre calculó la meteorología con todos los instantes. Y ya daba 1,76 para DS8, 6,93 para DS9 y 7,59 para DS21. Los dos métodos discrepaban justo en esas tres instalaciones, y al corregir el defecto pasan a coincidir.

**Qué implica.**

- Hay que decir en la carta, sin rodeos, que tres cifras del envío estaban mal y por qué.
- Sigue habiendo diez alarmas, pero no las mismas: DS8 deja de serlo y DS9 pasa a serlo.
- La media de las 21 tasas casi no se mueve (de 5,77 a 5,75), así que las frases generales del artículo se sostienen.
- Es un argumento a nuestro favor ante los revisores: lo hemos encontrado nosotros y refuerza la coherencia entre los dos métodos del artículo.

Además se han confirmado varias erratas que señaló el revisor (una media mal calculada en la tabla 2, dos valores de la tabla 6, y DS17 incluido por error entre las alarmas) y siete instalaciones mal identificadas en la tabla de características. Por ejemplo, DS7 y DS9 figuran como instalaciones con seguidor solar, pero estuvieron fijas durante todo el periodo analizado.

### Hallazgo 4. Las alarmas son paradas y averías, no degradación

**Qué queríamos saber.** Diez instalaciones tienen tasas de más de 5 %/año, algunas de más de 15. Los dos revisores piden una explicación.

**Qué hicimos.** Tres cosas: mirar la producción mes a mes; recalcular la tasa usando solo los días en que la instalación estuvo produciendo con normalidad; y consultar las fichas públicas del operador de las plantas.

#### Yulara: seis plantas paradas a la vez en 2020

De junio a noviembre de 2020, seis de las siete instalaciones de Yulara (DS15, DS16, DS18, DS19, DS20 y DS21) produjeron entre el 0,4 % y el 1,7 % de lo que les correspondía. No es que falten datos: los datos están, y dicen que a mediodía y a pleno sol la potencia era cero.

En esos mismos meses, la séptima instalación (DS17, la más grande, de 1 MW) produjo entre un 9 % y un 91 % más de lo esperado. Por eso DS17 aparece en el artículo como «ganancia aparente».

Yulara es una red eléctrica aislada. El patrón es el que cabría esperar si se hubiera decidido parar unas plantas y cargar la producción en otra. Dos de ellas (DS15 y DS16) volvieron a pararse de septiembre a diciembre de 2021.

¿Qué pasa con las tasas si se descuenta la parada?

| Instalación | Tasa con todos los días | Tasa solo con los días de producción normal |
| --- | --- | --- |
| DS15 | 15,44 | 1,15 |
| DS16 | 14,67 | 0,75 |
| DS18 | 6,77 | 0,74 |
| DS19 | 6,63 | 0,37 |
| DS20 | 5,59 | −0,59 |
| DS21 | 7,44 | 0,76 |

Las alarmas desaparecen. Otra forma de verlo: si se quita del cálculo el año 2020, la tasa de DS18 a DS21 queda entre 0,0 y 1,7; si se quita 2021, sube a entre 13 y 17. Una tasa que cambia tanto según se incluya o no un año concreto no está midiendo una pérdida gradual.

**Lo que no sabemos:** por qué se pararon. No hay ninguna nota pública del operador. Se me ocurrió que pudo ser por la caída de la demanda durante la pandemia (Yulara abastece a un complejo turístico), pero es una conjetura mía sin ninguna prueba y no debe aparecer en el artículo.

#### Alice Springs: dos pérdidas reales de capacidad y varias paradas

| Instalación | Tasa | Solo días de producción normal | Qué ocurrió, según los datos y las fichas del operador |
| --- | --- | --- | --- |
| DS7 | 17,84 | 17,91 | Pérdida real y permanente. Producía 167 kWh al día en 2011 y 22 en 2017. El operador documenta un seguidor desactivado en 2012, una cadena de paneles dañada en 2015 y dos de tres inversores parados en 2018 |
| DS10 | 15,35 | 15,32 | Pérdida real y progresiva desde 2017. El operador documenta inversores averiados y seguidores que han ido fallando |
| DS9 | 11,85 | 1,07 | Desconectada para otro proyecto de mayo de 2013 a octubre de 2017, y sin producir en 2020 |
| DS11 | 6,12 | 3,86 | Baja hasta 2016, se recupera, y se para en 2021 |

En DS7 y DS10 la tasa es la misma con todos los días que con los días de producción normal. Eso indica que no son paradas: la instalación funciona todos los días, pero con menos capacidad. En DS9 la tasa cae de 11,85 a 1,07 al quitar las paradas, lo que indica lo contrario.

**Qué implica.**

- El artículo enviado ya decía que las tasas altas eran «alarmas operativas» y no degradación. Ahora podemos demostrarlo caso por caso.
- El revisor 2 tenía razón en que una tasa de 18 %/año no describe una caída gradual. En 20 de las 21 instalaciones los datos se ajustan mejor a un escalón o a dos tramos que a una línea recta. Hay que decirlo.
- La cifra de las alarmas depende también de una decisión de cálculo. El artículo divide la pérdida anual por la energía media de todo el periodo. Si se divide por la energía del primer año, DS7 baja de 17,8 a 8,1 y DS10 de 15,4 a 11,2. Las instalaciones sin alarma no cambian. Se mantendrá el cálculo enviado y se añadirá el otro como comparación.

### Hallazgo 5. Qué aporta de verdad el método

Es la objeción central del revisor 2, así que la explico con más detalle.

**La objeción.** El segundo modelo del método intenta predecir la fecha a partir de la meteorología. No lo consigue: su indicador de acierto (el R²) es negativo, es decir, acierta menos que si diera siempre el mismo valor. El revisor concluye que ese paso no sirve de nada y que el método equivale a algo más sencillo.

**Por qué el indicador sale negativo.** Es una consecuencia de cómo se dividen los años, no un fallo. Supón que el modelo se entrena con los años 2013 a 2021 y se le pregunta por días de 2011 y 2012. Como la meteorología no dice en qué año estamos, responde algo cercano al centro de lo que ha visto: «hacia 2017». Para días de 2011 eso es un error grande, mayor que el de responder siempre «2016», que es el centro de todo el periodo. De ahí el valor negativo. Calculé cuánto debía salir antes de mirar los datos (−0,53) y los datos dieron ese valor.

**Entonces, ¿sirve de algo ese paso?** Sí, para una cosa concreta. El primer modelo, el de la energía, sufre el mismo efecto: predice cada bloque de años con lo aprendido en los demás, y eso exagera las diferencias entre años. Si se usa solo el residuo de energía, la tasa sale inflada. El residuo del tiempo sufre exactamente la misma exageración, y al comparar uno con otro se cancela.

Lo comprobamos calculando la tasa de cuatro maneras con los mismos días:

| Instalación | Sin descontar la meteorología | Regresión lineal sencilla con meteorología | El método sin el paso del tiempo | El método completo (DML) |
| --- | --- | --- | --- | --- |
| DS1 | 1,10 | 1,88 | 2,25 | 1,87 |
| DS2 | 0,11 | 0,90 | 1,09 | 0,90 |
| DS3 | −0,06 | 0,75 | 0,89 | 0,75 |
| DS4 | 0,82 | 1,57 | 1,92 | 1,61 |
| DS5 | 0,00 | 0,85 | 1,07 | 0,90 |
| DS7 | 16,98 | 17,87 | 21,51 | 17,84 |

Tres conclusiones:

1. **Sin el paso del tiempo la tasa se infla un 22 % de media** (tercera columna frente a cuarta). El cálculo previo decía un 24 %. Ese paso corrige la escala, y eso es una aportación concreta que podemos explicar al revisor.
2. **Una regresión lineal sencilla da prácticamente lo mismo que el método completo** (segunda columna frente a cuarta). En DS1 a DS5 la diferencia es menor de 0,06 puntos. En esto el revisor tiene razón.
3. **Lo que de verdad cambia la cifra es descontar la meteorología** (primera columna frente a las demás): entre 0,75 y 0,9 puntos. No es el aprendizaje automático lo que marca la diferencia.

**Un detalle importante.** En DS2, DS3 y DS5 la energía producida no baja con los años (primera columna cercana a cero). Si el método dice que pierden un 0,75–0,90 %/año es porque la radiación medida ha subido en ese periodo: si hay más sol y se produce lo mismo, se está rindiendo menos. Esto quiere decir que la tasa de esas instalaciones depende por completo de que la medida de la radiación sea buena. Enlaza con el hallazgo 8.

**Qué implica.** No podemos defender que DML sea mejor que una regresión sencilla en estos datos. Sí podemos defender que hace bien lo que tiene que hacer, que el paso criticado tiene una función, y que su flexibilidad no perjudica. Cómo presentarlo es la decisión 2.

### Hallazgo 6. Los márgenes de error eran demasiado optimistas

**La objeción.** Los dos revisores señalan que los intervalos de confianza no tienen en cuenta la autocorrelación.

**Qué significa.** El cálculo enviado trataba cada día como una observación independiente. Pero los días no lo son: una semana nublada, una avería de tres meses o una parada de medio año afectan a muchos días seguidos. En la práctica hay mucha menos información independiente de la que sugiere el número de días, y el margen de error real es más ancho.

**Qué hicimos.** Calculamos tres tipos de margen que sí lo tienen en cuenta. El principal (fijado de antemano) considera que los días pueden estar relacionados hasta con un año de distancia. El más exigente consiste en repetir todo el cálculo quitando un año completo cada vez y ver cuánto cambia la tasa.

**Qué salió.**

- Los márgenes robustos son entre 2 y 11 veces más anchos que los enviados.
- En DS1 a DS5 la pérdida sigue siendo distinta de cero con todos los métodos, incluido el más exigente. Por ejemplo, DS3: tasa 0,75, margen principal de 0,54 a 0,95, margen más exigente de 0,33 a 1,17.
- En DS7, DS10, DS15 y DS16 también.
- En DS8, DS12, DS18 y DS20 el margen principal incluye el cero: no se puede afirmar que haya pérdida. Con el margen más exigente eso ocurre en doce instalaciones.

**Qué implica.** La clasificación de las instalaciones ya no puede apoyarse en los márgenes enviados. La nueva usa el margen robusto (hallazgo 10).

### Hallazgo 7. Qué dice la comparación con otros métodos

**Qué queríamos saber.** Los revisores piden comparar con RdTools y aplicar el método del congreso a las 21 instalaciones, instalación por instalación y sobre los mismos años.

**Qué salió.**

- **Con el método del congreso (contrafactual).** Coinciden donde la pérdida es gradual: en DS1 a DS5 la diferencia no pasa de 0,11 puntos. En las 21 instalaciones las ordenan casi igual y nunca discrepan en el signo. Se separan en la magnitud de las alarmas (DS7: 17,8 frente a 9,4), porque cada método divide por una referencia distinta. *Actualización del 21 de diciembre:* expresadas en la misma unidad coinciden (9,45 frente a 9,41); véase el apartado 6.4.
- **Con RdTools.** En DS1 a DS5 coinciden en el orden, pero DML da de media 0,5 puntos más. En Yulara, RdTools no ve ninguna alarma: da entre −0,4 y 1,5 %/año donde DML da entre 5,6 y 15,4.
- *Actualización del 21 de diciembre:* la explicación del punto siguiente es incorrecta en un detalle importante. RdTools no descarta las paradas; las ignora al resumir. Véase el apartado 6.9.
- **La explicación de esa diferencia** es que miden cosas distintas. RdTools descarta los periodos anómalos y mide cuánto rinde la instalación *cuando funciona*. DML mide la producción total, incluida la que se pierde por estar parada. Cuando limitamos DML a los días de producción normal, da entre −0,6 y 1,2 %/año: lo mismo que RdTools.
- **Con el YoY del propio artículo.** No concuerda con ningún método: da el signo contrario a DML en 9 instalaciones. Es lógico, porque no descuenta la meteorología. El revisor 2 ya había notado los signos opuestos.

**Qué implica.**

- La comparación con RdTools, que era un punto débil del envío, se convierte en un resultado: los dos métodos se complementan, y la diferencia entre ambos mide cuánta producción se pierde por paradas.
- El YoY hay que presentarlo como lo que es, una referencia ingenua, y no como una validación.
- Queda una diferencia sin explicar del todo: en DS4 y DS5, RdTools da tasas claramente más bajas que DML con los mismos años (1,00 frente a 2,04, y 0,55 frente a 0,88).

### Hallazgo 8. El sensor de radiación de Alice Springs se ha ido descalibrando

No lo pidió ningún revisor. Apareció al preparar la simulación y afecta a las cifras más importantes del artículo.

**Qué pasa.** Las 14 instalaciones de Alice Springs usan la radiación medida por un único sensor. Ese sensor da lecturas cada vez más altas con los años, más de lo que el sol justifica.

**Cómo lo sabemos.** Con dos comprobaciones independientes:

1. **Contra el sol teórico.** En un día completamente despejado, la radiación a mediodía depende casi solo de la posición del sol, que se calcula con exactitud. Tomamos los 1.546 días despejados del periodo y comparamos la lectura del sensor con el valor teórico. En 2011 el sensor leía 1,04 veces el teórico. En 2019–2021 lee entre 1,11 y 1,12 veces. Para el mismo cielo, el sensor marca hoy un 7 % más que en 2011. La subida es gradual hasta 2017 y da dos saltos, en 2018 y 2019.
2. **Contra el satélite.** La NASA publica estimaciones de radiación por satélite para cualquier punto. En esos mismos días, el cociente entre el sensor y el satélite sube al mismo ritmo (0,59 %/año frente a 0,64 %/año de la primera comprobación).

En Yulara hicimos lo mismo y el sensor es estable: lee entre 1,03 y 1,04 veces el teórico todos los años. Eso da confianza en la comprobación.

**Por qué importa.** Recuerda el hallazgo 5: en varias instalaciones la tasa sale de que «hay más sol y se produce lo mismo». Si parte de ese «más sol» es el sensor leyendo de más, parte de la pérdida es ficticia.

**Cuánto afecta.** Recalculamos las tasas sustituyendo el sensor por la radiación del satélite:

| Instalación | Con el sensor de la estación | Con el satélite |
| --- | --- | --- |
| DS1 | 1,87 | 1,58 |
| DS2 | 0,90 | 0,61 |
| DS3 | 0,75 | 0,45 |
| DS4 | 1,61 | 1,28 |
| DS5 | 0,90 | 0,57 |

Las tasas bajan unos 0,3 puntos, pero siguen siendo positivas. DS2, DS3 y DS5 quedan entre 0,45 y 0,61 %/año, es decir, dentro de la degradación normal de los paneles.

**Qué implica.**

- Responde en buena parte a la objeción de que las tasas moderadas eran demasiado altas: parte del exceso se debe al sensor.
- Es una limitación seria de los datos de Alice Springs que hay que reconocer.
- El satélite tampoco es perfecto: es una estimación para una zona amplia y explica algo peor la producción diaria que el sensor local. No podemos decir que la cifra con satélite sea «la buena», solo que la verdad está probablemente entre las dos.
- Dónde y cómo contarlo es la decisión 7.

### Hallazgo 9. La comprobación con respuesta conocida

**La objeción.** El revisor 2 echa de menos una validación con una degradación conocida de antemano.

**Qué hicimos.** Dos pruebas.

#### Prueba 1: añadir una pérdida a los datos reales

Tomamos los datos reales de DS1 a DS4 y les restamos artificialmente una pérdida adicional de 0,5 o de 1 %/año. Si el método funciona, su tasa debe subir justo esa cantidad.

**Resultado:** la sube con un error menor de 0,03 puntos. La regresión sencilla también. El método sin el paso del tiempo se pasa un 20 %, lo que confirma el hallazgo 5.

#### Prueba 2: instalaciones simuladas

Construimos instalaciones ficticias en las que sabemos exactamente cuánto se pierde. Usan la meteorología real de la estación, una fórmula física sencilla para la producción y unas fluctuaciones copiadas de las reales. Repetimos cada caso 200 veces en cada emplazamiento, 3.200 simulaciones en total. Primero los resultados de Alice Springs:

| Caso simulado | Pérdida verdadera | Sin descontar la meteorología | Regresión sencilla | DML |
| --- | --- | --- | --- | --- |
| Sin ninguna pérdida | 0,00 | −1,10 | −0,22 | −0,23 |
| Pérdida gradual de 0,5 %/año | 0,51 | −0,59 | 0,29 | 0,28 |
| Pérdida gradual de 1 %/año | 1,06 | −0,05 | 0,83 | 0,82 |
| Pérdida gradual de 2 %/año | 2,25 | 1,14 | 2,02 | 2,00 |
| Nueve meses produciendo al 30 % | 1,27 | 0,15 | 0,99 | 1,03 |
| Caída brusca y permanente del 15 % | 2,22 | 1,12 | 2,00 | 1,95 |
| Sin pérdida, pero con un sensor que lee un 1 % más cada año | 0,00 | −1,10 | 0,59 | 0,42 |

Qué se lee en la tabla:

1. **Descontar la meteorología es imprescindible.** Sin hacerlo (tercera columna) el error es de 1,1 puntos, porque la radiación sube durante el periodo.
2. **El método distingue bien los casos**: ordena correctamente las pérdidas y responde casi punto por punto cuando la pérdida aumenta.
3. **No inventa alarmas.** En ninguna de las 1.600 repeticiones de Alice Springs la tasa supera el 3 %/año. Ni una pérdida moderada ni una caída del 15 % producen las tasas de dos cifras del artículo.
4. **Se queda sistemáticamente 0,23 puntos por debajo de la verdad.** Esto no lo esperábamos, y lo explico a continuación.
5. **Los días con datos incompletos también mueven la tasa.** En el octavo caso, que no está en la tabla, se impone una pérdida de 0,5 %/año y se copian los huecos de datos de una instalación real. DML da −0,02 en lugar del 0,28 que da sin huecos: los huecos por sí solos desplazan la tasa 0,3 puntos. Es otra razón para mirar también la tasa con solo los días de producción normal.
6. **Un sensor que lee de más infla la tasa.** Con una deriva del 1 %/año, DML pasa de −0,23 a 0,42: sube 0,65 puntos. La deriva real del sensor de Alice Springs es de unos 0,6 %/año, lo que supondría unos 0,4 puntos. Es coherente con los 0,3 puntos que bajan las tasas reales al usar el satélite (hallazgo 8).

#### Por qué el método se queda 0,23 puntos corto

He buscado la causa y está identificada:

- Los paneles están inclinados, pero el sensor mide la radiación sobre una superficie horizontal. En invierno el sol está bajo y los paneles inclinados reciben más de lo que indica el sensor; en verano ocurre lo contrario. En los datos reales, por cada unidad de radiación horizontal la instalación produce un 18 % más en junio y un 12 % menos en diciembre y enero.
- El modelo solo conoce la radiación horizontal. Como los días de mucha radiación son los de verano, que es cuando la instalación rinde menos por unidad, aprende que la producción crece con la radiación más despacio de lo que en realidad crece: un 13 % más despacio.
- En Alice Springs la radiación sube a lo largo de los años. El modelo espera por ello menos producción adicional de la que realmente llega, e interpreta el sobrante como una mejora de la instalación. Eso resta 0,2 puntos a la pérdida.

Comprobaciones: sin las fluctuaciones, todos los métodos dan 0,00 exacto; con las fluctuaciones desordenadas al azar, también. Y si a la regresión se le añade la época del año como variable, el sesgo baja de −0,24 a −0,09.

#### Qué añade la simulación de Yulara

En Yulara solo hay seis años de datos y la producción real se explica peor con la meteorología. La simulación lo refleja:

- **El resultado es mucho más incierto.** Entre una repetición y otra, la tasa varía con una desviación de 1,5 puntos, frente a 0,12 en Alice Springs. Una instalación simulada sin ninguna pérdida puede dar cualquier valor entre −3 y +3 %/año. Con seis años de datos no se puede medir una pérdida moderada.
- **El mismo sesgo, algo mayor:** el método se queda entre 0,3 y 0,4 puntos por debajo de la verdad.
- **Sin pérdida no hay alarmas:** la tasa supera el 3 %/año en 1 de 200 repeticiones y el 5 %/año en ninguna.
- **Una parada sí produce una alarma.** Simulamos una instalación que pierde solo un 0,5 %/año pero que pasa nueve meses produciendo al 30 %. En seis años de datos, eso da una tasa media de 4,1 %/año, y supera el 5 %/año en el 30 % de las repeticiones. Es justo lo que vimos en las instalaciones reales de Yulara (hallazgo 4), donde la parada fue más severa: seis meses prácticamente a cero.
- **El sensor con deriva infla la tasa** en unos 0,9 puntos por cada 1 % anual de deriva, algo más que en Alice Springs.

**Qué implica.**

- La validación sale bien en lo esencial y hay que contarla así: el método responde a la pérdida, no inventa alarmas y necesita el ajuste meteorológico.
- Hay que publicar también el sesgo de 0,2 puntos. Es un resultado negativo, pero pequeño y con causa conocida, y según nuestras reglas se publica.
- En las instalaciones reales de Alice Springs actúan dos errores de signo contrario: el del sensor infla la tasa (unos 0,3–0,4 puntos) y el de la estacionalidad la reduce (unos 0,2). No se compensan exactamente. Como estimación gruesa, las tasas de DS1 a DS5 podrían estar infladas entre 0,1 y 0,3 puntos.
- Los márgenes de error no recogen estos sesgos. En la simulación de Alice Springs, el margen robusto principal contiene el valor verdadero solo en el 35 % de las repeticiones con bosque aleatorio y en torno al 60 % con el modelo lineal; el más exigente, que se calcula con el modelo lineal, en el 84–89 %. Lo deseable sería el 95 %. Y con pérdida nula, el margen enviado afirma que hay pérdida o ganancia en el 86 % de las repeticiones. En Yulara, donde el ruido es mucho mayor que el sesgo, los márgenes funcionan mejor: el principal contiene la verdad en el 80–84 % de las repeticiones y el más exigente en el 97–98 %. Hay que ser prudentes al decir que una tasa pequeña es «significativa».
- Se puede intentar reducir el sesgo añadiendo la época del año al modelo. Es la decisión 3.

### Hallazgo 10. Cuántas tasas son fiables

**La objeción.** El revisor 2 dice que la clasificación de las instalaciones (estable, moderada, alarma) no sigue criterios coherentes.

**Qué hicimos.** Separar dos preguntas que el envío mezclaba: **cuánto** se pierde (magnitud) y **cuánto podemos fiarnos** de esa cifra (fiabilidad). Para que una tasa tenga fiabilidad alta debe cumplir cuatro condiciones, fijadas antes de ver los resultados:

1. La meteorología explica razonablemente la producción. El umbral es el mismo que usa el revisor en su crítica.
2. La tasa no cambia mucho al variar los modelos o la forma de dividir los años.
3. El margen de error robusto no incluye el cero.
4. Los datos se parecen más a una caída gradual que a un escalón.

**Qué salió.**

| Instalación | Enviada | Revisada | Margen robusto | Solo días de producción normal | Fiabilidad | Qué condición falla |
| --- | --- | --- | --- | --- | --- | --- |
| DS1 | 1,74 | 1,87 | 1,59 a 2,16 | 1,90 | Alta | |
| DS2 | 0,94 | 0,90 | 0,56 a 1,25 | 0,92 | Alta | |
| DS3 | 0,79 | 0,75 | 0,54 a 0,95 | 0,76 | Alta | |
| DS4 | 1,65 | 1,61 | 1,27 a 1,95 | 1,60 | Alta | |
| DS5 | 0,91 | 0,90 | 0,73 a 1,07 | 0,87 | Alta | |
| DS6 | 1,56 | 1,52 | 0,02 a 3,01 | 0,54 | Baja | 1 y 4 |
| DS7 | 18,63 | 17,84 | 13,28 a 22,40 | 17,91 | Baja | 1 |
| DS8 | 7,93 | 0,98 | −2,20 a 4,16 | 1,60 | Baja | 1, 3 y 4 |
| DS9 | 0,13 | 11,85 | 0,38 a 23,33 | 1,07 | Baja | 1 y 4 |
| DS10 | 15,60 | 15,35 | 12,73 a 17,98 | 15,32 | Baja | 1 |
| DS11 | 6,14 | 6,12 | 2,99 a 9,25 | 3,86 | Baja | 1 y 4 |
| DS12 | 2,09 | 2,11 | −0,01 a 4,22 | 2,09 | Baja | 1, 3 y 4 |
| DS13 | 2,51 | 2,52 | 0,63 a 4,40 | 1,02 | Baja | 1 y 4 |
| DS14 | 2,22 | 2,30 | 0,20 a 4,40 | 2,51 | Baja | 4 |
| DS15 | 15,35 | 15,44 | 9,99 a 20,89 | 1,15 | Baja | 1 y 4 |
| DS16 | 14,70 | 14,67 | 9,22 a 20,11 | 0,75 | Baja | 1 y 4 |
| DS17 | −2,60 | −2,34 | −4,57 a −0,12 | −1,99 | Baja | 4 |
| DS18 | 6,56 | 6,77 | −0,05 a 13,59 | 0,74 | Baja | 1, 3 y 4 |
| DS19 | 6,52 | 6,63 | 0,22 a 13,04 | 0,37 | Baja | 1 y 4 |
| DS20 | 5,36 | 5,59 | −0,73 a 11,92 | −0,59 | Baja | 1, 3 y 4 |
| DS21 | 12,41 | 7,44 | 1,44 a 13,44 | 0,76 | Baja | 1 y 4 |

*Actualización del 21 de diciembre:* esta tabla está en la unidad del envío. La tabla en la nueva unidad está en el apartado 6.3 y la clasificación, en el 6.5: la fiabilidad no cambia y las alarmas pasan de diez a ocho.

- **Solo DS1 a DS5 tienen fiabilidad alta.** Sus tasas van de 0,75 a 1,87 %/año.
- **Ninguna alarma tiene fiabilidad alta.** Es coherente con el hallazgo 4: son paradas y averías, que una tasa anual describe mal.
- La condición 2 (estabilidad ante cambios de modelo) la cumplen las 21. El método es estable; lo que falla en 16 instalaciones es que los datos no se prestan a resumirse en una tasa.
- **Un caso discutible: DS7 y DS10.** Son pérdidas reales y documentadas, y solo incumplen la condición 1. Pero la incumplen por una razón técnica: cuando la pérdida es muy grande, la meteorología sola no puede explicar la producción, por definición. Qué hacer con ellas es la decisión 4.

### Otras comprobaciones, en breve

Los revisores pedían probar la estabilidad de los resultados de varias maneras. En las cinco instalaciones fiables:

- Cambiar los modelos (cinco combinaciones): la tasa cambia 0,28 puntos de mediana.
- Dividir los años por años naturales completos en lugar de cinco bloques: menos de 0,05 puntos.
- Usar la fecha exacta en lugar del año: menos de 0,04 puntos.
- Añadir otras variables (días desde la última lluvia como indicador de suciedad, viento, humedad, radiación difusa): menos de 0,1 puntos, o no se pueden usar porque faltan datos. El sensor de viento de Alice Springs no tiene datos desde 2017 y el pluviómetro de Yulara prácticamente no registra lluvia.

Una comprobación que sí preocupa: **la tasa depende del periodo analizado.** Con los años 2011–2016, DS2 y DS3 dan −0,1 %/año, es decir, ninguna pérdida. Con 2013–2021 dan 1,4 y 1,1. Los dos saltos del sensor (2018 y 2019) caen en la segunda mitad. Es uno de los puntos débiles de la parte 5.

---

## Parte 3. Cómo queda el artículo

### Lo que se mantiene

- **La idea central.** El artículo enviado ya defendía que DML sirve como herramienta de diagnóstico, que señala instalaciones donde algo ocurre, y no como medida de la degradación física de los paneles. Los análisis nuevos apoyan esa idea.
- **El método y su configuración principal.**
- **18 de las 21 tasas**, que cambian menos de 0,8 puntos.
- **La coincidencia con el trabajo del congreso** en las cuatro instalaciones que compartían.

### Lo que cambia

| Aspecto | En el artículo enviado | En el artículo revisado |
| --- | --- | --- |
| Tres tasas | DS8 7,93; DS9 0,13; DS21 12,41 | DS8 0,98; DS9 11,85; DS21 7,44, explicando el defecto corregido |
| Las alarmas | «Pérdidas aparentes grandes», sin causa | Cada una con su causa: parada, avería o desconexión |
| El papel de DML | Se presenta como la novedad | Se explica qué hace cada paso y se reconoce que una regresión sencilla da tasas equivalentes en estos datos |
| Los márgenes de error | Estrechos | De 2 a 11 veces más anchos |
| La clasificación | Una etiqueta por instalación | Dos ejes, magnitud y fiabilidad; solo cinco instalaciones fiables |
| La validación | Coincidencia aproximada con el congreso | Pérdida añadida, simulación, método del congreso y RdTools en las 21 |
| Las limitaciones | Pocas variables explicativas | Además: sensor descalibrado, sesgo por estacionalidad y dependencia del periodo |

### Estado de la respuesta a cada observación

«Análisis hecho» significa que tenemos los números; el texto del artículo y de la carta está sin escribir en todos los casos.

| Quién | Observación | Estado | Respuesta que podemos dar |
| --- | --- | --- | --- |
| Revisor 1 | Pocas variables explicativas | Análisis hecho | Las variables disponibles apenas cambian las tasas fiables |
| Ambos | Márgenes de error sin autocorrelación | Análisis hecho | Hallazgo 6 |
| Ambos | Comparar con RdTools | Análisis hecho | Hallazgo 7 |
| Revisor 1 | Explicar las tasas extremas | Análisis hecho | Hallazgo 4. En Yulara falta la causa |
| Revisor 1 | Sensibilidad a los modelos | Análisis hecho | Era un problema de datos (hallazgo 2) |
| Revisor 1 | Acceso al código | Pendiente de tu decisión 5 | |
| Revisor 2 | El método no aporta nada | Análisis hecho | Hallazgo 5 |
| Revisor 2 | Resultados extraños en Yulara | Análisis hecho | Hallazgo 2 |
| Revisor 2 | La prueba de robustez no demuestra nada | Análisis hecho | Cinco combinaciones de modelos y varios conjuntos de variables |
| Revisor 2 | Los bloques no coinciden con años completos | Análisis hecho | Con años completos la tasa cambia menos de 0,05 puntos |
| Revisor 2 | 18 %/año es imposible; la caída no es lineal | Análisis hecho | Se le da la razón (hallazgo 4) |
| Revisor 2 | Falta validar con degradación conocida | Análisis hecho | Hallazgo 9 |
| Revisor 2 | Comparar con el congreso instalación a instalación | Análisis hecho | Hallazgo 7 |
| Revisor 2 | No se explica el YoY ni sus signos opuestos | Análisis hecho | Hallazgo 7 |
| Revisor 2 | Seguidores solares y radiación inadecuada | Hecho en parte | Datos de las instalaciones corregidos. La radiación en el plano de los paneles no es utilizable (faltan años) |
| Revisor 2 | La meteorología explica poco | Análisis hecho | Hallazgo 3, y la condición 1 de la clasificación |
| Revisor 2 | Clasificación incoherente | Análisis hecho | Hallazgo 10 |
| Revisor 2 | Tasas moderadas demasiado altas | Análisis hecho | Hallazgos 8 y 9 |
| Revisor 2 | Erratas (cuatro) | Corregidas en el texto | Habrá que rehacerlas con las cifras revisadas |
| Revisor 2 | Faltan detalles de la preparación de datos | Análisis hecho | Hallazgo 3 |
| Revisor 2 | Cómo se obtiene la tasa en el método del congreso | Hecho el 21 de diciembre | Confirmada con la figura 2 del artículo del congreso (apartado 6.2) |
| Revisor 2 | Parámetros de los modelos; uso de la librería DoubleML | Hecho en parte | La comprobación con la librería depende de tu decisión 6 |
| Revisor 2 | Justificar por qué se divide por la energía media | Análisis hecho | Hallazgo 4. Desde el 21 de diciembre la tasa se divide por la producción del principio (apartado 6.2) |
| Revisor 2 | Figuras | **Sin hacer** | Tenemos las gráficas de diagnóstico de cada instalación |
| Revisor 2 | Trabajos relacionados y referencias incompletas | Referencias comprobadas | Falta el texto |

---

## Parte 4. Las decisiones que dependen de ti

Las tres primeras bloquean la redacción del manuscrito. Las demás pueden esperar unos días.

### Decisión 1. ¿Contamos todo esto? Hay que acordarlo con los coautores

**Por qué hace falta decidir.** El artículo revisado tendría que decir tres cosas incómodas:

- que tres cifras del envío estaban mal por un defecto nuestro en la preparación de los datos;
- que solo cinco de las 21 instalaciones dan una tasa fiable;
- que, en estos datos, DML no mejora a una regresión sencilla.

**Opciones.**

- *Contarlo todo.* Es lo que recomiendo.
- *Contar solo lo que piden los revisores* y dejar fuera, por ejemplo, el sensor descalibrado o el sesgo de la simulación, que nadie ha pedido.

**Mi recomendación y por qué.** Contarlo todo. El revisor 2 ya sospechaba de los datos de Yulara y de la utilidad del método. Una respuesta que le dé la razón donde la tiene, lo demuestre con números y además aporte hallazgos que él no pidió es mucho más convincente que una defensa. Además, las reglas que fijamos al principio dicen que los resultados negativos se publican. El riesgo es que el artículo parezca decir «el método no sirve»; eso se trata en la decisión 2.

**Qué necesito.** Que lo hables con los coautores y me digas si hay acuerdo, o qué partes quieren tratar de otra manera. Este documento puede servirte para explicárselo.

*Decidido el 22 de diciembre: se cuenta todo (apartado 6.12).*

### Decisión 2. Cómo presentar el papel de DML

**Por qué hace falta decidir.** El título y el planteamiento del artículo giran en torno a DML. El hallazgo 5 muestra que una regresión sencilla da tasas casi iguales. Hay que decidir qué decimos que aporta el artículo.

| Opción | Qué diría el artículo | Ventaja | Riesgo |
| --- | --- | --- | --- |
| A | DML es el método; la regresión sencilla y el del congreso son comprobaciones que lo confirman | Mínimo cambio respecto al envío | El revisor 2 puede insistir en que la complejidad no se justifica |
| B | La aportación es el procedimiento completo de diagnóstico: descontar la meteorología, dividir los años en bloques, márgenes de error robustos y clasificación por fiabilidad. DML es una forma flexible de hacerlo, y se muestra que aquí la versión sencilla basta | Honesto y coherente con la idea de «herramienta de diagnóstico» | Resta protagonismo al método que da título al artículo |
| C | Cambiar el método principal a la regresión sencilla | Máxima simplicidad | Rompe con el envío. No lo recomiendo |

**Mi recomendación.** La B. Responde directamente a la objeción central del revisor sin renunciar al método, y es defendible con los números que tenemos.

*Actualización del 21 de diciembre:* has propuesto una orientación que va más allá de la B, pendiente de hablar con los coautores. Está en el apartado 6.6.

*Decidido el 22 de diciembre: se sigue esa orientación (apartado 6.12).*

### Decisión 3. Qué hacer con el sesgo de 0,2 puntos que ha mostrado la simulación

**Por qué hace falta decidir.** Es un resultado de hoy que no estaba previsto (hallazgo 9). El método se queda corto porque la relación entre radiación y producción cambia con la época del año, y el modelo no conoce la época del año.

**Opciones.**

- *Solo reconocerlo* como limitación, con la cifra de la simulación.
- *Hacer un análisis adicional*: añadir la época del año como variable y ver cuánto cambian las tasas, tanto en la simulación como en las 21 instalaciones reales. Es rápido de calcular.
- *Cambiar el método principal* para incluir siempre la época del año. No lo recomiendo: no es un error del envío sino una limitación, y nuestras reglas dicen que solo los errores cambian la versión principal.

**Mi recomendación.** La segunda. Si la aceptas, antes de calcular nada dejaré escrito en el plan exactamente qué variable se añade, para respetar la regla de fijar los criterios de antemano.

*22 de diciembre: el análisis adicional está hecho (apartado 6.10). Decidido ese mismo día: entra como comprobación, con la regresión y con la horquilla (apartado 6.12).*

### Decisión 4. Qué hacer con DS7 y DS10 en la clasificación

**Por qué hace falta decidir.** Son dos pérdidas reales, grandes y documentadas por el operador. Con las reglas actuales quedan como «fiabilidad baja», igual que las paradas de Yulara, solo porque incumplen la condición 1 (que la meteorología explique la producción). Pero cuando una instalación pierde más de la mitad de su producción, la meteorología sola no puede explicarla. Si en la cuenta se incluye también el paso del tiempo, el indicador es bueno en DS7 y DS10 y malo en las paradas de Yulara.

**Opciones.**

- *Dejar la regla como está.* Es lo más limpio: la regla se fijó de antemano y usa el umbral del propio revisor. DS7 y DS10 quedan como alarmas de fiabilidad baja y su causa se explica en el texto.
- *Mantener la regla y añadir ese segundo indicador como información*, sin cambiar la clasificación. Permite distinguir las dos pérdidas reales de las paradas.
- *Cambiar la regla.* No lo recomiendo: sería modificar un criterio después de ver el resultado.

**Mi recomendación.** La segunda.

### Decisión 5. Publicar el código

**Por qué hace falta decidir.** El revisor 1 pide acceso al código.

**Qué hay que decidir.** Si el repositorio se hace público; con qué contenido; y si se incluyen los resultados numéricos de la revisión, que hoy no están guardados en el control de versiones y se regeneran ejecutando los programas. Los datos originales son públicos pero ocupan 5,2 GB y no los redistribuiríamos: bastaría con indicar de dónde se descargan.

### Decisión 6. Instalar la librería DoubleML

**Por qué hace falta decidir.** El revisor pregunta si usamos la librería DoubleML. No la usamos: el método está programado directamente. Para reforzar la respuesta se puede comprobar que la librería da el mismo resultado. Eso exige instalarla en el entorno de trabajo, y no instalo nada sin tu permiso.

### Decisión 7. Cuánto contar del sensor descalibrado

**Por qué hace falta decidir.** Es un hallazgo importante pero ajeno a lo que pedían los revisores, y en parte se apoya en datos externos (el satélite).

**Mi propuesta.** En el artículo, la comprobación contra el sol teórico, presentada como una limitación de los datos de Alice Springs: solo usa los datos de la propia estación. En la carta o en el material suplementario, la comprobación contra el satélite y las tasas recalculadas.

**Alternativa.** Todo en el material suplementario y una sola frase en el artículo.

*22 de diciembre: la horquilla de la época del año usa las tasas con satélite, así que estas entran en el artículo. Queda decidir si en el cuerpo o en el suplemento (apartado 6.12).*

### Decisión 8. Plazo, extensión y quién escribe

- La carta de los revisores no indica fecha límite ni límite de páginas. La revisión añade al menos cinco tablas y dos figuras; hay que saber cuánto cabe en el artículo y cuánto va al suplemento.
- Puedo preparar el manuscrito revisado y la carta completos, o un borrador por secciones para que lo repartáis entre los coautores.

### Decisión 9. ¿Alguien conoce las plantas?

La parada de Yulara en 2020 no tiene causa documentada. Si algún coautor conoce las instalaciones o puede preguntar al operador, una confirmación convertiría «parada de causa desconocida» en un hecho comprobado. Sin ella, el artículo describirá lo que se observa y dejará la causa abierta.

### Asuntos menores de orden

- El archivo de instrucciones del proyecto (`CLAUDE.md`) no está guardado en el control de versiones y menciona un archivo que no existe.
- La carta de los revisores y el archivo comprimido del manuscrito están sueltos en la carpeta raíz.

---

## Parte 5. Puntos débiles y lo que falta

### Puntos débiles que un revisor atento podría encontrar

1. **Las tasas de las instalaciones fiables dependen del periodo.** DS2 y DS3 no muestran pérdida en 2011–2016 y sí en 2013–2021. Puede deberse a los saltos del sensor en 2018 y 2019, o a que la pérdida no es constante. No he comprobado todavía qué sale por periodos con el satélite; es rápido y recomiendo hacerlo antes de escribir. *Hecho el 22 de diciembre: no es el sensor; en DS1 a DS4 la pérdida no es constante (apartado 6.10).*
2. **En DS2, DS3 y DS5 la producción no baja.** La pérdida estimada sale por completo de descontar la subida de la radiación. Con el satélite sigue siendo positiva, pero el argumento descansa en la calidad de la medida de radiación.
3. **Dos sesgos de signo contrario** (sensor y estacionalidad) que solo podemos acotar, no eliminar.
4. **RdTools da menos pérdida que DML en DS4 y DS5** con los mismos años, sin explicación cerrada. *22 de diciembre: en DS5 la diferencia se cierra con el satélite; en DS4 sigue abierta (apartados 6.9 y 6.10).*
5. **Yulara tiene solo seis años de datos**, y con tan pocos el margen de error más exigente no dice casi nada.
6. **La simulación de Yulara pesará menos** que la de Alice Springs, porque la fórmula física explica peor la producción real de allí.
7. **No tenemos una medida fiable de la radiación en el plano de los paneles**, que sería la adecuada: empieza en 2013, tiene muchos huecos y falla en 2019.

### Lo que falta, por orden

1. **Hecho hoy:** la simulación ha terminado y sus resultados están en el plan y en este documento.
2. **Tú:** decisiones 1 a 4.
3. **Si las apruebas:** el análisis con la época del año (decisión 3) y la comprobación por periodos (punto débil 1). *Hechos el 22 de diciembre (apartado 6.10).*
4. **Escritura:** manuscrito revisado y carta de respuesta. Incluye rehacer todas las tablas con la versión revisada, las dos figuras nuevas, la tabla que compara enviada y revisada, la descripción de la preparación de datos, los trabajos relacionados y las referencias.
5. **Cabos sueltos:** las notas del operador anteriores a mayo de 2020 y la comprobación con la librería DoubleML si se instala. La fórmula del trabajo del congreso quedó confirmada el 21 de diciembre (apartado 6.2).
6. **Abierto el 21 de diciembre:** el trabajo del apartado 6.7. *Hecho entero el 22 de diciembre (apartados 6.9 y 6.10).*

---

## Parte 6. Actualización del 21 de diciembre de 2026: decisiones tomadas

Las partes 1 a 5 describen la situación del 18 de diciembre y no se han reescrito. Esta parte recoge lo que decidiste el 21 de diciembre y lo que cambia con ello. Donde una cifra de las partes anteriores queda afectada hay una nota que remite aquí.

### 6.1 Qué se ha decidido

| Decisión | En qué consiste |
| --- | --- |
| Dos cifras por instalación | Cada instalación se presenta con dos tasas: la calculada con todos los días y la calculada solo con los días de producción normal |
| Nueva unidad de la tasa | La pérdida anual se divide por la producción del principio del periodo, no por la producción media de todo el periodo |
| Umbral de alarma | Se mantiene en 5 %/año y se aplica a la tasa en la nueva unidad |
| Orientación del artículo | Propuesta tuya, pendiente de hablar con los coautores: el artículo deja de girar en torno a DML (apartado 6.6) |

**Las cuatro son provisionales.** Se toman para poder avanzar y quedan abiertas a cambio si el resultado final del artículo no convence. El apartado 6.8 explica qué está guardado para poder volver atrás.

### 6.2 Qué cambia con la nueva unidad

Una tasa es una pérdida anual dividida por una producción de referencia. El envío dividía por la producción media de todo el periodo. Ahora se divide por la producción que tenía la instalación al principio, que en el plan se llama *nivel inicial*.

**Un ejemplo con DS7.** La instalación pierde 13,6 kWh al día cada año. Su producción media en el periodo es de 76,2 kWh al día, y su producción al principio era de 144,0.

- Dividiendo por la media: 13,6 / 76,2 = 17,84 %/año. Es la cifra en la unidad del envío.
- Dividiendo por el principio: 13,6 / 144,0 = 9,45 %/año. Es la cifra en la nueva unidad.

La pérdida es la misma; solo cambia con qué se compara. Cuando una instalación pierde mucho, su media queda muy por debajo de lo que producía al principio, y dividir por la media infla la tasa. Cuando pierde poco, las dos referencias casi coinciden: DS1 pasa de 1,87 a 1,71.

**Por qué se cambia.**

- Es la referencia que usan RdTools y el método del congreso. Con la misma unidad, las cifras de los cuatro métodos se pueden comparar directamente.
- Responde a dos observaciones del revisor 2: la que pide justificar la división por la energía media y la que llama imposible al 18 %/año de DS7. Parte de ese 18 % era la unidad. El 9,45 sigue sin ser degradación de paneles, y el artículo lo seguirá diciendo.

**Qué no cambia.** El método, la pendiente que estima y el orden de las instalaciones. El paso de una unidad a otra es una fórmula exacta, sin recalcular nada. La cifra en la unidad del envío se conserva en la tabla que compara lo enviado con lo revisado.

**La fórmula del método del congreso queda confirmada.** Estaba pendiente (parte 3). La figura 2 del artículo del congreso rotula la pérdida anual en kWh y en porcentaje, y el cociente entre ambas coincide con el valor de la recta en el primer año. El método del congreso ya dividía por el nivel inicial.

### 6.3 Las 21 instalaciones en la nueva unidad

Todas las tasas en %/año. La primera columna es la versión revisada en la unidad del envío, para comparar. Las demás están en la nueva unidad.

| Instalación | Unidad del envío | DML, todos los días | Regresión sencilla | Método del congreso | DML, solo días de producción normal | RdTools | Alarma | Fiabilidad |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| DS1 | 1,87 | 1,71 | 1,72 | 1,76 | 1,73 | 1,83 | | Alta |
| DS2 | 0,90 | 0,86 | 0,86 | 0,90 | 0,88 | 0,84 | | Alta |
| DS3 | 0,75 | 0,72 | 0,72 | 0,77 | 0,73 | 0,88 | | Alta |
| DS4 | 1,61 | 1,49 | 1,46 | 1,52 | 1,48 | 1,00 | | Alta |
| DS5 | 0,90 | 0,86 | 0,81 | 0,88 | 0,83 | 0,55 | | Alta |
| DS6 | 1,52 | 1,41 | 1,51 | 1,58 | 0,53 | 0,36 | | Baja |
| DS7 | 17,84 | 9,45 | 9,46 | 9,41 | 9,48 | 5,85 | Sí | Baja |
| DS8 | 0,98 | 0,93 | 0,96 | 1,76 | 1,48 | 1,34 | | Baja |
| DS9 | 11,85 | 7,46 | 7,11 | 6,93 | 1,04 | −8,60 | Sí | Baja |
| DS10 | 15,35 | 10,00 | 10,04 | 10,04 | 9,99 | 1,31 | Sí | Baja |
| DS11 | 6,12 | 4,69 | 4,66 | 4,67 | 3,29 | 1,12 | | Baja |
| DS12 | 2,11 | 1,96 | 2,00 | 2,13 | 1,95 | 2,31 | | Baja |
| DS13 | 2,52 | 2,24 | 2,17 | 2,26 | 0,97 | 1,68 | | Baja |
| DS14 | 2,30 | 2,06 | 1,93 | 2,03 | 2,23 | 5,39 | | Baja |
| DS15 | 15,44 | 10,98 | 10,56 | 13,46 | 1,13 | 1,30 | Sí | Baja |
| DS16 | 14,67 | 10,59 | 10,23 | 13,09 | 0,74 | 1,46 | Sí | Baja |
| DS17 | −2,34 | −2,50 | −2,78 | −2,12 | −2,10 | 0,20 | | Baja |
| DS18 | 6,77 | 5,77 | 5,83 | 1,44 | 0,73 | 1,31 | Sí | Baja |
| DS19 | 6,63 | 5,65 | 5,47 | 7,29 | 0,37 | 0,72 | Sí | Baja |
| DS20 | 5,59 | 4,88 | 4,72 | 6,74 | −0,60 | −0,39 | | Baja |
| DS21 | 7,44 | 6,22 | 6,05 | 7,59 | 0,75 | 0,95 | Sí | Baja |

Dos avisos para leer la tabla:

- **No todos los métodos usan los mismos años.** En Yulara el método del congreso usa 2017–2021 y DML 2016–2021; en DS18, además, el del congreso no usa 2020. Por eso sus cifras de Yulara no se pueden comparar todavía con las de DML. RdTools usa 2013–2021 sin 2019 en Alice Springs.
- **La columna de alarma** aplica el umbral de 5 %/año a la tercera columna (DML con todos los días).

### 6.4 Qué se lee en la tabla

- **En Alice Springs los tres métodos propios coinciden también en las alarmas.** DS7 da 9,45, 9,46 y 9,41; DS10 da 10,00, 10,04 y 10,04. El hallazgo 7 decía que DML y el método del congreso se separaban en las alarmas: esa separación era solo la unidad. Con los mismos años difieren menos de 0,2 puntos, salvo en DS9 (0,53).
- **Las dos cifras distinguen tres situaciones:**
  - *Paradas.* La tasa cae al quedarse con los días de producción normal. Es el caso de Yulara y de DS9: DS15 pasa de 10,98 a 1,13.
  - *Pérdida de capacidad sin paradas.* La tasa no cambia, porque la instalación produce todos los días, pero menos. Es el caso de DS7 y DS10.
  - *Pérdida gradual.* La tasa tampoco cambia y es pequeña. Es el caso de DS1 a DS5.
- **RdTools se parece a la segunda cifra en Yulara**, como ya decía el hallazgo 7. En cambio, no ve la pérdida de DS10: da 1,31 donde nuestros métodos dan 10. Es el único caso limpio en que RdTools no detecta una pérdida real y documentada. La causa está en el apartado 6.9.
- **La regresión sencilla sigue dando lo mismo que DML.** Difieren menos de 0,2 puntos en Alice Springs, salvo en DS9, y hasta 0,42 en Yulara.

Tres cautelas:

- **La diferencia entre las dos cifras es orientativa.** No es un reparto exacto entre «paradas» y «resto», porque cada cifra se refiere al nivel inicial de su propio cálculo.
- **En DS9 y DS14 la segunda cifra se apoya en pocos días:** 1.136 de 3.979 y 2.211 de 3.794.
- **Los márgenes de error de RdTools que tenemos no son comparables con los nuestros.** RdTools da por defecto un margen del 68 %, calculado sin tener en cuenta que los días consecutivos se parecen. Los nuestros son del 95 % y sí lo tienen en cuenta. Las tasas de RdTools no cambian por esto; lo que no se puede decir es que una tasa nuestra «cae fuera del margen de RdTools».

### 6.5 La clasificación en la nueva unidad

Se han aplicado las mismas reglas del hallazgo 10 a las tasas en la nueva unidad. Las reglas de esta aplicación se escribieron en el plan antes de recalcular.

| Umbral (%/año) | Alarmas en la nueva unidad | Alarmas en la unidad del envío | Instalaciones que dejan de ser alarma |
| --- | --- | --- | --- |
| 3 | 10 | 10 | Ninguna |
| 5 | 8 | 10 | DS11 (4,69) y DS20 (4,88) |
| 7 | 5 | 6 | DS21 (6,22) |

- **Con el umbral de 5 %/año quedan ocho alarmas:** DS7, DS9, DS10, DS15, DS16, DS18, DS19 y DS21.
- **La fiabilidad no cambia en ninguna instalación.** Sigue siendo alta solo en DS1 a DS5, ahora con tasas de 0,72 a 1,71 %/año. Ninguna alarma tiene fiabilidad alta.
- Los márgenes de error robustos incluyen el cero en las mismas cuatro instalaciones (DS8, DS12, DS18 y DS20). En DS7 el margen va de 8,00 a 10,59 y en DS10 de 8,82 a 11,05.

### 6.6 La orientación que propones para el artículo

Es una propuesta tuya del 21 de diciembre. No está acordada con los coautores.

- **El objeto del artículo pasa de DML a un esquema general.** El esquema consiste en descontar la meteorología y medir cuánto baja la producción con el tiempo. Se aplica con tres métodos: el del congreso, DML y la regresión sencilla. La comparación entre los tres es un resultado del artículo, y lo esperado es que la regresión sencilla baste en estos datos.
- **Frente a RdTools, el esquema mide otra cosa.** RdTools mide cuánto rinden los paneles cuando la instalación funciona. El esquema mide cuánta energía deja de entregar la planta, incluidas paradas y averías.

Cómo afecta a las decisiones de la parte 4:

- **Decisión 1 (acuerdo con los coautores).** Pesa más que antes: el cambio de orientación afecta al título y al planteamiento.
- **Decisión 2 (papel de DML).** La propuesta va más allá de la opción B y se acerca a la C. DML no desaparece: queda como uno de los tres métodos.
- **Decisiones 3 a 9.** Siguen abiertas, sin cambios.

### 6.7 Trabajo que abre

Los seis puntos están hechos. Los resultados de los cuatro primeros están en el apartado 6.9 y los de los dos últimos en el 6.10.

1. **Los tres métodos sobre los mismos años en Yulara**, para poder comparar el del congreso con DML y con la regresión.
2. **La simulación en la nueva unidad y con el método del congreso.** La simulación del hallazgo 9 solo probó DML y la regresión, y sus pérdidas verdaderas están expresadas en la unidad del envío.
3. **Márgenes de error de RdTools al 95 %** y teniendo en cuenta el parecido entre días consecutivos, para poder compararlos con los nuestros.
4. **DML con la radiación del satélite sobre los años de RdTools.** Sirve para saber si la diferencia de 0,5 puntos entre DML y RdTools en DS1 a DS5 se debe al sensor descalibrado. Es una hipótesis sin comprobar.
5. **Situar la regresión sencilla frente a los métodos de regresión ya publicados.** El revisor 2 pide citarlos, y con la nueva orientación hay que explicar en qué se diferencia la nuestra.
6. **Una prueba con pérdida conocida para RdTools.**

### 6.8 Qué significa que las decisiones sean provisionales

Lo necesario para volver atrás ya está guardado:

- Las tasas están calculadas en las dos unidades.
- La clasificación está guardada en las dos unidades.
- El umbral se informa siempre junto con lo que sale con 3 y con 7.

Las cuatro decisiones no pesan igual si se revisan:

- **Cambiar la unidad o la presentación en dos cifras** solo cambia cómo se expresa el resultado.
- **Cambiar el umbral** cambia qué instalaciones se llaman alarma. Hacerlo después de ver el resultado choca con la regla de fijar los criterios de antemano (apartado 1.5). Si se cambia, se anota en el plan la fecha y el motivo, y el artículo lo dice.

Hay que decir también que ni la unidad ni el umbral se fijaron a ciegas: las tasas en las dos unidades ya estaban calculadas cuando se eligió. La unidad se elige por ser la de RdTools y la del método del congreso, no por las tasas que produce.

### 6.9 Resultados de los cuatro primeros análisis

Se lanzaron el mismo 21 de diciembre, con sus reglas escritas en el plan antes de ejecutar. Todas las tasas van en la nueva unidad.

#### Los tres métodos sobre los mismos días y años

Hasta ahora el método del congreso usaba su propia preparación de datos y sus propios años. Ahora se ha aplicado a los mismos días que DML y la regresión.

| Instalación | Años | DML | Regresión sencilla | Método del congreso |
| --- | --- | --- | --- | --- |
| DS1 | 2011–2021 | 1,71 | 1,72 | 1,77 |
| DS7 | 2011–2021 | 9,45 | 9,46 | 9,41 |
| DS8 | 2011–2021 | 0,93 | 0,96 | 0,98 |
| DS10 | 2014–2021 | 10,00 | 10,04 | 10,06 |
| DS15 | 2017–2021 | 13,99 | 13,82 | 13,58 |
| DS19 | 2017–2021 | 6,95 | 6,89 | 7,44 |

- **En Alice Springs coinciden.** El método del congreso difiere de DML 0,25 puntos como mucho, salvo en DS9 (0,47). En DS1 a DS5 no pasa de 0,10.
- **La diferencia de DS8 era de datos.** La corrida anterior del método del congreso daba 1,76 frente a 0,93 de DML. Sobre los mismos días da 0,98.
- **En Yulara coinciden en el orden de magnitud.** Entre 0,35 y 0,51 puntos de diferencia en cinco instalaciones, sobre tasas de 6 a 14 %/año. La separación de la tabla del apartado 6.3 (DS15: 13,46 frente a 10,98) era de años: sin 2016, los tres dan entre 13,6 y 14,0.
- **Dos casos se separan más:** DS17 (hasta 1,5 puntos, con el mismo signo) y DS18 cuando se usan los seis años (7,80 frente a 5,77).
- **En Yulara pesa más qué años se usan que el método.** DML da 11,0 en DS15 con seis años y 14,0 con cinco. Es una consecuencia de tener pocos años y una parada dentro.

#### La simulación con el método del congreso

Se aplicó a las mismas 3.200 instalaciones simuladas del hallazgo 9, cuyos resultados se han pasado además a la nueva unidad.

- **El método del congreso encuentra la pérdida impuesta igual que los otros dos.** Con una pérdida impuesta de 1 %/año en Alice Springs da 0,83; DML da 0,79 y la regresión 0,80. Los tres se quedan unos 0,2 puntos cortos, por la razón explicada en el hallazgo 9.
- **No inventa alarmas en Alice Springs:** ninguna repetición supera el 3 %/año.
- **En Yulara es algo más ruidoso que DML**, y con la regla del congreso de usar solo años con 300 días se queda en cinco años: sin ninguna pérdida, una de cada veinte repeticiones supera el 3 %/año.
- **La simulación dice cuánto pueden diferir los métodos sin que haya nada detrás.** Sobre la misma instalación simulada, el método del congreso y DML difieren 0,06 puntos de mediana en Alice Springs y 0,69 en Yulara. Las diferencias reales de Yulara caben en ese ruido, salvo la de DS18.

#### Los márgenes de error de RdTools

- **Los que da por defecto son muy estrechos:** 0,29 puntos de anchura mediana. Son del 68 % y no tienen en cuenta el parecido entre días consecutivos.
- **Con su propio método para tenerlo en cuenta, al 95 %, pasan a 3,09 puntos.**
- **Con ese margen, RdTools no puede afirmar que haya pérdida en 14 de las 21 instalaciones.** Lo afirma en DS1 a DS4, DS7, DS15 y DS16.
- **Ese margen contiene nuestra tasa con días de producción normal en 18 de las 21.** Quedan fuera DS4, DS7 y DS10.
- **DS9 no se puede interpretar con RdTools.** La instalación apenas produce durante varios años y su tasa de −8,60 no mide rendimiento.

#### DML con satélite frente a RdTools

- **En DS1 a DS5, DML queda de media 0,41 puntos por encima de RdTools** sobre los mismos años. La cifra de 0,5 del hallazgo 7 mezclaba unidades.
- **Con la radiación del satélite la diferencia media baja a 0,17.** En DS1, DS3 y DS5 queda en 0,10 o menos, en DS2 en 0,23 y en DS4 en 0,62.
- **El sensor descalibrado explica algo más de la mitad de la diferencia.** La de DS4 sigue sin explicación.

#### Corrección: por qué RdTools no ve las alarmas

El hallazgo 7 decía que RdTools descarta los periodos anómalos y por eso no ve las paradas. Los datos de la corrida muestran que no es así.

- **RdTools no descarta la parada de Yulara.** En DS15, el año 2020 tiene 354 días válidos dentro de su serie, con un rendimiento mediano de 0,013 (lo normal es alrededor de 0,9).
- **En DS10, su serie cae de 1,20 en 2016 a 0,44 en 2020.**
- **Lo que no refleja la pérdida es su forma de resumirla.** RdTools compara cada día con el mismo día del año anterior y se queda con la mediana de todas esas comparaciones. Una caída concentrada en uno o dos años afecta a pocas comparaciones y la mediana no se mueve. En DS10, solo 333 de las 968 comparaciones recogen la caída.
- **Una recta ajustada a esa misma serie de RdTools da tasas como las nuestras:** 10,3 en DS7, 8,2 en DS10 y 9,3 en DS15, frente a 10,1, 9,6 y 11,0 de DML sobre los mismos años. Este contraste lo añadí después de ver el resultado, así que es exploratorio.

La lectura práctica se mantiene: RdTools resume el cambio típico de un año al siguiente, y nuestro esquema mide toda la energía que deja de entregarse. Lo que cambia es la explicación, que ya no puede ser «RdTools filtra las paradas».

#### Qué implica para la orientación que propones

- **Apoya la primera parte.** Los tres métodos dan lo mismo sobre los mismos datos, en las instalaciones reales y en la simulación. La regresión sencilla basta en estos datos.
- **Obliga a precisar la segunda.** La diferencia con RdTools no está en qué datos mira cada uno, sino en cómo los resume: una mediana de cambios anuales frente a la pendiente de una recta.
- **Añade una cautela.** En Yulara, con cinco o seis años y una parada dentro, la tasa cambia varios puntos según los años que se usen, con cualquier método.

### 6.10 Resultados de los análisis que quedaban (22 de diciembre)

Me pediste seguir con lo que quedaba. Lo entendí como visto bueno para ejecutar también los dos análisis que esperaban tu decisión: la época del año (decisión 3) y la prueba de RdTools con pérdida conocida. Ejecutarlos no compromete nada: el método principal no cambia y qué entra en el artículo sigue siendo decisión tuya.

Las reglas de cada análisis se escribieron en el plan antes de calcular. Hay una salvedad: al probar el programa de la época del año vi dos resultados sueltos antes de escribir la tabla de reglas. No cambié nada después, y el plan lo dice.

#### La tasa depende del periodo, y no es por el sensor

Era el primer punto débil de la parte 5: DS2 y DS3 no mostraban pérdida en 2011–2016 y sí en 2013–2021. La sospecha era el sensor descalibrado. Se ha repetido el cálculo por periodos con la radiación del satélite, que no depende del sensor.

| Instalación | 2011–2016 | 2016–2021 | 2011–2021 |
| --- | --- | --- | --- |
| DS1 | 0,39 | 1,96 | 1,47 |
| DS2 | −0,38 | 1,38 | 0,59 |
| DS3 | −0,38 | 0,78 | 0,44 |
| DS4 | 0,24 | 2,39 | 1,20 |
| DS5 | 0,57 | 0,60 | 0,55 |

Tasas de DML con la radiación del satélite, en %/año.

- **El satélite no acerca los periodos.** Baja todas las tasas entre 0,2 y 0,4 puntos, pero la distancia entre la primera mitad y la segunda sigue igual.
- **Tampoco es ruido.** En la simulación con una pérdida constante, dos periodos como estos difieren menos de 0,7 puntos en el 95 % de los casos y 1,04 como mucho. En DS1 a DS4 difieren entre 1,05 y 1,38.
- **En DS1 a DS4 la pérdida no es constante.** Hasta 2016 es prácticamente nula y después está entre 0,8 y 2,4 %/año. La cifra de los once años es el promedio de dos tramos distintos.
- **DS5 es la única estable:** entre 0,4 y 0,6 %/año en cualquier periodo.
- **La causa no está identificada.** DS5 comparte emplazamiento y estación meteorológica con las otras cuatro y no muestra el cambio, así que parece estar en las propias instalaciones y no en la medida de la radiación. Es una lectura mía, sin comprobar.

Qué implica: de las cinco instalaciones fiables, solo en DS5 tiene sentido dar una tasa anual única. En las otras cuatro hay que dar la tasa con su periodo y decir que la pérdida se concentra en la segunda mitad.

#### RdTools con una pérdida conocida

Hasta ahora comparábamos RdTools con nuestros métodos sin saber cuál acertaba. Se han hecho dos pruebas en las que la pérdida verdadera se conoce.

**Primera prueba: en la simulación.** Se aplicó el cálculo de RdTools (la mediana de los cambios de un año al siguiente) a las 3.200 instalaciones simuladas. Es el mejor caso posible para RdTools, porque se le da hecho el descuento de la meteorología.

| Caso simulado, Alice Springs | Pérdida total | Cálculo de RdTools | DML |
| --- | --- | --- | --- |
| Sin pérdida | 0,00 | 0,00 | −0,23 |
| Pérdida de 1 %/año | 1,01 | 1,00 | 0,79 |
| Nueve meses produciendo al 30 % | 1,19 | 0,51 | 0,98 |
| Caída brusca del 15 % | 2,00 | 0,38 | 1,77 |
| Sensor que lee un 1 % más cada año | 0,00 | 0,90 | 0,41 |

- **Con una pérdida constante, el cálculo de RdTools es mejor que los nuestros.** Acierta sin quedarse corto y varía menos de una repetición a otra, hasta tres veces menos en Yulara. Compara cada día con el mismo día del año siguiente, y eso elimina el efecto de la época del año que sesga a los nuestros.
- **Con una parada, mide lo que pierde la instalación cuando funciona, no lo que deja de entregar.** En el caso de la parada da 0,51, que es la pérdida gradual que había por debajo (0,50), y no 1,19.
- **De una caída brusca recoge una parte pequeña:** 0,38 de 2,00.
- **Un sensor descalibrado le afecta más que a los nuestros:** 0,90 frente a 0,41.

**Segunda prueba: en los datos reales, con el programa RdTools completo.** A cinco instalaciones (DS1 a DS4 y DS17) se les quitó producción de forma conocida y se repitió todo el cálculo, con RdTools y con nuestros tres métodos.

| Pérdida añadida a DS1–DS4 | Lo que sube RdTools | Lo que sube DML |
| --- | --- | --- |
| 1 %/año | 0,85 a 0,96 | 0,84 a 0,93 |
| Caída brusca del 15 % | 0,74 a 1,14 | 1,96 a 2,15 |
| 270 días produciendo al 30 % | 0,40 a 0,59 | 0,78 a 0,82 |
| Parada total de junio a noviembre de 2020 | −0,44 a −0,34 | 2,47 a 2,74 |

- **A una pérdida gradual, RdTools responde igual que nuestros métodos.**
- **De una caída brusca o de una parada parcial recoge más o menos la mitad.**
- **Una parada total como la de Yulara la lee al revés:** su tasa baja, como si la instalación hubiera mejorado. Mi explicación, coherente con los datos pero no comprobada día a día: RdTools no usa 2019 en estas instalaciones, así que solo compara los meses de la parada con los mismos meses de 2021, cuando la producción ya se ha recuperado.
- En DS17 RdTools responde más, pero allí su cálculo es muy poco preciso.

Esto corrige en parte lo que dije en el apartado 6.9. RdTools no ignora del todo las pérdidas concentradas: recoge una parte, que depende de cuántas comparaciones entre años toca la pérdida y de qué años le faltan.

#### Añadir la época del año al cálculo (decisión 3)

El hallazgo 9 mostró que nuestros métodos se quedan unos 0,2 puntos cortos, porque la relación entre radiación y producción cambia a lo largo del año y el modelo no sabe en qué época cae cada día. La decisión 3 preguntaba qué hacer. Se ha probado a decírselo: se añaden al cálculo dos variables que indican el momento del año. Se ha hecho en la simulación y en las 21 instalaciones. El método principal no cambia; esto es una comprobación aparte.

| Caso simulado, Alice Springs | Pérdida total | Regresión: sin y con época | DML: sin y con época |
| --- | --- | --- | --- |
| Sin pérdida | 0,00 | −0,23 y −0,07 | −0,23 y −0,01 |
| Pérdida de 1 %/año | 1,01 | 0,80 y 0,94 | 0,79 y 0,96 |
| Caída brusca del 15 % | 2,00 | 1,81 y 1,95 | 1,77 y 1,88 |
| Nueve meses produciendo al 30 % | 1,19 | 0,94 y 1,10 | 0,98 y 1,48 |
| Sensor que lee un 1 % más cada año | 0,00 | 0,58 y 0,80 | 0,41 y 0,79 |

En la simulación:

- **Con una pérdida constante, el defecto casi desaparece.** Pasa de unos 0,2 puntos a menos de 0,07, sin que el resultado se vuelva más variable. Se cumple el criterio escrito de antemano, que era reducirlo a menos de la mitad.
- **Con un sensor descalibrado, empeora.** Los dos errores iban en sentido contrario y se compensaban en parte. Al quitar uno, el otro queda entero: sin pérdida alguna, DML pasa de 0,41 a 0,79.
- **Con una parada, DML se pasa de largo:** da 1,48 cuando la pérdida es 1,19. La regresión sencilla no (1,10).
- **En Yulara no arregla nada** que se distinga del ruido de tener solo seis años.

En las 21 instalaciones:

- **Ninguna cambia de lado respecto al umbral.** Las ocho alarmas son las mismas con y sin época del año.
- **En las cinco fiables, la regresión sube lo que predice la simulación:** entre 0,11 y 0,14 puntos.
- **DML apenas se mueve** (entre −0,04 y 0,07), cuando la simulación predice que suba unos 0,2. No sé por qué.
- **DML con época del año es inestable donde hay paradas,** igual que en la simulación: DS8 pasa de 0,93 a 1,27, DS9 de 7,46 a 8,87 y DS14 de 2,06 a 2,72. La regresión casi no cambia en las dos primeras (0,01 y 0,05 puntos) y sube 0,31 en DS14.

Como en Alice Springs el sensor está descalibrado, añadir la época del año con la radiación de la estación quita un error y deja al descubierto el otro. La cifra que no tiene ninguno de los dos errores conocidos es la que usa el satélite y la época del año:

| Instalación | Cifra principal (DML, estación) | Regresión con satélite y época del año | Horquilla de DML en las cuatro variantes |
| --- | --- | --- | --- |
| DS1 | 1,71 | 1,60 | 1,47 a 1,72 |
| DS2 | 0,86 | 0,73 | 0,59 a 0,94 |
| DS3 | 0,72 | 0,57 | 0,44 a 0,72 |
| DS4 | 1,49 | 1,34 | 1,20 a 1,50 |
| DS5 | 0,86 | 0,68 | 0,55 a 0,86 |

Las cuatro variantes son: estación o satélite, con o sin época del año. Ninguna cambia el signo de la pérdida. La horquilla es de unos 0,3 puntos. Hay un supuesto sin comprobar: que el defecto de la época del año sea igual con el satélite que con la estación, porque la simulación no se ha hecho con el satélite.

**Mi recomendación para la decisión 3.** Contarlo en el artículo como comprobación, hecha con la regresión sencilla y no con DML, y dar para DS1 a DS5 la horquilla de la tabla junto a la cifra principal. No usarlo para corregir la cifra principal.

#### Por qué DS18 se separaba

En el apartado 6.9 quedó sin explicar que en DS18 el método del congreso diera 7,80 y DML 5,77.

- **A DS18 le faltan datos del 21 de febrero al 31 de mayo de 2020,** justo antes de la parada. Es la única instalación de Yulara con ese hueco.
- **El método del congreso cuenta cada año por igual; DML y la regresión cuentan cada día.** Con el hueco, el año de la parada pesa menos en DML y en la regresión.
- **Si se hace que cada año pese lo mismo, la regresión sube de 5,83 a 6,87** y la distancia baja de 2,0 a 0,9 puntos, que es la que tienen DS19, DS20 y DS21 y cabe en el ruido de la simulación.
- **DS17 sigue sin explicación:** el peso de los años no cambia nada allí.

#### Cómo encaja la regresión entre los métodos publicados

Un asistente leyó las fuentes y anotó la página de cada dato. Yo comprobé en los documentos originales tres de los datos que más pesan. El detalle está en `revision_igpl/resultados/wp8_manuscrito/metodos_regresion_publicados.md`.

- **Los métodos publicados trabajan en dos pasos:** primero corrigen la producción por la meteorología y después miran la tendencia de lo que queda. Nuestra regresión lo hace en un paso. No hemos encontrado ningún trabajo que haga lo mismo con energía diaria, aunque no haberlo encontrado no prueba que no exista.
- **Los parientes más cercanos** son un método llamado XbX, que usa las mismas variables que nosotros pero en dos pasos, y un estudio de 411 plantas de Estados Unidos (Bolinger y otros, 2020) que incluye la edad y la meteorología en la misma ecuación, pero con datos anuales y solo para conjuntos de plantas.
- **La nueva unidad de la tasa es la habitual.** El informe internacional de referencia (IEA, 2021) divide la pérdida anual por el nivel inicial, igual que hemos decidido hacer. La unidad del envío no aparece en ninguna de las fuentes leídas.
- **Las tasas publicadas quitan las paradas antes de calcular.** Así que nuestra cifra con días de producción normal es la comparable con las publicadas, y la cifra con todos los días mide algo distinto. El precedente de una tasa con las paradas dentro es el estudio de Bolinger, que por eso obtiene pérdidas mayores (1,2 a 1,3 %/año frente a 0,75).
- **Valores publicados:** en una flota de 4.915 inversores la pérdida mediana es de 0,75 %/año y solo uno de cada diez supera 1,90. El umbral de alarma de 5 %/año queda muy por encima de eso, lo que ayuda a defenderlo como aviso de un problema de funcionamiento y no de degradación.
- **No hemos encontrado ningún trabajo que use DML para medir degradación.**
- Falta leer el texto completo de cuatro de las fuentes, de las que solo se vio el resumen.

### 6.11 Qué implican estos resultados y qué queda

Para la orientación que propones (apartado 6.6):

- **La primera parte sale reforzada.** La regresión sencilla da lo mismo que DML y que el método del congreso, y al añadir la época del año se comporta mejor que DML.
- **La segunda parte hay que formularla con cuidado.** Para medir una degradación constante, el cálculo de RdTools es mejor que los nuestros: no se queda corto y es igual de preciso o más. No podemos decir que medimos mejor. Lo que sí podemos decir es que medimos otra cosa: toda la energía que la instalación deja de entregar, incluidas caídas bruscas y paradas, que RdTools recoge a medias o no recoge.
- **Las tasas de las cinco instalaciones fiables necesitan más contexto del que tenían.** En DS1 a DS4 la pérdida se concentra después de 2016, y según se use estación o satélite y se añada o no la época del año, la cifra se mueve unos 0,3 puntos. El signo no cambia en ningún caso.
- **La unidad y el umbral elegidos el día 21 tienen respaldo en lo publicado.** La unidad es la del informe internacional de referencia, y 5 %/año queda muy por encima de lo que pierde una instalación que solo se degrada.

Lo que queda:

1. **Análisis previstos: ninguno.** Todo lo que estaba en la lista está hecho y anotado en el plan.
2. **Preguntas sin respuesta,** que se pueden dejar dichas como tales en el artículo:
   - qué cambió hacia 2016 en DS1 a DS4;
   - por qué DML da unos 0,6 puntos más que RdTools en DS4;
   - por qué en DS17 el método del congreso se separa de los otros dos;
   - por qué DML no reacciona a la época del año en los datos reales como en la simulación;
   - por qué una parada total baja la tasa de RdTools (tengo una explicación, sin comprobar).
3. **Lecturas pendientes:** el texto completo de cuatro fuentes y el contraste de las ecuaciones que se vayan a citar.
4. **Tus decisiones.** La 1 (acuerdo con los coautores, incluida la orientación) sigue siendo la que bloquea la escritura. La 3 ya tiene resultados y mi recomendación está en el apartado 6.10. Las demás no cambian. *Las decisiones 1 y 3 se tomaron ese mismo día: apartado 6.12.*
5. **Escritura:** manuscrito revisado y carta de respuesta, sin empezar.

### 6.12 Decisiones del 22 de diciembre

| Decisión | Qué has decidido |
| --- | --- |
| 1. Qué se cuenta | Todo lo encontrado, también lo que los revisores no pidieron |
| 1 y 2. Orientación | La que propusiste el día 21 (apartado 6.6): un esquema con tres métodos, y DML como uno de ellos |
| 3. Época del año | Entra como comprobación, hecha con la regresión, y con la horquilla de DS1 a DS5 junto a la cifra principal |

Lo que se sigue de ellas:

- **La cifra principal no cambia.** La época del año y el satélite acompañan a la cifra, no la sustituyen.
- **La comparación con RdTools se formula como «medimos otra cosa».** No como «medimos mejor»: para una degradación constante, el cálculo de RdTools es mejor (apartado 6.10).
- **La decisión 7 (sensor) queda resuelta en parte.** La horquilla usa las tasas con satélite, así que el sensor descalibrado y el satélite entran en el artículo. Falta decidir si en el cuerpo o en el material suplementario.
- **Hace falta un título nuevo.** El actual presenta DML como el objeto del artículo.
- **La orientación sigue siendo provisional,** como las otras decisiones del día 21 (apartado 6.8).
- **No sé si los coautores han dado ya su acuerdo.** Si piden cambios, se anotan aquí.

Lo que todavía hace falta para escribir:

1. **Quién escribe y en qué formato** (decisión 8): el manuscrito y la carta completos, o un borrador por secciones para repartir.
2. **Cuánto cabe.** No conocemos el límite de páginas ni el plazo.
3. **El título.**

Siguen abiertas, sin bloquear nada: DS7 y DS10 en la clasificación (decisión 4), publicar el código (5), instalar DoubleML (6) y la causa de la parada de Yulara (9).

### 6.13 El manuscrito y la carta están escritos

Ese mismo día me pediste que preparase yo el manuscrito y la carta completos. Están en `revision_igpl/manuscrito/revision/`, que no se guarda en git.

| Qué | Archivo | Tamaño |
| --- | --- | --- |
| Manuscrito revisado | `main.pdf` (fuentes: `main.tex`, `secciones/`, `tablas/`, `sample.bib`) | 32 páginas |
| Carta de respuesta | `response_to_reviewers.pdf` (fuente: `response_to_reviewers.tex`) | 10 páginas |
| Registro de cambios | `CAMBIOS.md` | |
| Texto anterior a la reescritura | `main_antes_reescritura_2026-12-22.tex` | |

Cómo queda el manuscrito:

- **Siete secciones y siete apéndices,** con 16 tablas, 2 figuras y 27 referencias. El envío tenía 15 páginas.
- **Todas las tablas y las dos figuras salen de un programa,** `scripts/wp8_tablas_manuscrito.py`, que las escribe a partir de los archivos de resultados y hace 236 comprobaciones antes de escribirlas. Ninguna cifra de una tabla está copiada a mano.
- **Las cifras del texto** que no están en las tablas las contrasté con los archivos de resultados. Al hacerlo corregí once frases que no cuadraban.
- **La carta** responde a las 30 observaciones en su orden. Cada respuesta dice qué se hizo, qué salió y en qué sección o tabla está. Contrasté cada cifra de la carta con el manuscrito.

Lo que decidí al escribir, y que puedes cambiar:

- **El título.** Es de trabajo: «Weather-Adjusted Performance Drift in Photovoltaic Systems: Counterfactual Simulation, Double Machine Learning and Linear Regression Compared».
- **DS7 y DS10** (decisión 4) siguen clasificados con la regla fijada de antemano, es decir, con fiabilidad baja. El texto añade, como dato, que con el término de tiempo el modelo sí ajusta bien.
- **El sensor y el satélite** (decisión 7) van en el cuerpo del artículo, en el apartado 5.9, y la tabla año a año va en el apéndice F.
- **Desaparecen del envío** la tabla con la media de las 21 tasas, el diagrama del método y los textos alternativos de las figuras.

Lo que está marcado en rojo, porque solo lo podéis dar vosotros:

1. El título definitivo.
2. Si el código se publica, y dónde (decisión 5). Aparece en el manuscrito y dos veces en la carta.
3. El título completo, la serie y el volumen de las actas de SOCO 2025.

Lo que la carta reconoce que no está hecho:

- La comprobación con la librería DoubleML (decisión 6).
- La causa de la parada de Yulara (decisión 9). El texto la presenta como conjetura.
- La publicación del código.

Lo que no he podido verificar:

- La descripción del modelo de Bolinger y otros, que solo leyó un asistente. El manuscrito no cita sus cifras.
- La página final del artículo de Newey y West (703 a 708), que puse de memoria.
- La lista completa de autores de Solar Data Tools, que quedó como «et al.».

Lo que falta:

1. **Que lo leáis tú y los coautores.** La orientación sigue siendo provisional y no sé si la han aceptado.
2. **La extensión.** 32 páginas es el doble del envío. Si la revista pone un límite, lo natural es pasar a material suplementario los apéndices C a G y las tablas 9 y 10.
3. **Las decisiones abiertas** de la lista anterior.

---

## Glosario

| Término | Significado |
| --- | --- |
| **Tasa** | Porcentaje de producción que la instalación pierde cada año, descontada la meteorología. Positiva es pérdida |
| **Punto** | Diferencia entre dos tasas. De 0,9 a 1,2 %/año hay 0,3 puntos |
| **Alarma** | Instalación con una tasa superior a 5 %/año. Desde el 21 de diciembre el umbral se aplica a la tasa en la nueva unidad (parte 6) |
| **Nivel inicial** | Producción que tenía la instalación al principio del periodo, según la recta ajustada. Desde el 21 de diciembre la tasa se divide por él |
| **Unidad del envío y nueva unidad** | Las dos formas de expresar la tasa: dividiendo la pérdida anual por la producción media del periodo (envío) o por el nivel inicial (nueva). Apartado 6.2 |
| **DML** | Double Machine Learning. El método del artículo, descrito en el apartado 1.2 |
| **Residuo** | Lo que un modelo no consigue explicar: el valor real menos el predicho |
| **Bosque aleatorio** | Tipo de modelo flexible, que capta relaciones complicadas |
| **Ridge** | Tipo de modelo lineal, más rígido |
| **Bloques o pliegues** | Los cinco tramos consecutivos en que se dividen los años para probar los modelos con datos que no han visto |
| **R²** | Indicador de cuánto acierta un modelo. 1 es acierto perfecto; 0 equivale a predecir siempre la media; negativo es peor que eso |
| **Margen de error o intervalo** | Rango en el que está la tasa verdadera con una confianza del 95 %. Si incluye el cero, no se puede afirmar que haya pérdida |
| **Autocorrelación** | Que los días consecutivos se parezcan entre sí. Obliga a ensanchar los márgenes de error |
| **Método contrafactual** | El del trabajo de SOCO 2025. Predice lo que la instalación habría producido de seguir como al principio |
| **RdTools** | Herramienta de referencia del sector para medir la degradación fotovoltaica |
| **YoY** | *Year on year*. Comparación de la producción de un año con la del anterior |
| **Versiones enviada, filtrada y revisada** | Las tres formas de preparar los datos, descritas en el apartado 1.5 |
| **Días de producción normal** | Días en que la instalación estuvo produciendo al menos el 90 % del tiempo con sol |
| **Radiación horizontal** | La que mide el sensor de la estación, sobre una superficie plana. Los paneles están inclinados y reciben una cantidad distinta |
| **Simulación** | Instalaciones ficticias en las que se conoce la pérdida verdadera, para comprobar si el método la encuentra |
| **Época del año (variables de)** | Dos variables que indican en qué momento del año cae cada día. Se añaden al cálculo solo como comprobación (apartado 6.10) |

## Dónde está cada cosa

| Qué | Dónde |
| --- | --- |
| Plan completo, con todas las tablas | [plan_revision_igpl.qmd](plan_revision_igpl.qmd) |
| Carta de los revisores | [review_letter.md](../review_letter.md) |
| Manuscrito enviado y copia de trabajo | `revision_igpl/manuscrito/enviado/` y `revision_igpl/manuscrito/revision/` |
| Manuscrito revisado y carta de respuesta | `main.pdf` y `response_to_reviewers.pdf` en `revision_igpl/manuscrito/revision/` (apartado 6.13) |
| Programa que genera las tablas y figuras del manuscrito | `scripts/wp8_tablas_manuscrito.py` |
| Programas de la revisión | `src/soco_pv/revision/` y `scripts/wp*.py` |
| Resultados numéricos | `revision_igpl/resultados/`, una carpeta por bloque de trabajo, cada una con un `LEEME.md` |
