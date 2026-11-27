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
