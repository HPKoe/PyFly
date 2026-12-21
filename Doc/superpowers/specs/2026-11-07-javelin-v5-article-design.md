# Diseño — Artículo final Javelin_FlightModel_v5.tex (revista IJMSPAS)

Fecha: 2026-11-07
Estado: **pendiente de aprobación** (revisión de builder completada; decisiones del
socio incorporadas abajo, ver "Decisiones tomadas")

## Intención

Reescribir `Doc/Paper1/Javelin_FlightModel_v5.tex` como artículo **nuevo, limpio y final**,
listo para someterlo a una revista de referencia en física del deporte
(International Journal of Medicine & Science of Physical Activity & Sport).

- Fuente de contenido: `Doc/Paper1/Javelin_FlightModel_v3.tex` (estructura bibliográfica,
  modelo de geometría, validación con atletas).
- Criterio del colaborador aplicado: **v₀ = 30 m/s como velocidad de referencia**
  (`ToDo/Comunicado.md`, observación 1).
- Sin ninguna referencia a versiones anteriores, auditorías, correcciones ni ramas:
  el artículo se lee como un trabajo autónomo.
- Todos los resultados numéricos proceden de CSV/JSON regenerados con el modelo corregido.

## Goals

1. Artículo con estructura lógica de revista (IMRaD), en inglés, compilable con
   `pdflatex → bibtex → pdflatex → pdflatex` sin errores ni referencias sin resolver.
2. Caso de referencia v₀ = 30 m/s en todos los análisis principales.
3. Integrar: desarrollo del software, verificación numérica, perfiles de vuelo,
   óptimo vs velocidad de lanzamiento, **influencia del viento**,
   **propiedades de la jabalina**, **comparación hombre/mujer** y
   **validación con 28 atletas**.
4. Regenerar con el modelo corregido los análisis que hoy están calculados con el
   modelo antiguo (barrido de viento, datos de atletas) — no se copian cifras obsoletas.
5. Cifras del manuscrito generadas desde CSV mediante scripts (cero números escritos a mano).

## Non-goals / anti-goals

- No mencionar v3/v4/v5, auditorías, "correcciones", ramas ni retractaciones.
- Incluir una **subsección corta de descomposición pitch/sideslip** en el Modelo
  (decisión del socio: responde directamente la pregunta del colaborador).
- No cambiar la física del modelo (ya corregida y verificada en fases 1–4).
- No incluir `Article2-base.tex` ni resultados de `results_v0_30/` sin regenerar.

## Restricciones

- Conversación en español; manuscrito, scripts y comentarios en inglés.
- Fuente única de parámetros: `src/javelin/physics/params.py`; sin overrides globales.
- Sin `xfail`/`skip` ni tolerancias relajadas para hacer pasar un test.
- Ejecuciones largas con timeout amplio (sin prisa, según indicación del usuario).
- `OldStructure/` y `DataCSV/` no se modifican.

## Análisis a regenerar (entrada → salida)

| # | Análisis | Estado actual | Acción | Salida |
|---|---|---|---|---|
| 1 | Barrido de viento 72 direcciones | `results_v0_30/optimal_per_wind.csv` — modelo antiguo, simetría rota (Δ=11.8 m); warnings numpy overflow en `wind_sweep.py` | Regenerar con modelo corregido + arreglar warnings + verificar simetría φ↔180−φ | `results/wind_sweep.csv` + figuras polares |
| 2 | Validación 28 atletas | `Doc/athlete_results.csv` — penalidad −27 % calculada con modelo antiguo | Reprocesar los 28 CSV con `simulate_release` corregido | `results/athlete_validation.csv` + scatter |
| 3 | Propiedades de la jabalina | No existe | Nuevo barrido de sensibilidad: m, x_com, I⊥, A_ref, L dentro de rangos WA | `results/property_sensitivity.csv` + curvas |
| 4 | Jabalina femenina | `segments.py` tiene geometría pero sin análisis | Calcular parámetros (m, L, x_com, I) + vuelos/óptimo mujer vs hombre | `results/mens_womens_comparison.csv` + tabla |
| 5 | Óptimo vs v₀ | `results/optimal_vs_v0.csv` — ya corregido (11 velocidades, 24–34 m/s) | Reutilizar tal cual | — |
| 6 | Perfiles a 30 m/s | `results/phase4_*.csv` — ya corregidos | Reutilizar tal cual | — |
| 7 | Coeficientes aerodinámicos | Figura antigua en `figures/aero_coefficients.png` | Regenerar desde `params.py` | `Doc/Paper1/figures/` |

Nota sobre `wind_sweep.py`: arreglar los `RuntimeWarning: overflow/invalid`
(origen: pasos con estados no finitos en el barrido) y actualizar el chequeo V4
del script (solo comprobaba el signo de z) a igualdades de simetría
R(φ) = R(180°−φ), z(φ) = −z(180°−φ). Baseline del barrido: configuración
estándar del estudio (θ=36°, α=8°) a v₀=30 m/s — o el óptimo aún aire;
se decide en la fase de ejecución y se documenta en el CSV.

## Estructura del artículo (secciones)

1. **Introduction** — bibliografía de la v3 (Best, Hubbard, Seo, Bartlett, etc.),
   motivación, contribuciones del trabajo.
