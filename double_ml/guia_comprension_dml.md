# Guía Técnica: Estimación de PLR mediante Double Machine Learning

Esta guía proporciona las pautas conceptuales, la estructura analítica y la interpretación de datos necesarias para documentar la sección experimental y de resultados de la estimación de la Tasa de Pérdida de Rendimiento (PLR) en sistemas fotovoltaicos. El documento unifica la lógica del pipeline implementado con los resultados empíricos adjuntos.

---

## 1. Mapeo y Utilidad de los Datos de Soporte (Archivos CSV)

El análisis se fundamenta en tres conjuntos de datos estructurados que cubren la cadena completa desde la auditoría inicial de los datos hasta la validación del modelo causal:

1. **`qc_audit.csv` (Control de Calidad y Filtrado):** Proporciona la trazabilidad del preprocesamiento. Permite cuantificar la reducción del conjunto de datos desde las lecturas brutas iniciales (`raw_rows_initial`) hasta los días válidos finales (`final_valid_days`), garantizando la reproducibilidad del volumen de muestra empleado (aproximadamente 3,979 días para los sistemas base de la red DKASC).
2. **`dml_results.csv` (Estimaciones Principales):** Contiene los parámetros calculados para los 21 sistemas fotovoltaicos bajo la configuración de referencia. Es la fuente de datos para estructurar la tabla analítica central y los gráficos de degradación anual.
3. **`robustness_results.csv` (Análisis de Sensibilidad):** Registra las variaciones en las estimaciones al alternar los algoritmos de Machine Learning en las funciones de molestia, sirviendo como contraste de validación estadística.

---

## 2. Marco Metodológico: El Pipeline DML

Para aislar el efecto puro del tiempo sobre la producción de energía sin sufrir sesgos por variables meteorológicas concurrentes, se implementa un **Modelo Parcialmente Lineal (PLM)** resuelto mediante **Double Machine Learning (DML)**.

El modelo se define mediante el siguiente sistema de ecuaciones de forma estructural:

$$Y = D\theta + g(X) + U$$
$$D = m(X) + V$$

Donde:
* **$Y$**: Producción de energía del sistema fotovoltaico.
* **$D$**: Variable del efecto temporal (año normalizado).
* **$X$**: Vector de covariables climáticas (irradiación, temperatura y lluvia).
* **$g(X)$ y $m(X)$**: Funciones de molestia no paramétricas estimadas mediante Machine Learning.
* **$\theta$**: Parámetro de interés (efecto causal puro del tiempo, que luego se convierte a la tasa `plr_pct`).
* **$U, V$**: Términos de error ortogonales que cumplen $E[U|D,X] = 0$ y $E[V|X] = 0$.

### Algoritmo de Estimación en Cuatro Pasos Operativos

El pipeline ejecuta secuencialmente las siguientes etapas sobre la serie temporal de cada sistema:

1. **Partición Cronológica (*Chronological K-Fold*):**
   La muestra diaria se divide en $K=5$ bloques cronológicos fijos utilizando `KFold(shuffle=False)`. Preservar el orden original de la serie temporal es estrictamente necesario para evitar la filtración de información (*data leakage*) latente en variables meteorológicas adyacentes.

2. **Modelado fuera de muestra de funciones de molestia:**
   Para cada pliegue $k$, se utilizan los datos de los restantes $K-1$ pliegues para entrenar los predictores de Machine Learning:
   * El modelo $\hat{g}(X)$ predice la producción energética basada en las condiciones climáticas.
   * El modelo $\hat{m}(X)$ predice la expectativa temporal asociada a dicho patrón climático.

3. **Residualización (Ortogonalización):**
   Ambas funciones se evalúan fuera de muestra sobre el pliegue $k$, sustrayendo las predicciones climáticas de los valores observados bajo la premisa del Teorema de Frisch-Waugh-Lovell:
   * Residuo de energía: $\tilde{Y} = Y - \hat{g}(X)$
   * Residuo de tiempo: $\tilde{D} = D - \hat{m}(X)$

