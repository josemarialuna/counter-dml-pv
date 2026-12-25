# Revisión adversarial y control de alcance — 25/12/2026

Se contrastaron respuestas, texto, tablas y resultados disponibles. No se repitieron los experimentos ni se añadieron nuevos modelos. Las 21 tasas DML principales coinciden con la reconstrucción guardada dentro de 0,015 puntos/año (redondeo/variación numérica documentada). Se conservan literalmente los 30 comentarios originales. Se verificaron los rangos de cobertura OLS contra el CSV y se recompilaron ambos documentos.

## Correcciones concretas

- **R2.16:** la respuesta remitía a la reconciliación en el apéndice A; está en C. Corregido.
- **R2.1 / R2.12:** el apéndice afirmaba que el modelo de tiempo y su R² eran idénticos entre plantas de un sitio. La tabla muestra diferencias en DS18/DS20 y ventanas distintas. Ahora explica que la fuente meteorológica común no implica muestras o pliegues idénticos.
- **R2.5 / R2.13:** «salto mejor que recta» no equivale a «salto mejor entre todos los modelos»: DS18 prefiere dos segmentos. Se distingue explícitamente.
- **R2.7:** el comportamiento de alarmas en una simulación no demuestra el mecanismo real de Yulara. Eliminada la equivalencia retórica.
- **R2.12:** que el contador de lluvia no supere 0,29 mm no prueba ausencia de información. Se conserva la incertidumbre sobre su uso como proxy.
- **R2.5 / R2.14:** el contraste con DS5 no identifica una causa intrínseca de DS1–DS4; se retiró esa atribución.
- **R2.6:** «inferencia robusta a autocorrelación» se cambió por diagnósticos de incertidumbre con ajuste de dependencia y cobertura empírica. Los resultados no permiten afirmar calibración nominal.
- Se preservó la declaración de uso de ChatGPT añadida en Overleaf tras el último commit. Se sincronizó el título en el borrador de carta al editor; no se envió esa carta.

## Reducción de alcance

Se recupera el título original. La regresión sigue como comparador solicitado, no como una nueva línea principal. Se reduce el resumen y se elimina una lista redundante de contribuciones.

Se conservan en el repositorio, pero dejan de repetirse íntegramente en el PDF: tabla nativa de RdTools (el PDF mantiene la comparación emparejada), listas de años/fechas, tablas ampliadas de cobertura y referencia CF, figura de 21 trayectorias y recetas de pruebas unitarias. Los resultados clave y sus limitaciones permanecen resumidos en los anexos H–J. Las cuatro trayectorias representativas siguen en el texto principal. Los datos originales, resultados numéricos y paquetes previos no se modifican.

Manuscrito: 45 → 40 páginas. Respuestas: 9 páginas. PDF conjunto: 54 → 49 páginas. Sin reducción del tamaño de letra ni márgenes. Compilación sin errores, referencias sin resolver ni cajas desbordadas; queda el aviso preexistente de showhyphens y avisos menores de espaciado bibliográfico.

## Contraste de las 24 objeciones

| R2 | Evidencia y valoración |
|---|---|
| 1 | Comparación OLS/B/DML explícita; no ventaja práctica clara. **Riesgo de novedad/utilidad pendiente de juicio editorial.** |
| 2 | Códigos de error y medias condicionadas por potencia documentados; reconciliación conservada. |
| 3 | Varios modelos de producción y covariables; estabilidad limitada a lo ensayado. |
| 4 | Pliegues anuales y hueco de 30 días; no se equipara estabilidad puntual a independencia. |
| 5 | Trayectorias y ventanas; DS18 corregido. Una pendiente global sigue sin medir degradación física. |
| 6 | HAC/bootstrap/jackknife calculados; **la infracobertura permanece**. No clasificación por significación. |
| 7 | Pérdidas conocidas y cinco inyecciones reales; generador limitado y sesgo compartido reconocidos. |
| 8 | CF en los 21 sistemas; controles de referencia. El CF histórico tiene un artefacto reconocido, no una validación independiente. |
| 9 | YoY anual definido y discrepancias analizadas, separado de RdTools. |
| 10 | RdTools en los 21 sistemas y fechas emparejadas; persisten distintas normalizaciones. DS4/DS9 desfavorables no se eliminan. |
| 11 | Montaje y fallos en texto principal; no atribución general a seguidores. |
| 12 | Origen meteorológico y diagnóstico de ajuste; corregidas las afirmaciones de identidad del modelo temporal y lluvia. |
| 13 | Clasificación descriptiva; umbral exploratorio, sin sensibilidad/especificidad validada. |
| 14 | Comparación descriptiva con tasas publicadas, sin convertir coincidencia en validación. |
| 15 | DS17 separado de alarmas; selección puede cambiar su signo. |
| 16 | Media errónea identificada y referencia al apéndice corregida. |
| 17 | Energía registrada, cobertura, negativos y selección explicitados. Datos incompletos no se reconstruyen. |
| 18 | Conversión CF explícita; limitación de referencia mantenida. |
| 19 | Hiperparámetros/versiones y equivalencia DoubleML; detalles trasladados al paquete reproducible. |
| 20 | Denominadores relativos distinguidos; no se arregla la física cambiando la unidad. |
| 21 | Intervalos nominales y trayectorias visibles; figura ampliada en el repositorio, referencias sincronizadas. |
| 22 | Sección 3 incluida en la estructura. |
| 23 | Literatura de regresión PLR incluida; no se reclama inventar OLS. |
| 24 | Auditoría bibliográfica previa conservada; esta ronda no rehace la revisión bibliográfica. |

## Riesgos que aún pueden motivar major revision

1. **Inferencia (alto):** el revisor puede exigir intervalos realmente calibrados. Renombrarlos nominales y retirar la clasificación evita una conclusión falsa, pero no cumple una exigencia de inferencia validada. OLS tampoco la resuelve en los experimentos guardados.
2. **Aportación de DML (alto):** si se espera un nuevo estimador superior, los datos no lo sostienen. La defensa posible es el estudio comparativo y diagnóstico, no prometer una ventaja oculta.
3. **Identificación física (medio-alto):** GHI compartida, registros incompletos y ausencia de logs impiden atribuir las tasas a envejecimiento. Recortar Yulara hasta obtener una tasa típica sería injustificado.
4. **CF histórico (medio):** explicar el artefacto no convierte la versión fija en plenamente validada. Se mantiene como auditoría y sensibilidad, sin esconder el resultado.

La coherencia editorial puede cerrarse; la aceptación no puede garantizarse. No se propone abrir ahora otra batería masiva de experimentos. Una exigencia de intervalos calibrados o superioridad metodológica requeriría trabajo estadístico adicional, no otra expansión retórica. La versión compacta debe reemplazar la anterior para el envío si los coautores aceptan este alcance descriptivo.
