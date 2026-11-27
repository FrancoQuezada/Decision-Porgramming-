# Informativas ex ante

70 instancias y 230 registros. La campaña estándar usa cinco semillas por tamaño. En M=7, los cinco trabajos de RDP corregido con CPLEX-Default se toman del suplemento completo, incluidos sus cuatro certificados y su timeout. Conserva el tope de 10 GiB por proceso y hasta dos procesos concurrentes como protocolo propio. Las cinco observaciones sustituidas siguen en el archivo privado.

Los 30 trabajos de escalabilidad son exclusivamente IR-B&B. M=10 y M=12 tienen cinco certificados guardados por tamaño. Para M=14, 16, 18 y 20 se recuperaron 14 límites globales de memoria y seis tiempos límite. El manuscrito describe la evidencia que se tenía al preparar su tabla y sigue siendo el borrador histórico.

[Por instancia](results_by_instance.csv) · [Resumen](summary.csv) · [Catálogo y SHA-256](../../instances/informative/catalog.csv) · [Método de agregación](../../../../docs/RESULTS.md)

Las fuentes son `local_archive/experiments/results/phase4_extended`, `phase4_informative_m7_corrected_default` y `phase4_irbb_scalability`. Cada fila identifica el registro exacto.
