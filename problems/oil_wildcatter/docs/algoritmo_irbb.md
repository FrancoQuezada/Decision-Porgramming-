# IR-B&B implementado para Oil Wildcatter

Descripción de la implementación local revisada el 2 de noviembre de 2026.

El algoritmo **Information Relaxation Branch-and-Bound (IR-B&B)** resuelve la
selección de pruebas del problema **Extended Oil Wildcatter ex ante**. Busca un
conjunto de pruebas y una regla posterior de perforación que maximicen el
beneficio esperado neto. La función principal es
[`solve_probing`](../code/algorithms/ProbingIRBB.jl).

La especialización combina búsqueda sobre conjuntos de pruebas con cotas
superiores por relajación de información. La decisión de perforar se optimiza
exactamente para cada combinación de resultados, sin introducirla como una
variable de ramificación. El repositorio también contiene prototipos sobre
políticas parciales para otros diagramas; su alcance se distingue al final.

## 1. Problema y supuestos

Sea $N=\{1,\ldots,M\}$ el conjunto de pruebas disponibles. Antes de observar sus
resultados se elige un subconjunto $T\subseteq N$. Después se observan los
informes de las pruebas seleccionadas y se decide si perforar.

| Símbolo | Significado | Campo de `OilInstance` |
|---|---|---|
| $O$ | Estado del yacimiento | `prior` almacena $p(O)$ |
| $S$ | Estado geológico latente | `geology` almacena $p(S\mid O)$ |
| $R_i$ | Informe de la prueba $i$ | `reports` almacena $p_i(R_i\mid S)$ si se realiza |
| $u(o)$ | Recompensa de perforar menos su coste, dado $O=o$ | `payoff` |
| $c_i\geq0$ | Coste de realizar la prueba $i$ | `costs` |

La distribución física, incluyendo la disponibilidad de informes, se factoriza
como $p(O)p(S\mid O)\prod_i p(R_i\mid S,T_i)$. El código especializado almacena
únicamente los resultados de pruebas realizadas. Para una prueba omitida, el
informe `N/A` es implícito y tiene probabilidad uno.

La implementación supone que:

- Las pruebas son pasivas: seleccionarlas no cambia el yacimiento ni la geología.
- Los informes son condicionalmente independientes dado $S$.
- Todas las pruebas se seleccionan antes de observar resultados.
- La perforación observa todos los informes seleccionados y puede ignorarlos.
- No perforar tiene utilidad cero y los costes de pruebas son aditivos y no negativos.
- No hay restricciones que acoplen las decisiones de perforación entre historias.

Estas condiciones permiten separar la optimización de la perforación por
historia. La selección secuencial de pruebas, los objetivos de riesgo y las
restricciones adicionales sobre políticas requieren otra formulación.

## 2. Oráculo exacto de un conjunto de pruebas

Para un conjunto $T$ y una tupla de resultados $r_T$, se calcula la contribución
no normalizada de perforar:

$$
g_T(r_T)=\sum_{o,s}p(o)p(s\mid o)u(o)
                  \prod_{i\in T}p_i(r_i\mid s).
$$

Esta cantidad ya incluye la probabilidad de observar la tupla. No es necesario
dividir por $p(r_T)$ ni calcular probabilidades posteriores. En historias con
probabilidad cero su contribución es cero.

La regla óptima perfora si $g_T(r_T)>0$ y no perfora en caso contrario. En un
empate a cero el código elige no perforar. El valor operativo y el valor neto son:

$$
F(T)=\sum_{r_T}\max\{0,g_T(r_T)\},
\qquad
V(T)=F(T)-c(T),
\qquad
c(T)=\sum_{i\in T}c_i.
$$

La maximización independiente es válida porque no hay acoplamientos entre
historias. Para $T=\varnothing$ existe una única tupla vacía y
$F(\varnothing)=\max\{0,\sum_o p(o)u(o)\}$.

[`OilEvaluator`](../code/evaluation/OilEvaluation.jl) elimina una vez el estado
$O$ mediante los coeficientes

$$
\alpha_s=\sum_o p(o)p(s\mid o)u(o),
\qquad
g_T(r_T)=\sum_s\alpha_s\prod_{i\in T}p_i(r_i\mid s).
$$

