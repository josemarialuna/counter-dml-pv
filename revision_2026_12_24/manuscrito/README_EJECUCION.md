# Ejecución de comprobaciones adicionales

1. Usar una copia del repositorio counter-dml-pv (fuente auditada: commit 64ad05fbb4cac8e84a75a1e2a41f060103448dc7).
2. En un entorno Python 3.12 separado, instalar NumPy 2.3.5, pandas 2.2.3, scipy 1.17.0, matplotlib 3.10.8, scikit-learn 1.8.0, doubleml 0.11.1 y statsmodels 0.14.6.
3. Ejecutar controles sintéticos:

```powershell
python .\validation_additional.py --repo "RUTA_DEL_REPOSITORIO" --out "resultados_comprobaciones_nuevas"
```

4. Para generar además los paneles de cobertura (carpeta data_australia con dkasc, dkasc_other, yulara):

```powershell
python .\validation_additional.py --repo "RUTA_DEL_REPOSITORIO" --out "resultados_comprobaciones_nuevas" --data-dir "C:\Users\Josem\OneDrive - UNIVERSIDAD DE SEVILLA\Proyectos\2026-11 - SOCO 25 Extensión\data_australia"
```

La ubicación exacta de data_australia dentro de la carpeta de trabajo debe comprobarse. Esta ruta es una propuesta de estructura, no una carpeta verificada desde esta sesión. El programa comprueba los 21 archivos antes de procesarlos. No sobrescribir una carpeta de resultados ya usada: escoger una salida nueva.

El informe explica los límites. Los resultados adjuntos son sintéticos; no representan una nueva medición de degradación de las plantas.
