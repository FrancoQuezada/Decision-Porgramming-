# Resultados recuperados

Las tablas cuentan trabajos por campaña y método. Los CSV agregados amplían el desglose por tamaño, perfil y protocolo. Cada fila puede corresponder a otra ejecución de una misma instancia. Los totales cuentan trabajos, no instancias distintas.

## Extended Oil Wildcatter · originales

[Resultados por instancia](../problems/oil_wildcatter/results/original/results_by_instance.csv) · [Resumen por tamaño y protocolo](../problems/oil_wildcatter/results/original/summary.csv) · [Fuentes y selección](../problems/oil_wildcatter/results/original/README.md)

| Campaña | Método | M | Plan | Observados | Óptimos físicos | Óptimos nominales | Factibles físicos | Tiempo límite | Error | Otros estados | Ausentes |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Phase 4 ampliada | IRBB probing | 1–8 | 40 | 40 | 40 | 0 | 40 | 0 | 0 | 0 | 0 |
| Phase 4 ampliada | RDP Corrected · CPLEX-Default | 1–8 | 40 | 40 | 31 | 0 | 31 | 0 | 0 | 9 | 0 |
| Phase 4 ampliada | RDP Corrected · CPLEX-PaperStyle | 1–8 | 40 | 40 | 22 | 0 | 22 | 5 | 3 | 10 | 0 |
| Phase 4 ampliada | RDP Original (nominal) · CPLEX-Default | 1–8 | 40 | 40 | 0 | 36 | 0 | 0 | 0 | 4 | 0 |
| Phase 4 ampliada | RDP Original (nominal) · CPLEX-PaperStyle | 1–8 | 40 | 40 | 0 | 35 | 0 | 0 | 0 | 5 | 0 |

## Extended Oil Wildcatter · informativas

[Resultados por instancia](../problems/oil_wildcatter/results/informative/results_by_instance.csv) · [Resumen por tamaño y protocolo](../problems/oil_wildcatter/results/informative/summary.csv) · [Fuentes y selección](../problems/oil_wildcatter/results/informative/README.md)

| Campaña | Método | M | Plan | Observados | Óptimos físicos | Óptimos nominales | Factibles físicos | Tiempo límite | Error | Otros estados | Ausentes |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Phase 4 ampliada | IRBB probing | 1–8 | 40 | 40 | 40 | 0 | 40 | 0 | 0 | 0 | 0 |
| Phase 4 ampliada | RDP Corrected · CPLEX-Default | 1, 2, 3, 4, 5, 6, 8 | 35 | 35 | 30 | 0 | 30 | 0 | 0 | 5 | 0 |
| Phase 4 ampliada | RDP Corrected · CPLEX-PaperStyle | 1–8 | 40 | 40 | 21 | 0 | 21 | 5 | 4 | 10 | 0 |
| Phase 4 ampliada | RDP Original (nominal) · CPLEX-Default | 1–8 | 40 | 40 | 0 | 39 | 0 | 0 | 0 | 1 | 0 |
| Phase 4 ampliada | RDP Original (nominal) · CPLEX-PaperStyle | 1–8 | 40 | 40 | 0 | 35 | 0 | 0 | 0 | 5 | 0 |
| Suplemento M=7 | RDP Corrected · CPLEX-Default | 7 | 5 | 5 | 4 | 0 | 4 | 1 | 0 | 0 | 0 |
| Escalabilidad IR-B&B | IRBB probing | 10, 12, 14, 16, 18, 20 | 30 | 30 | 10 | 0 | 10 | 6 | 0 | 14 | 0 |

## Sequential Extended Oil Wildcatter · originales

[Resultados por instancia](../problems/sequential_oil_wildcatter/results/original/results_by_instance.csv) · [Resumen por tamaño y protocolo](../problems/sequential_oil_wildcatter/results/original/summary.csv) · [Fuentes y selección](../problems/sequential_oil_wildcatter/results/original/README.md)

| Campaña | Método | M | Plan | Observados | Óptimos físicos | Óptimos nominales | Factibles físicos | Tiempo límite | Error | Otros estados | Ausentes |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| CPLEX base con guardas | rdp · CPLEX-Default | 1–8 | 40 | 40 | 25 | 0 | 25 | 0 | 0 | 15 | 0 |
| CPLEX base con guardas | rjt · CPLEX-Default | 1–8 | 40 | 40 | 24 | 0 | 25 | 0 | 1 | 15 | 0 |
| CPLEX base con guardas | irbb_fi | 1–8 | 40 | 40 | 15 | 0 | 15 | 0 | 0 | 25 | 0 |
| CPLEX base con guardas | irbb_legacy | 1–8 | 40 | 40 | 15 | 0 | 15 | 0 | 0 | 25 | 0 |
| Extensión sin guardas | irbb_fi | 4–8 | 25 | 15 | 12 | 0 | 12 | 3 | 0 | 0 | 10 |
| Extensión sin guardas | irbb_legacy | 4–8 | 25 | 15 | 12 | 0 | 12 | 3 | 0 | 0 | 10 |
| Extensión sin guardas | rdp · CPLEX-Default | 6–8 | 15 | 4 | 0 | 0 | 0 | 0 | 0 | 4 | 11 |
| Extensión sin guardas | rjt · CPLEX-Default | 6–8 | 15 | 4 | 0 | 0 | 0 | 0 | 0 | 4 | 11 |