Después enumera las tuplas de informes de $T$. Cada evaluación nueva almacena
tanto $F(T)$ como toda su regla de perforación en una caché indexada por la
máscara `UInt64` del conjunto. La caché se crea para cada ejecución; las
consultas posteriores del mismo conjunto reutilizan el resultado exacto.

## 3. Nodos y cota por relajación de información

Cada nodo `ProbingNode` contiene dos conjuntos disjuntos:

- $A$: pruebas cuya inclusión es obligatoria (`required`).
- $B$: pruebas cuya inclusión está prohibida (`forbidden`).

Los conjuntos todavía posibles satisfacen $A\subseteq T\subseteq N\setminus B$.
Las pruebas de $N\setminus(A\cup B)$ siguen sin decidir.

En cada nodo se usa como solución factible realizar solamente $A$ y aplicar su
regla óptima de perforación. Su valor $V(A)$ puede mejorar la mejor solución
conocida, denominada *incumbente*. La cota superior implementada es:

$$
\boxed{UB(A,B)=F(N\setminus B)-c(A).}
$$

La relajación permite usar todos los informes todavía permitidos y descuenta
solo el coste de las pruebas obligatorias. No revela directamente $O$ ni $S$.

### Por qué la cota es válida

Para cualquier conjunto factible $T$, una regla de perforación que utiliza
$r_T$ puede aplicarse en el espacio de informes $r_{N\setminus B}$ ignorando
los informes adicionales. Este encaje conserva todas las políticas originales
de la familia del nodo, las pruebas obligatorias y prohibidas y sus acciones de
perforación. Los núcleos físicos $p(O)$, $p(S\mid O)$ y $p_i(R_i\mid S)$ se
mantienen: al sumar sobre informes adicionales, cada distribución condicional
aporta uno. Por tanto, la regla incorporada tiene el mismo valor operativo.

Formalmente, los informes adicionales pueden representarse como señales
potenciales auxiliares de las pruebas pasivas. Los informes efectivos de las
pruebas omitidas siguen siendo `N/A`; marginalizar las señales auxiliares
recupera los núcleos y la distribución causal originales. Esta representación
justifica la comparación; el código calcula directamente las sumas del oráculo.

Optimizar sobre ese espacio ampliado implica
$F(T)\leq F(N\setminus B)$. Además, los costes aditivos no negativos implican
$c(A)\leq c(T)$. Combinando ambas desigualdades:

$$
V(T)=F(T)-c(T)\leq F(N\setminus B)-c(A)=UB(A,B).
$$

La validez depende de este encaje de políticas y de conservar los mecanismos
causales. Si las pruebas alterasen el estado físico, esta prueba no sería
aplicable sin un argumento nuevo.

En una hoja, $A=N\setminus B$, por lo que $UB(A,B)=V(A)$ exactamente.

## 4. Búsqueda, poda y ramificación

`solve_probing` usa una pila y búsqueda en profundidad. Inicializa el incumbente
con el conjunto vacío y comienza en $(A,B)=(\varnothing,\varnothing)$. En cada
nodo sigue este orden:

1. Evalúa $V(A)$ y actualiza el incumbente si mejora estrictamente.
2. Calcula $UB(A,B)$.
3. Poda si $UB(A,B)\leq$ incumbente: ninguna continuación puede mejorar el valor.
4. Si continúa, selecciona una prueba indecisa y crea sus dos hijos.

Sea $L=N\setminus B$. La prueba elegida maximiza la pérdida de valor operativo
al retirarla del conjunto permitido:

$$
i^*\in\operatorname*{arg\,max}_{i\in L\setminus A}
       \left[F(L)-F(L\setminus\{i\})\right].
$$

Esta regla usa información operativa; no resta $c_i$ en la puntuación de
ramificación. Los empates se resuelven por el primer índice en orden creciente.
Los hijos son $(A\cup\{i^*\},B)$ y $(A,B\cup\{i^*\})$. El código apila primero
la exclusión y después la inclusión, de modo que explora primero la inclusión.

### Pseudocódigo correspondiente al código