2. **Model**
   - 2.1 Coordinate frames and conventions (X=FWD, Y=UP, Z=LAT; cuaternión scalar-last)
   - 2.2 Javelin geometry and inertia (modelo hollow-shell de 5 segmentos, hombres y mujeres)
   - 2.3 Aerodynamic model (C_D(α), C_L(α) de Best et al.; nota del área de referencia;
     descomposición de fuerzas; momento de cabeceo)
   - 2.4 Equations of motion (6-DOF, cuaterniones)
   - 2.5 Software architecture (tabla de módulos `src/javelin/`)
3. **Numerical methods and verification** — RK4, detección de impacto punta/cola,
   batería de tests (vacío, planaridad, simetría, convergencia temporal), criterios de validez.
4. **Results**
   - 4.1 Reference flight profiles at v₀ = 30 m/s (3 casos, tabla + trayectorias)
   - 4.2 Optimal release configuration vs release speed (tabla/figura desde CSV; responde
         a la pregunta del colaborador sobre dependencia con v₀)
   - 4.3 Wind influence (polares, simetría especular restaurada)
   - 4.4 Sensitivity to javelin properties
   - 4.5 Men's vs women's javelin
   - 4.6 Validation against 28 athlete recordings
5. **Discussion** — implicaciones de entrenamiento, limitaciones (CP fijo, dominio de
   validez de los polinomios, sin amortiguamiento de cabeceo, sin flexibilidad).
6. **Conclusions**

Figuras previstas (todas regeneradas desde CSV/scripts):
coeficientes aerodinámicos, trayectorias de los 3 casos, óptimo vs v₀,
polares de viento (θ*, α*, ΔR), sensibilidad de propiedades, comparación
hombre/mujer, scatter de atletas.

## Entregables

- `Doc/Paper1/Javelin_FlightModel_v5.tex` reescrito (sobrescribe el actual, que es un
  borrador con referencias a versiones) + PDF compilado.
- Scripts generadores en `scripts/` con prefijo `_gen_` para cada análisis nuevo.
- CSVs en `results/` con cabecera de procedencia (commit, parámetros, malla).
- Tablas LaTeX generadas desde CSV (script que emite los fragmentos `*.tex` de tabla).

## Enfoques considerados

- **A (elegido)**: reescritura completa con estructura IMRaD de revista.
- **B (descartado)**: mantener el esqueleto de la v3 y actualizar cifras — arrastra
  estructura de informe técnico ("Usage Example" en verbatim, "Objective" numerada).

## Decisiones tomadas (tras revisión de builder y socio)

1. **Plantilla**: genérica (`article` + `apalike` + `SportMech.bib`) hasta recibir la
   guía de autores de IJMSPAS; bloque de autores vacío para rellenar.
2. **Implicaciones de entrenamiento**: se mantienen en la Discusión, reportando
   honestamente las cifras corregidas aunque la penalidad salga menor que en la v3.
3. **Pitch/sideslip**: subsección corta en el Modelo (2.3b), respondiendo la
   pregunta del colaborador.
4. **Sensibilidad de propiedades**: barrido sobre m, x_com, I⊥, L dentro de rangos
   World Athletics. **Se excluye A_ref**: los coeficientes de Best et al. absorben
   el área, así que variarla por separado rompería la autoconsistencia del par
   (esto se documenta en el artículo en lugar de silenciarlo).
5. **Archivo del borrador actual**: el `Javelin_FlightModel_v5.tex` actual (narrativa
   de correcciones) se copia a `Doc/Paper1/archive/Javelin_FlightModel_v5_corrections.tex`
   antes de sobrescribirlo. El borrador no está commiteado; se hará commit del estado
   actual del trabajo antes de regenerar, para que las cabeceras de procedencia
   (commit en CSV) sean estables.
6. **Validación de atletas**: se ejecuta a las v₀ medidas (~21 m/s), no a 30 m/s;
   se declara explícitamente en el artículo. Requiere un script nuevo
   (`scripts/_gen_athlete_validation.py`) que reutilice `processor.py` para extraer
   parámetros de lanzamiento y `simulate_release` para el vuelo corregido.
7. **Ruta de figuras**: todas las figuras nuevas en `Doc/Paper1/figures/`.
8. **Pipeline de aceleración de la v3** (modelo de tres regímenes): se conserva como
   subsección de Métodos de datos (fuente de los parámetros de lanzamiento).
9. **Caso (c) de perfiles**: se deriva de `optimal_vs_v0.csv` con comprobación de
   consistencia, no se hardcodea.
10. **Baseline del barrido de viento**: óptimo en aire quieto a v₀=30 m/s tomado de
    `optimal_vs_v0.csv`, viento 5 m/s, 72 direcciones; documentado en cabecera CSV.
11. **Chequeos del script de viento**: simetría R(φ)=R(180°−φ), z(φ)=−z(180°−φ);
    warnings numpy overflow/invalid investigados y eliminados.
12. **Proveniencia de la jabalina femenina**: geometría "typical" de `segments.py`
    se declara como especificación de referencia (World Athletics), y se usa el
    mismo par de coeficientes Best et al. con nota de limitación (o
    `bestLadiesJavelinAerodynamics1987` si la bib lo permite — decisión de ejecución).

## Qué queda al implementador

Ejecutar en orden: regenerar análisis 1–4 y 7 → generar figuras → emitir tablas
LaTeX desde CSV → reescribir el `.tex` → compilar en ciclo completo → verificar
que todo número del manuscrito aparece en algún CSV.
