# Revision closure — 24 December 2026

This directory publishes the additional analyses for IGPL submission 7, on top of base commit 64ad05fbb4cac8e84a75a1e2a41f060103448dc7. Original repository content is preserved.

Download **both** `analisis_y_resultados.zip` and `paneles_telemetria.zip` and extract into the same empty directory. Both use the shared root `analisis_cierre/`; together they reproduce the complete saved analysis package. ZIP files are ordinary independent archives, not split archive volumes.

Inside `analisis_cierre`, follow `cierre-envio/README_CIERRE.md` and the root README for environment and rerun commands. Scripts are additionally browsable under `source/`, preserving their relative paths. For execution use the extracted archive tree, which also supplies panels and results. The 21 raw CSVs are external: see `raw_input_manifest.json` and set `PV_DATA_DIR`; they are not redistributed.

Included: 56 Yulara episode comparisons, 42 exact daily-sample RdTools/DML/OLS comparisons, 6,400 OLS calibration fits, numerical inference checks, bibliography audit, earlier real-data validations and manuscript sources. Numerical outputs are retained, including unfavourable results and failed interval coverage. No new physical-degradation attribution is claimed.

`CONTENIDO_SHA256.json` verifies the extracted package. Archived editorial publication-pending notes describe the historical pre-publication snapshot; the current manuscript will be maintained separately in `manuscrito/`. Publication here resolves availability, not the scientific limitations documented in the paper.