```text
Crear evaluador exacto y caché vacía
T_mejor ← ∅
mejor ← V(∅)
pila ← [(∅, ∅)]

mientras pila no esté vacía:
    (A, B) ← extraer último nodo
    candidato ← V(A)
    si candidato > mejor:
        mejor ← candidato
        T_mejor ← A

    L ← N \ B
    ub ← F(L) − c(A)
    si ub ≤ mejor:
        continuar con el siguiente nodo

    elegir i en L \ A que maximice F(L) − F(L \ {i})
    apilar (A, B ∪ {i})
    apilar (A ∪ {i}, B)

recuperar de la caché la regla óptima para T_mejor
devolver mejor, política y certificado LB = UB = mejor
```

La ramificación divide exhaustivamente cada familia factible y la poda elimina
solo familias incapaces de mejorar el incumbente. Como el árbol es finito, al
vaciar la pila queda certificado el óptimo. El objetivo es recuperar una política
óptima; las ramas empatadas pueden podarse sin enumerar todas las soluciones.

## 5. Aritmética, resultados y coste computacional

Las probabilidades, costes, utilidades, valores y cotas usan
`Exact = Rational{BigInt}`. Las filas de probabilidades de entrada se comprueban
con tolerancia `1e-12` y después se normalizan exactamente como racionales. Las
comparaciones de poda no usan tolerancias ni estimaciones estadísticas. El
certificado corresponde al modelo racional representado, incluida esa
normalización de entradas numéricas.

El resultado `SearchResult` contiene el valor, una `OilPolicy`, las cotas finales,
el estado `:optimal_exact`, tolerancia cero, tiempo total y contadores. La política
guarda las pruebas elegidas y una acción para cada tupla de sus informes, ordenados
por índice creciente de prueba. Los contadores registran nodos visitados,
podados y expandidos, evaluaciones nuevas del oráculo y aciertos de caché.

La implementación de Oil no construye un MILP ni llama a RDP para obtener sus
cotas. La memoria y el tiempo pueden crecer exponencialmente: hay $2^M$
conjuntos y una evaluación con $k$ pruebas y $R$ estados por informe recorre
$R^k$ tuplas. El cálculo directo por tupla cuesta del orden de
$|S|\max\{1,k\}$ operaciones racionales, cuyo coste también depende del tamaño
de numeradores y denominadores. La caché almacena además las reglas completas.

`OilInstance` admite hasta 60 pruebas mediante máscaras, pero `solve_probing`
impone por defecto `max_tests=16`. Es una protección de tamaño y no una garantía
de escalabilidad. `validate_probing_bounds` limita por defecto la auditoría a
ocho pruebas. El solucionador nativo no tiene una modalidad de devolución por
límite de tiempo; algunos ejecutores experimentales controlan el proceso desde
fuera. Los tiempos de evaluación y de cota pueden solaparse y no deben sumarse
como fases independientes.

## 6. Validación y ejemplo reproducible

La validación existente en [`test/runtests.jl`](../../../test/runtests.jl) compara
IR-B&B con `enumerate_oil`, que recalcula las contribuciones conjuntas de $O,S$
sin usar los coeficientes `alpha` ni la caché del oráculo. También compara con
la formulación RDP Corrected con HiGHS sobre la misma entrada cuando está disponible la referencia fijada.
Las políticas recuperadas se reevalúan físicamente con `evaluate_policy`.

`validate_probing_bounds` recorre las $3^M$ asignaciones parciales posibles
—obligatoria, prohibida o libre para cada prueba— y comprueba que cada cota
domina el máximo exacto de su subárbol. Los tests incluyen pruebas
desinformativas, redundantes, costes heterogéneos, probabilidades nulas y
enumeración de todas las reglas de perforación en casos diminutos.

Desde la raíz del repositorio se puede ejecutar:

```sh
julia --project=. problems/oil_wildcatter/scripts/examples/probing.jl 4 26
```

Para resolver, recuperar la política y comprobar el certificado:

```julia
using DecisionProgrammingAlgorithms

x = generate_oil(4, 26)
r = solve_probing(x)

selected_tests(x, r.policy.tests)  # [3]
Float64(r.value)                  # 15.647326044591804
r.status                         # :optimal_exact

@assert evaluate_policy(x, r.policy) == r.value
@assert enumerate_oil(x).result.value == r.value
@assert r.lower_bound == r.upper_bound == r.value
@assert validate_probing_bounds(x).nodes == 81
```