## Sequential Extended Oil Wildcatter · informativas

[Resultados por instancia](../problems/sequential_oil_wildcatter/results/informative/results_by_instance.csv) · [Resumen por tamaño y protocolo](../problems/sequential_oil_wildcatter/results/informative/summary.csv) · [Fuentes y selección](../problems/sequential_oil_wildcatter/results/informative/README.md)

| Campaña | Método | M | Plan | Observados | Óptimos físicos | Óptimos nominales | Factibles físicos | Tiempo límite | Error | Otros estados | Ausentes |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| CPLEX base | rdp · CPLEX-Default | 1–5 | 25 | 25 | 21 | 0 | 21 | 4 | 0 | 0 | 0 |
| CPLEX base | rjt · CPLEX-Default | 1–5 | 25 | 25 | 17 | 0 | 20 | 5 | 3 | 0 | 0 |
| CPLEX base | irbb_fi | 1–5 | 25 | 25 | 15 | 0 | 15 | 10 | 0 | 0 | 0 |
| CPLEX base | irbb_legacy | 1–5 | 25 | 25 | 15 | 0 | 15 | 10 | 0 | 0 | 0 |
| Comparación CIR-I | combined_full_information | 1–5 | 25 | 25 | 23 | 0 | 23 | 0 | 0 | 2 | 0 |
| Comparación CIR-I | combined_legacy_nonsequential | 1–5 | 25 | 25 | 23 | 0 | 23 | 0 | 0 | 2 | 0 |
| Comparación CIR-I | combined_cir_full_information | 1–5 | 25 | 25 | 25 | 0 | 25 | 0 | 0 | 0 | 0 |
| Comparación CIR-I | combined_cir_legacy_nonsequential | 1–5 | 25 | 25 | 25 | 0 | 25 | 0 | 0 | 0 | 0 |
| CIR consolidado | cir | 1–5 | 25 | 25 | 25 | 0 | 25 | 0 | 0 | 0 | 0 |

## Definiciones y trazabilidad

- **Óptimo físico** exige estado guardado óptimo y certificado físico. **Factible físico** exige la etiqueta guardada `FEASIBLE_EXACT_POLICY`. Los óptimos nominales de RDP Original tienen campos propios. Los CSV conservan el estado y alcance de sus cotas.
- **Tiempo** usa `elapsed_seconds` en segundos. Los agregados calculan media aritmética y mediana sobre certificados físicos con duración presente y registran su denominador. Los límites y las duraciones censuradas quedan en el detalle. La ejecución medida abarca el procedimiento del algoritmo según el protocolo. Construcción, preprocesamiento, tiempo nativo del solver, validación y tiempo total del proceso tienen columnas propias cuando fueron registrados.
- **Gap** es la media aritmética de los gaps relativos físicos guardados y disponibles, incluidos los de trabajos sin óptimo donde constan. Se conserva el denominador. Los gaps nominales del modelo original quedan en el detalle. Los nodos se promedian sobre certificados con la medición disponible. Los nodos de CPLEX y los de IR-B&B tienen significado distinto.
- **Speedup** es la mediana de los cocientes por instancia `tiempo RDP/tiempo método` en el mismo tamaño, familia, perfil, campaña, protocolo, época y límite. Exige tiempos positivos y objetivos físicos exactos coincidentes en dos registros certificados. Las filas sin pares quedan vacías. Los valores de referencia RDP se muestran como 1 cuando corresponde. El suplemento M=7 y el CIR consolidado conservan cohortes propias. Los cocientes históricos entre campañas se preservan como evidencia de sus respectivas corridas, con diferencias de recursos y compilación.
- **Otros estados** incluye guardas, interrupciones y límites de memoria. **Ausentes** son posiciones del plan sin registro terminal. Los CSV distinguen todos estos estados. Una celda vacía denota valor desconocido o no aplicable.
- **Procedencia** incluye el SHA-256 del archivo de instancia, del registro y del protocolo, la ruta privada de origen, el commit registrado y si el árbol estaba modificado. Los protocolos y su listado de huellas se conservan junto al archivo bruto. En las filas sin ejecución se usa el plan como fuente. Los tiempos de entornos incompatibles quedan en filas de resumen distintas.

Desde la raíz, `python3 scripts/consolidate_results.py` reconstruye los cuatro resúmenes. La opción `--from-archive` comprueba las observaciones y las entradas contra los archivos preservados, y reconstruye también el detalle.

En el archivo local, `experiments/results/sequential_cir_consolidated/20261112_v1/paired_speedups_by_M.csv` conserva la comparación histórica entre CIR consolidado y CIR-I. Son cinco pares certificados de valor exacto idéntico para cada M y cada variante anterior. La media geométrica de tiempo anterior dividido por tiempo CIR consolidado va de 0,638 a 1,420 según el tamaño y la variante. Las condiciones de concurrencia y compilación impiden atribuir esos cocientes únicamente al cambio de implementación.
