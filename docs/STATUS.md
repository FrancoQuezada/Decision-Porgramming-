# Estado de la depuración

27 de noviembre de 2026. El paquete conserva tres métodos principales por problema Oil. Maintenance y los componentes generales de Decision Programming, relajaciones estructuradas y caché mantienen su código, instancias y resultados.

| Problema | Métodos vigentes | Validación independiente |
| --- | --- | --- |
| Extended Oil Wildcatter | Corrected RDP, RJT compartido e IR-B&B de carteras | Enumeración exhaustiva y evaluación física de la política |
| Sequential Extended Oil Wildcatter | RDP denso, RJT compartido e IR-B&B CIR consolidado U/L | DP exacto, evaluación física y recurrencia U/L de referencia |
| Maintenance | IR-B&B sobre políticas parciales, relajaciones estructuradas, reutilización e incrementalidad | Evaluación exacta y cotas sobre el conjunto probado de diagramas |

Los resultados activos incluyen 190 registros ex ante y 163 secuenciales. El detalle secuencial incluye 22 posiciones adicionales sin registro. Los 500 registros descartados de la selección pública y las otras 20 posiciones ausentes siguen en los CSV anteriores y la evidencia local. Maintenance mantiene 405 mediciones. [Tablas y procedencia](RESULTS.md)

## Verificaciones

- Antes de la depuración pasaron 23 232 aserciones de Julia en 33 grupos y 67 pruebas Python. Después pasaron 16 726 aserciones en 24 grupos y tres pruebas del nuevo planificador. La primera pasada detectó una lectura residual del antiguo campo `dense`. La compilación quedó corregida y se repitió la suite completa.
- En 30 configuraciones de cinco casos verificamos políticas, cotas, trazas y contadores exactos de CIR, incluidos nodos, evaluaciones, reutilización y certificados raíz. Excluidos tiempos y asignación dependiente del entorno, la salida coincidió byte por byte con la versión consolidada previa. Las pruebas de Julia cubren monotonicidad, colisiones, rollback, factibilidad, validez y timeout cooperativo.
- La huella matemática de Corrected RDP y las representaciones de los modelos RDP densos secuenciales para M=1, 2 y 3 coincidieron con las versiones previas. Los seis métodos activos certificaron su ejecución de validación en instancias pequeñas. CPLEX 22.1.1 superó su prueba de instalación con CPLEX.jl 1.1.1.
- La copia publicable superó 16 625 aserciones y tres pruebas Python. Reconstruyó los CSV y las cuatro tablas, preparó 25 trabajos CIR y certificó una prueba de worker CIR sin el archivo local, la referencia externa ni CPLEX. Las pruebas de Corrected RDP y de su generador que requieren la referencia externa se ejecutaron en el árbol local.
- Verificamos por SHA-256 las 40 instancias originales secuenciales del catálogo a partir de los replays preservados y regeneramos por semilla las 25 informativas. El respaldo completo verificó su SHA-256 y la comparación con el tar confirmó la identidad de los datos brutos y de las referencias externas preservadas.

El protocolo nuevo se identifica como `oil-active-v1`. La consolidación conserva las huellas de los protocolos históricos. No se ejecutaron campañas nuevas. Las ejecuciones históricas de Gurobi pendientes de licencia y la compilación del manuscrito con LaTeX quedaron fuera de la validación efectiva de esta etapa. Las tablas LaTeX se generan a partir de los mismos CSV que las tablas Markdown. [Arquitectura](architecture.md)

## Campañas pendientes preparadas

Los cuatro planes `pending-20261127-v1` contienen 40, 40, 40 y 15 trabajos, respectivamente. Los 135 trabajos terminaron y se consolidaron: 104 óptimos físicos y 31 límites de tiempo tras reclasificar 13 políticas RJT óptimas con discrepancias numéricas inferiores a 0,1. Se verificaron por SHA-256 las 120 coincidencias con las campañas definitivas y se generaron y validaron las primeras cinco aceptaciones de cada tamaño M=6–8 de la extensión informativa. Los 25 archivos y registros del manifiesto informativo original conservaron sus bytes. Los planes CIR originales incluyen 25 referencias exactas previas y los planes RJT incluyen 80.

Pasaron 16 726 aserciones Julia y diez pruebas Python del planificador y del consolidado. Las pruebas sintéticas de los workers CIR y RJT certificaron ambos métodos con referencias físicas independientes, y una referencia cambiada produjo `EXACT_REFERENCE_MISMATCH`. CPLEX 22.1.1 abrió la licencia y superó la verificación del entorno. Las reservas de los tamaños grandes son estimaciones y el vigilante RSS aplica los límites por muestreo.

`oil-active-v2` usa un máximo global de 12 procesos y los límites 12/8/4 por tamaño. La consolidación admite filas pendientes sin atribuirles tiempos ni certificados. Las cuatro campañas definitivas finalizaron. La reclasificación conserva los datos originales y no cambia los protocolos históricos. [Guía y configuración](pending_campaigns.md)

## Reclasificación y tiempos de las tablas

Las cuatro familias activas no contienen estados ERROR tras la reclasificación independiente de 13 RJT ex ante y cuatro RJT secuenciales. Las medias principales combinan óptimos y timeouts a 3600 s, sin separar por concurrencia. Los límites de memoria quedan excluidos e identificados. No se repitieron optimizaciones.