El ejemplo se ejecutó durante esta revisión: visitó 25 nodos, podó 13 y realizó
16 evaluaciones nuevas del oráculo, con 82 aciertos de caché. Es una instancia
del generador Julia independiente `independent-v1`; la misma semilla en el
prototipo Python no identifica la misma instancia.

La verificación focalizada de esta descripción pasó **63 comprobaciones**:
12 instancias con $M\in\{0,2,4\}$, semilla 26 y las cuatro clases del generador;
igualdad con enumeración, reevaluación exacta, certificados y auditorías completas
de cotas; más la comparación RDP y la selección de pruebas del ejemplo. Las
auditorías cubrieron en conjunto 364 nodos parciales. La comparación del objetivo
numérico RDP usó tolerancias absoluta `1e-7` y relativa `1e-9`; el valor de su
política recuperada coincidió exactamente. Esta ejecución fue focalizada y no
sustituye una ejecución completa de la suite.

## 7. Relación con los otros IR-B&B del repositorio

[`solve_irbb`](../../../src/algorithms/IRBB.jl) es un prototipo que ramifica sobre
asignaciones de una política parcial $Z_d(h)=a$, en lugar de conjuntos de
pruebas. Completa las filas libres con la acción 1 para obtener candidatos
factibles y calcula cotas enumerando las políticas del diagrama con información
ampliada. Puede costar más que enumerar las políticas del problema original.

[`InformationRelaxation`](../../../src/relaxations/InformationRelaxation.jl) conserva
los núcleos de probabilidad y las utilidades y solo admite revelar a una decisión
nodos aleatorios anteriores. `lift_fixings` impone cada acción ya fijada en
todas las historias ampliadas que proyectan a su historia original. Este
encaje preserva la familia factible y justifica la cota por inclusión de políticas.

[`solve_reuse_irbb`](../../../src/algorithms/CachedIRBB.jl) añade las variantes B, C y D:
oráculo estructurado, caché de contextos y actualización incremental,
respectivamente. La recursión estructurada exige una condición suficiente de
observabilidad de separadores y dependencias de fijaciones. Las estructuras no
soportadas recurren a enumeración o producen una excepción explícita. Véanse
[la relajación estructurada](../../../docs/structured_relaxation.md) y
[los resultados de fase 3](../../maintenance/docs/phase3_results.md).

Estos desarrollos amplían los ejemplos estudiados, pero no establecen un
solucionador competitivo para diagramas de influencia arbitrarios. La
especialización Oil descrita en este documento permanece separada de ellos.
En Decision Programming, un *path* es una asignación de estados; esta búsqueda
no es un algoritmo de camino mínimo sobre un grafo dirigido.

## 8. Fuentes y límites de la evidencia

La estructura Oil se contrastó con la sección 4.3, figura 2 y tabla 5 de
[Terho et al. (2026), versión local v2](https://arxiv.org/abs/2601.08460v2).
La semántica de políticas y asignaciones corresponde a
[Salo, Andelmin y Oliveira (2022)](https://doi.org/10.1016/j.ejor.2021.12.013).
La monotonía de información y la cota para ramificación por una prueba tienen
antecedente explícito en Ma et al. (2024), sección 3.1, lemas 1–2; sus referencias
y huellas locales constan en [sources.toml](../../../docs/sources.toml).

Una diferencia concreta respecto al lema 2 de Ma et al. es el candidato factible:
ese lema utiliza todas las pruebas permitidas, $N\setminus B$, mientras que este
código utiliza solo $A$. Ambos son factibles; la cota superior tiene la forma
indicada en dicho lema. No se atribuye novedad metodológica a esa cota.

El generador original preservado recrea generadores aleatorios con la misma
semilla dentro de bucles. La [auditoría de fuentes](original_generator_audit.md)
documenta filas condicionales idénticas y valor de información nulo en las
instancias auditadas, además de discrepancias de formulación e índices. Las
entradas informativas independientes se mantienen identificadas por separado.
Resolver rápidamente entradas desinformativas no demuestra ventaja computacional.

Para el estado acumulado de evidencia, comparaciones y asuntos abiertos, véanse
[STATUS.md](../../../docs/STATUS.md), [la formulación matemática](../../../docs/mathematical_formulation.md)
y [la revisión bibliográfica](../../../docs/literature.md). Esta descripción documenta el
código existente y su alcance; no establece superioridad computacional ni
generalidad adicional.
