# Estado de implementación y evidencia

Registro del 27 de noviembre de 2026. La reorganización conserva el paquete único, los métodos científicos y el borrador LaTeX. Las fuentes se cargan por problema con las mismas funciones públicas. Los resultados se derivaron de artefactos guardados.

| Problema | Formulaciones y algoritmos | Familias y campañas | Validación |
| --- | --- | --- | --- |
| Extended Oil Wildcatter | DP y RJT del paquete, RDP independiente, adaptadores Original/Corrected, enumeración exacta e IR-B&B de carteras con caché de subconjuntos | Original M=1–8, informativa estándar M=1–8 y 10–20, controles y pilotos. Phase 4 ampliada, suplemento M=7 y escalabilidad | Comparaciones en entradas idénticas. Enumeración y RDP certifican la especialización en instancias pequeñas. Los resultados nominales del código original se etiquetan por separado |
| Sequential Extended Oil Wildcatter | DP MILP y RDP de referencia, RDP denso y reducido, RJT, DP exacto por creencias, IR-B&B FI/Legacy, reachability, cost-aware, combined, CIR-I y CIR consolidado | Original M=1–8, informativa M=1–5. Base CPLEX, extensión, comparación CIR-I y CIR consolidado | Cotas exhaustivas en casos pequeños, equivalencia de trazas en pruebas, rollback y colisiones de claves. La dominancia sobre el coste requiere fijaciones cerradas por ancestros |
| Maintenance | Diagramas finitos no-probing, evaluación exacta, IR-B&B enumerativo y relajación estructurada B/C/D con memoización exacta y actualizaciones incrementales | 22 casos sobre 18 diagramas, 405 mediciones Phase 3 y pruebas de fijación | Las cotas preservan acciones fijadas y kernels. El soporte estructural sigue la condición de separadores y dependencias. Los casos restantes usan la referencia enumerativa |

El inventario y la trazabilidad están disponibles en [los resultados](RESULTS.md), [la auditoría ex ante](../problems/oil_wildcatter/docs/phase4_source_corrections.md) y [la reproducción secuencial](../problems/sequential_oil_wildcatter/docs/table3_sequential_reproduction.md).

## Validación de la reorganización

- Julia 1.11.7, HiGHS.jl 1.26.1 y JuMP 1.32.1. Con dependencias e insumos locales, `Pkg.test()` superó 23 232 aserciones en 33 grupos. Incluyó enumeración, comprobaciones de todas las fijaciones pequeñas, adaptadores fijados, las variantes secuenciales y la reproducción de la corriente aleatoria de Table 3.
- Una copia con solo archivos publicables superó 23 051 aserciones en 26 grupos. Las auditorías de fuentes, el cotejo de Table 3 y las pruebas que usan el catálogo congelado se ejecutaron en la copia local completa.
- Python ejecutó 48 pruebas de infraestructura ex ante y 19 de planificación e informes secuenciales. Se recreó la fixture de migración desde los manifiestos y hashes de prueba vigentes para simular una migración que solo cambia el scheduler. La fixture histórica permanece local. Se ajustaron el presupuesto simulado de bloqueo y la duración de los workers ficticios para que las comprobaciones de admisión sean reproducibles. En la copia pública se ejecutaron 42 pruebas Python y se omitieron 25 que requieren archivos históricos o el catálogo original.
- CPLEX 22.1.1 y CPLEX.jl 1.1.1 superaron las comprobaciones de parámetros y los dos MILP de verificación, incluido el de 1 100 variables binarias.
- La compilación de LaTeX quedó sin verificar por ausencia de `latexmk` y `pdflatex` en este entorno. La reproducción de tiempos de Gurobi sigue pendiente de una licencia. Los tests de Table 3 usan HiGHS.
- La comparación de SHA-256 verificó las cuatro familias, los 18 diagramas de mantenimiento y la transcripción local de Table 3. La copia de publicación reconstruyó los resúmenes y la planificación ex ante. La regeneración con las referencias fijadas produjo 610 entradas y reprodujo los SHA-256 de las 80 entradas definitivas M=1–8 y de sus instantáneas originales cuando correspondía. Con el catálogo secuencial recuperado también preparó los 160 trabajos base, los 80 de extensión y los 100 informativos sin lanzar workers. No se lanzaron campañas nuevas.

## Límites de interpretación

Los repositorios de referencia conservan los commits fijados. El adaptador Original ex ante presenta defectos que quedan expuestos por las instancias informativas y que no afectan a la clasificación de la formulación del artículo. La ausencia de un óptimo certificado puede deberse a memoria, tiempo, guardas, validación numérica o falta de registro. El detalle conserva cada caso. Los certificados MILP dependen de sus tolerancias y de la evaluación física registrada.

El prototipo no-probing demuestra validez en las estructuras comprobadas. La generalidad, escalabilidad y novedad requieren evidencia adicional. El manuscrito original conserva afirmaciones y pendientes de su momento de redacción. El archivo local contiene las notas de implementación previas y la auditoría completa de campañas.
