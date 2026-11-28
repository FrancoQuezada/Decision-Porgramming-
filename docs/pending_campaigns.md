# Plan de las cuatro campañas pendientes

Identificador preparado `pending-20261127-v1`. Cada campaña conserva su propio `protocol.json`, sello SHA-256 y `environment.json` bajo `experiments/results/`. Los módulos de planificación, scheduling, muestreo del árbol de procesos, recuperación y ejecución se comparten en `scripts/campaign/`.

| Prioridad | Directorio de campaña | M | Trabajos | Referencias exactas previas |
| ---: | --- | --- | ---: | ---: |
| 1 | `sequential_original_cir` | 1–8 | 40 | 25 |
| 2 | `extended_informative_rjt` | 1–8 | 40 | 40 |
| 3 | `extended_original_rjt` | 1–8 | 40 | 40 |
| 4 | `sequential_informative_cir_extension` | 6–8 | 15 | 0 |

Las tres primeras campañas usan los mismos archivos y SHA-256 de las comparaciones definitivas. Si falta una entrada original, la preparación puede recuperar su copia exacta del archivo privado. Una copia existente que difiera del catálogo bloquea la preparación. La cuarta congela 15 entradas nuevas con la semilla maestra 2026111100, la regla `MASTER_SEED + 100_000 * M + candidate_index` y las primeras cinco aceptaciones de `F(N)>F(∅)` en exacto. El manifiesto de extensión vincula la huella del original y conserva ambas evaluaciones exactas. [Catálogo secuencial informativo](../problems/sequential_oil_wildcatter/instances/informative/catalog.csv) · [Manifiesto de extensión](../problems/sequential_oil_wildcatter/instances/informative/extension_manifest.toml)

## Admisión dinámica

| Categoría | Concurrencia máxima |
| --- | ---: |
| M=1–3 | 12 |
| M=4 | 8 |
| M≥5 | 4 |
| Global | 12 |

Cada trabajo tiene un proceso Julia con un hilo computacional y un hilo BLAS/OpenMP. CPLEX tiene un hilo. Se mantienen 24 GiB globales, 16 GiB por trabajo y 3 GiB de margen para el sistema. El máximo global se recorta a la afinidad CPU del proceso si es menor. La admisión conserva las reservas de los trabajos activos, usa el RSS observado si éste crece por encima de la reserva y evita contabilizar dos veces el RSS ya incluido en la memoria ocupada. El planificador toma nuevos trabajos de la cola por tamaño, con reasignación dinámica cuando queda capacidad. El bloqueo global permanece adquirido durante la secuencia completa. Si una campaña queda bloqueada temporalmente, el controlador devuelve 75 y las siguientes quedan pendientes.

### Reservas iniciales por trabajo (GiB)

| M | RJT ex ante | CIR secuencial |
| ---: | ---: | ---: |
| 1 | 1,75 | 1,5 |
| 2 | 1,75 | 1,5 |
| 3 | 1,75 | 1,5 |
| 4 | 1,75 | 2 |
| 5 | 1,75 | 2,5 |
| 6 | 2,5 | 3 |
| 7 | 5 | 4,5 |
| 8 | 15,5 | 7 |

RJT usa la estructura de cliques y factores del paquete fijado, 1,5 GiB de base y 2 KiB por variable más 2 KiB por restricción, redondeados hacia arriba a intervalos de 0,25 GiB. Las dimensiones ex ante M=5–8 son 51 187/62 453, 204 789/249 848, 819 191/999 419 y 3 276 793/3 997 694. La evidencia de referencia para el orden de magnitud es RJT secuencial M=5, con hasta 1,455 GiB observados y 51 859 variables / 62 789 restricciones. Las ejecuciones secuenciales interrumpidas en M=6 no miden su pico final.

CIR consolidado observó hasta 0,704 GiB en M≤5. Con tres informes reales y N/A, el árbol completo tiene 5 461, 21 845 y 87 381 posiciones en M=6, 7 y 8. Las reservas más altas cubren el crecimiento de U/L, racionales, firmas y diccionarios. La actividad de firmas depende de la exploración incluso cuando la caché de mensajes tiene capacidad limitada. Estas reservas son estimaciones de admisión, no medidas de pico. Con el presupuesto estándar RJT M=8 admite como máximo un trabajo de ese tamaño a la vez. El vigilante RSS muestrea los árboles de procesos y aplica los límites durante la ejecución. Picos entre muestras y presión externa siguen siendo posibles.

