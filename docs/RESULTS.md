# Resultados vigentes

## Extended Oil Wildcatter — Original instances

[Detalle](../problems/oil_wildcatter/results/original/results_by_instance.csv) · [Resumen por protocolo](../problems/oil_wildcatter/results/original/summary.csv)

| M | RDP | RJT | IR-B&B |
| ---: | ---: | ---: | ---: |
| 1 | 0.005 (5/5) | 0.758 (5/5) | 0.019 (5/5) |
| 2 | 0.014 (5/5) | 16.122 (5/5) | 0.016 (5/5) |
| 3 | 0.056 (5/5) | 18.525 (5/5) | 0.040 (5/5) |
| 4 | 0.282 (5/5) | 30.999 (5/5) | 0.027 (5/5) |
| 5 | 7.466 (5/5) | 91.487 (5/5) | 0.063 (5/5) |
| 6 | 81.631 (5/5) | 1208.436 (5/5) | 0.091 (5/5) |
| 7 | 1811.492 (1/5); 4 ML | 3600.000 (0/5) | 0.268 (5/5) |
| 8 | — | 3600.000 (0/5) | 0.400 (5/5) |

## Extended Oil Wildcatter — Informative instances

[Detalle](../problems/oil_wildcatter/results/informative/results_by_instance.csv) · [Resumen por protocolo](../problems/oil_wildcatter/results/informative/summary.csv)

| M | RDP | RJT | IR-B&B |
| ---: | ---: | ---: | ---: |
| 1 | 0.100 (5/5) | 0.932 (5/5) | 0.115 (5/5) |
| 2 | 0.094 (5/5) | 14.901 (5/5) | 0.128 (5/5) |
| 3 | 0.331 (5/5) | 31.303 (5/5) | 0.162 (5/5) |
| 4 | 0.599 (5/5) | 29.780 (5/5) | 0.113 (5/5) |
| 5 | 9.946 (5/5) | 114.371 (5/5) | 0.420 (5/5) |
| 6 | 166.426 (5/5) | 1504.582 (5/5) | 0.633 (5/5) |
| 7 | 2391.920 (4/5) | 3600.000 (0/5) | 1.159 (5/5) |
| 8 | — | 3600.000 (0/5) | 3.670 (5/5) |
| 10 | — | — | 55.227 (5/5) |
| 12 | — | — | 891.655 (5/5) |
| 14 | — | — | — (0/5); 5 ML |
| 16 | — | — | 3600.000 (0/5); 4 ML |
| 18 | — | — | 3600.000 (0/5); 4 ML |
| 20 | — | — | 3600.000 (0/5); 1 ML |

## Sequential Extended Oil Wildcatter — Original instances

[Detalle](../problems/sequential_oil_wildcatter/results/original/results_by_instance.csv) · [Resumen por protocolo](../problems/sequential_oil_wildcatter/results/original/summary.csv)

| M | RDP | RJT | IR-B&B CIR |
| ---: | ---: | ---: | ---: |
| 1 | 0.010 (5/5) | 0.018 (5/5) | 1.718 (5/5) |
| 2 | 0.035 (5/5) | 0.051 (5/5) | 0.034 (5/5) |
| 3 | 0.227 (5/5) | 0.269 (5/5) | 1.990 (5/5) |
| 4 | 1.339 (5/5) | 2.262 (5/5) | 2.861 (5/5) |
| 5 | 238.077 (5/5) | 27.066 (5/5) | 3.360 (5/5) |
| 6 | — | — | 4.267 (5/5) |
| 7 | — | — | 3.792 (5/5) |
| 8 | — | — | 11.816 (5/5) |

## Sequential Extended Oil Wildcatter — Informative instances

[Detalle](../problems/sequential_oil_wildcatter/results/informative/results_by_instance.csv) · [Resumen por protocolo](../problems/sequential_oil_wildcatter/results/informative/summary.csv)

