# Proyecto de revisión IGPL — 24/12/2026

La versión de trabajo actual está en `main.tex` y `response_to_reviewers.tex`.

- Manuscrito marcado: `main_revision_marcada_2026-12-24.pdf`.
- Carta marcada: `response_revision_marcada_2026-12-24.pdf`.
- PDF único de trabajo, carta primero: `revision_completa_marcada_2026-12-24.pdf`.
- Azul: cambios con referencia a revisor y comentario. Naranja: pendientes reales.
- `PENDIENTES_REVISION.md` es el registro operativo vigente; no se han cerrado la calibración inferencial ni el benchmark RdTools emparejado.

## Avances de esta pasada

Los 21 CSV originales (19.774.951 filas en la ventana) se han auditado. El Apéndice I añade sensibilidad de cobertura, comparación CF con referencia común, comparación controlada en seis sistemas/tres semillas, 42 comprobaciones con DoubleML y residuos mensuales de todos los sistemas. Las nuevas tasas están separadas de los intervalos anteriores. La Tabla 11 ya no usa pass/fail de fiabilidad.

`README_ANALISIS_REAL_2026-12-24.md` documenta los scripts, criterios, versiones y límites. Los CSV/JSON resumen están en la raíz del proyecto. El paquete completo entregado con esta revisión incluye paneles, auditorías y la copia del código base; los ~5 GB originales permanecen en la carpeta de datos facilitada por los autores.

## Estructura y conservación

Las secciones activas están en `secciones/`, las tablas en `tablas/`, y el nuevo apéndice en `real_data_appendix.tex` (incluido desde la sección de apéndices). Las copias `sec_*.tex` de la raíz son históricas y no se usan.

No se han modificado los archivos originales, los PDF originales ni las copias del 23/12. Para compilar la carta, marcar `response_to_reviewers.tex` como documento principal; restaurar después `main.tex`. Las notas naranjas deben resolverse antes de entregar a la revista.