`SKIPPED_RESOURCE` identifica una estimación mayor que el presupuesto. `MEMORY_LIMIT`, `GLOBAL_MEMORY_LIMIT` y `SYSTEM_MEMORY_PRESSURE` identifican límites observados. Una admisión temporalmente denegada se conserva como pendiente.

## Medición y certificación

`oil-active-v2` fija la configuración, el código, la huella del catálogo, las entradas y las referencias exactas disponibles. Conserva los límites históricos de 3600 s para el procedimiento, 600 s de inicialización, 300 s de validación y 3 s de gracia. El calentamiento usa una instancia independiente. El worker y el planificador desglosan los tiempos de inicialización, warm-up, construcción, optimización, recuperación, validación y proceso cuando existen. En RJT el tiempo de construcción incluye la preparación del diagrama, que se informa además como subcomponente. El límite nativo recibe el saldo después de construir el modelo. La vigilancia externa cubre toda la operación medida. La validación física posterior y el warm-up quedan fuera de la duración que se agrega en las tablas. Se registra el tiempo de compilación y la concurrencia observada.

RJT ejecuta la formulación ex ante con CPLEX 22.1.1 y los parámetros existentes de CPLEX-Default. El certificado exige política factible, coherencia objetivo/cota y concordancia con la referencia física exacta cuando existe. La comparación del objetivo MILP y el valor de la política admite una diferencia absoluta de hasta 0,1, sin tolerancia relativa adicional. Una discrepancia mayor queda como error; se mantienen las comprobaciones de cotas y de referencia exacta. Los 13 óptimos históricos reclasificados conservan su estado original en el CSV. CIR conserva su búsqueda racional U/L. Reevalúa la política y comprueba las cotas y la referencia exacta si está disponible. Las instancias grandes no requieren una segunda búsqueda exacta como validación. [Parámetros CPLEX](../environments/cplex/campaign.toml)

## Uso desde la raíz

```bash
bash scripts/run_missing_campaigns.sh prepare all
bash scripts/run_missing_campaigns.sh status all
bash scripts/run_missing_campaigns.sh run 1
bash scripts/run_missing_campaigns.sh run 2
bash scripts/run_missing_campaigns.sh run 3
bash scripts/run_missing_campaigns.sh run 4
# Alternativamente, en orden de prioridad
bash scripts/run_missing_campaigns.sh run all

# Consultar periódicamente desde otra terminal
watch -n 5 'bash scripts/run_missing_campaigns.sh status all'

# Tras Ctrl+C en la terminal del planificador
bash scripts/run_missing_campaigns.sh resume all
bash scripts/run_missing_campaigns.sh resume 2 --retry-failed
python3 scripts/consolidate_results.py
```

`prepare` y `status` no ejecutan trabajadores. Para otro identificador y presupuesto, por ejemplo `bash scripts/run_missing_campaigns.sh prepare 2 --id rjt-informative-new --workers 10 --medium-workers 6 --large-workers 3 --global-gib 20 --job-gib 16 --system-gib 3`. Usa el mismo `--id` para las operaciones posteriores. Las opciones de estimación y concurrencia quedan selladas al preparar. Los registros terminales certificados no se reintentan. La reanudación recupera checkpoints, conserva los intentos y requiere `--retry-failed` para reintentar fallos y límites terminales.

Los intentos, políticas, logs y métricas brutas quedan bajo el subdirectorio de cada campaña. La consolidación valida el protocolo, la entrada, el registro terminal y la política guardada si existe. Reemplaza filas pendientes por su último estado válido y guarda los intentos anteriores en el archivo bruto. Las tablas principales combinan tiempos observados de certificados físicos y límites de tiempo, independientemente de la concurrencia. Los resúmenes por protocolo conservan las medias de óptimos y añaden las medias con timeouts. [Tablas vigentes](RESULTS.md)
