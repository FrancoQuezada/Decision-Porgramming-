# Resultados vigentes

## Extended Oil Wildcatter — Original instances

[Detalle](../problems/oil_wildcatter/results/original/results_by_instance.csv) · [Resumen por protocolo](../problems/oil_wildcatter/results/original/summary.csv)

| M | RDP | RJT | IR-B&B |
| ---: | ---: | ---: | ---: |
| 1 | 0.005 (5/5) | — | 0.019 (5/5) |
| 2 | 0.014 (5/5) | — | 0.016 (5/5) |
| 3 | 0.056 (5/5) | — | 0.040 (5/5) |
| 4 | 0.282 (5/5) | — | 0.027 (5/5) |
| 5 | 7.466 (5/5) | — | 0.063 (5/5) |
| 6 | 81.631 (5/5) | — | 0.091 (5/5) |
| 7 | 1811.492 (1/5) | — | 0.268 (5/5) |
| 8 | — (0/5) | — | 0.400 (5/5) |

## Extended Oil Wildcatter — Informative instances

[Detalle](../problems/oil_wildcatter/results/informative/results_by_instance.csv) · [Resumen por protocolo](../problems/oil_wildcatter/results/informative/summary.csv)

| M | RDP | RJT | IR-B&B |
| ---: | ---: | ---: | ---: |
| 1 | 0.100 (5/5) | — | 0.115 (5/5) |
| 2 | 0.094 (5/5) | — | 0.128 (5/5) |
| 3 | 0.331 (5/5) | — | 0.162 (5/5) |
| 4 | 0.599 (5/5) | — | 0.113 (5/5) |
| 5 | 9.946 (5/5) | — | 0.420 (5/5) |
| 6 | 168.922 / 156.441 (5/5) | — | 0.633 (5/5) |
| 7 | 2089.900 (4/5) | — | 1.159 (5/5) |
| 8 | — (0/5) | — | 3.670 (5/5) |
| 10 | — | — | 55.227 (5/5) |
| 12 | — | — | 891.655 (5/5) |
| 14 | — | — | — (0/5) |
| 16 | — | — | — (0/5) |
| 18 | — | — | — (0/5) |
| 20 | — | — | — (0/5) |

## Sequential Extended Oil Wildcatter — Original instances

[Detalle](../problems/sequential_oil_wildcatter/results/original/results_by_instance.csv) · [Resumen por protocolo](../problems/sequential_oil_wildcatter/results/original/summary.csv)

| M | RDP | RJT | IR-B&B CIR |
| ---: | ---: | ---: | ---: |
| 1 | 0.010 (5/5) | 0.018 (5/5) | — |
| 2 | 0.035 (5/5) | 0.051 (5/5) | — |
| 3 | 0.227 (5/5) | 0.269 (5/5) | — |
| 4 | 1.339 (5/5) | 2.262 (5/5) | — |
| 5 | 238.077 (5/5) | 26.967 (4/5) | — |
| 6 | — (0/5) | — (0/5) | — |
| 7 | — (0/5) | — (0/5) | — |
| 8 | — (0/5) | — (0/5) | — |

## Sequential Extended Oil Wildcatter — Informative instances

[Detalle](../problems/sequential_oil_wildcatter/results/informative/results_by_instance.csv) · [Resumen por protocolo](../problems/sequential_oil_wildcatter/results/informative/summary.csv)

| M | RDP | RJT | IR-B&B CIR |
| ---: | ---: | ---: | ---: |
| 1 | 0.009 (5/5) | 0.027 (5/5) | 1.670 (5/5) |
| 2 | 0.965 (5/5) | 4.578 (5/5) | 0.292 (5/5) |
| 3 | 1.257 (5/5) | 13.300 (5/5) | 5.853 (5/5) |
| 4 | 10.919 / 4.122 (5/5) | 80.339 (2/5) | 9.159 (5/5) |
| 5 | 545.995 (1/5) | — (0/5) | 9.538 (5/5) |

## Lectura de las tablas

Cada celda presenta la media en segundos entre certificados físicos con tiempo observado, seguida de certificados/instancias previstas. «—» indica que no hay resultados comparables para el método y tamaño. «— (0/5)» indica cinco instancias previstas sin un óptimo físico certificado. Los tiempos no se sustituyen por el límite al promediar.

Si hay dos medias en una celda, corresponden a épocas operativas distintas, ordenadas por su identificador en el CSV. Los denominadores cuentan entradas únicas. Para originales secuenciales M=6–8 se conserva en el detalle tanto la guarda base como el estado de la extensión. Las 22 posiciones de la extensión sin registro quedan como ausentes, y las ocho interrupciones quedan como observaciones. Las guardas dejan constancia de que la cohorte base no intentó esos trabajos.

Los CSV contienen las cotas primal y dual, tiempos por componente, estado, semilla, huellas de entradas y fuentes, y contadores cuando constan. El resumen desglosa por campaña, protocolo y época. Los cocientes de tiempos requieren mismo tamaño, perfil, entrada, protocolo, época y valor físico exacto certificado. Las cuatro tablas no usan tiempos de artículos externos.

Las dos familias ex ante carecen de una campaña RJT en las entradas definitivas. Las originales secuenciales carecen de corridas del CIR consolidado. Para RDP ex ante en M=10–20 no hay campaña. El suplemento informativo M=7 aporta cuatro certificados y un timeout bajo su propio protocolo. El CIR informativo de noviembre aporta 25 registros. Los resultados negativos y la escalabilidad hasta M=20 se conservan en el detalle.