| M | RDP | RJT | IR-B&B CIR |
| ---: | ---: | ---: | ---: |
| 1 | 0.009 (5/5) | 0.027 (5/5) | 1.670 (5/5) |
| 2 | 0.965 (5/5) | 4.578 (5/5) | 0.292 (5/5) |
| 3 | 1.257 (5/5) | 13.300 (5/5) | 5.853 (5/5) |
| 4 | 9.559 (5/5) | 556.109 (5/5) | 9.159 (5/5) |
| 5 | 2989.199 (1/5) | 3600.000 (0/5) | 9.538 (5/5) |
| 6 | — | — | 2050.775 (3/5) |
| 7 | — | — | 2882.986 (1/5) |
| 8 | — | — | 3600.000 (0/5) |

## Lectura de las tablas

Cada celda presenta la media aritmética en segundos de las ejecuciones con óptimo físico certificado (tiempo observado) y de los límites de tiempo (se imputa el límite registrado, 3600 s en estas campañas), seguida de certificados/instancias previstas. Los límites de memoria (ML) y errores (E) se excluyen de la media y se indican explícitamente. «—» indica que no hay tiempo comparable; las guardas, interrupciones y registros ausentes no se imputan.

Se presenta una sola media por método, familia y tamaño, independientemente de la concurrencia y época operacional. Los denominadores cuentan entradas únicas. Los CSV de resumen conservan el desglose por protocolo y época, con `mean_seconds` para óptimos y `capped_mean_seconds` para óptimos y timeouts. Para originales secuenciales M=6–8 se conserva en el detalle tanto la guarda base como el estado de la extensión. Las 22 posiciones de la extensión sin registro quedan como ausentes, y las ocho interrupciones quedan como observaciones. Las guardas dejan constancia de que la cohorte base no intentó esos trabajos.

Los CSV contienen las cotas primal y dual, tiempos por componente, estado, semilla, huellas de entradas y fuentes, y contadores cuando constan. El resumen desglosa por campaña, protocolo y época. Los cocientes de tiempos requieren mismo tamaño, perfil, entrada, protocolo, época y valor físico exacto certificado. Las cuatro tablas no usan tiempos de artículos externos.

Las filas «pend.» proceden del plan verificado y no tienen duración ni certificado. Las dos campañas RJT ex ante, el CIR secuencial original y la extensión CIR informativa M=6–8 se prepararon bajo `oil-active-v2`. Los tiempos de estas campañas conservan su propio protocolo en la consolidación. Para RDP ex ante en M=10–20 no hay campaña. El suplemento informativo M=7 aporta cuatro certificados y un timeout bajo su propio protocolo. El CIR informativo histórico aporta 25 registros de M=1–5. Los resultados negativos y la escalabilidad hasta M=20 se conservan en el detalle. [Planes y reglas de ejecución](pending_campaigns.md)

La comparación numérica del objetivo MILP y el valor físico de la política utiliza una tolerancia **absoluta de 0,1 unidades** (sin tolerancia relativa adicional). La igualdad racional con una referencia exacta, la factibilidad y las comprobaciones de cotas se mantienen. Se reclasificaron 13 registros RJT ex ante (3 originales, 10 informativos) que tenían estado nativo OPTIMAL, política factible, cotas consistentes y coincidencia exacta con el óptimo independiente; la discrepancia máxima fue 0,035698891. El estado y motivo de validación inicial se conservan en `original_validation_status` y `original_validation_reason`, junto con los objetivos, la diferencia absoluta y los hashes del registro original. No se modificaron los intentos brutos ni se repitieron las optimizaciones.

También se reclasificaron cuatro registros RJT secuenciales históricos (uno original M=5 y tres informativos M=4), todos con política factible y valor racional idéntico al certificado CIR de la misma instancia. Los CSV históricos no contienen el objetivo nominal: se conserva la amplitud de las cotas (máximo 0,004686103) y la huella de la referencia independiente, sin inventar discrepancias objetivo/política. En total, 17 registros RJT reclasificados; no quedan estados ERROR en las cuatro familias activas. Los registros brutos se conservan.