4. **Regresión Dessesgada (*Debiased Regression*):**
   El parámetro causal se estima finalmente mediante una regresión lineal por Mínimos Cuadrados Ordinarios (OLS) sin intercepto cruzando ambos vectores de residuos:
   
   $$\hat{\theta} = (\tilde{D}'\tilde{D})^{-1}\tilde{D}'\tilde{Y}$$

   Este coeficiente abstracto $\hat{\theta}$ se escala linealmente para expresarse de forma estandarizada en porcentaje de pérdida por año (`plr_pct`).

---

## 3. Análisis e Interpretación de Resultados (`dml_results.csv`)

### Parámetros Críticos de Reporte
* **`plr_pct`**: Es la métrica física real de degradación anual (Performance Loss Rate en %/año). **Nota de consistencia:** Al redactar o tabular, se debe omitir la columna abstracta `theta` y reportar directamente `plr_pct` junto con sus intervalos de confianza al 95% (`ci_95_plr_low` y `ci_95_plr_high`).
* **Significancia estadística:** La solidez del ajuste se evalúa mediante `p_value` y `t_stat`. Valores de p-valor próximos a `0.0` denotan pérdidas altamente significativas.

### Categorización de Comportamientos y Discusión de Anomalías
El análisis de los 21 sistemas revela tres patrones de comportamiento que requieren discusión explícita en el manuscrito:

* **Degradación Convencional Estables (Ej. DS1):** Presenta una pérdida anual definida y acotada (`plr_pct` $\approx$ 1.74% con un intervalo estrecho entre 1.69% y 1.79%), alineada con los rangos de envejecimiento físico esperados en módulos de silicio expuestos a climas áridos/semiáridos.
* **Ausencia de Degradación Significativa (Caso DS9):** Este sistema muestra un p-valor no significativo. Estadísticamente, su tasa de pérdida no difiere de cero. Operacionalmente, esto indica estabilidad absoluta o compensación por intervenciones de mantenimiento correctivo mayor (por ejemplo, limpieza profunda sistemática o reajuste de inversores).
* **Ganancia Aparente de Rendimiento (Caso DS17):** Presenta un coeficiente positivo (`plr_pct` inverso). Físicamente, un panel no genera más energía por envejecer; analíticamente, este resultado denota que la producción real superó de manera sistemática la expectativa del modelo meteorológico con el paso del tiempo. Debe discutirse como un cambio exógeno en el entorno (ej. remoción de obstáculos o sombreados históricos, o sustitución física de módulos degradados por componentes nuevos sin registro en los metadatos de la planta).

---

## 4. Análisis de Robustez y Sensibilidad (`robustness_results.csv`)

El manuscrito debe incluir una sección de validación cruzada entre modelos para certificar que las conclusiones cuantitativas no son un artefacto condicionado por la arquitectura del algoritmo elegido. El archivo registra tres configuraciones para estimar las funciones de molestia $g(X)$ y $m(X)$:

| Configuración | Algoritmo para $g(X)$ (Learner Y) | Algoritmo para $m(X)$ (Learner D) | Comportamiento en los Datos |
| :--- | :--- | :--- | :--- |
| **`A_RF_RF`** | Random Forest | Random Forest | Especificación base (no lineal flexible). |
| **`B_Ridge_Ridge`**| Regresión Ridge | Regresión Ridge | Restricción estrictamente lineal. |
| **`C_RF_Ridge`** | Random Forest | Regresión Ridge | Enfoque híbrido. |

### Diagnóstico de Sensibilidad Regional
Al contrastar los registros, se evidencian dos tipologías claras de respuesta metodológica:

1. **Robustez en Sistemas DKASC:** Los sistemas pertenecientes al grupo DKASC exhiben una alta convergencia. El valor de `plr_pct` apenas fluctúa entre la flexibilidad de Random Forest y la rigidez de Ridge (ej. variando sutilmente de 1.74% a 1.78%). Esto certifica que en estos emplazamientos las tendencias son claras y los controles meteorológicos lineales son suficientes.
2. **Sensibilidad en Sistemas Yulara:** Determinados sistemas (concentrados en el grupo Yulara) muestran desviaciones críticas, inestabilidades en los signos o variaciones drásticas en los coeficientes al forzar modelos lineales (`B_Ridge_Ridge`). El manuscrito debe interpretar esta divergencia como evidencia directa de **relaciones meteorológicas altamente no lineales** en dicho entorno. Esto justifica metodológicamente la necesidad de adoptar arquitecturas flexibles no lineales (como Random Forest) en el diseño principal del estudio.
