# Fix_7.11.2026 — Corrección física del núcleo, consistencia de parámetros y reproducibilidad

**Proyecto:** Python implementation for the modeling and flight simulation of a javelin
**Sustituye a:** `Fix_4.11.2026.md` (ese prompt queda como histórico; no lo sigas)
**Origen:** auditoría independiente del colaborador sobre el trabajo entregado tras `Fix_4.11.2026.md`
**Idioma:** este prompt está en español. Manuscrito, comentarios de código, informes y mensajes al colaborador van **en inglés**.

---

## 0. Qué ocurrió y qué implica

La auditoría del trabajo anterior reporta fallos de fondo, no cosméticos. Resumen de lo reportado (**cada punto debe ser reproducido por ti en la Fase 0 antes de aceptarlo**):

| # | Hallazgo reportado | Dónde |
|---|---|---|
| A | La sustentación se aplica como `v̂ × ẑ_b`, que es una fuerza **lateral** (perpendicular al plano de ataque), no una sustentación en el plano vertical. En un lanzamiento planar, sin viento ni spin, la deriva lateral debería ser exactamente cero; el código da desvíos de hasta ≈19 m. | `equations_6dof.py:227-233`, `aerodynamics.py:199-205`; la fórmula también está en la ec. (10) del manuscrito |
| B | `Javelin.orientation_quat` devuelve el cuaternión en orden scipy `[x,y,z,w]`, pero `_quat_multiply` y la derivada lo interpretan como `[w,x,y,z]`. Con identidad y ω_y = 1 rad/s durante 1 s se obtiene −1 rad en lugar de +1 rad. | `javelin_class.py:183-185`, `equations_6dof.py:28-48, 131-133` |
| C | El optimizador maximiza solo `range = y_impact[0]` (coordenada x del COM), no la distancia real ni penaliza la deriva lateral. | optimizador |
| D | `run_height_sweep` asigna `_RELEASE_HEIGHT_OVERRIDE` pero nunca lo pasa al optimizador: todas las alturas se evalúan a 2.0 m. | `scripts/optimize_vs_v0.py:75-107` |
| E | La simetría especular no está corregida: `optimal_per_wind.csv` da 90° → 61.83 m frente a 270° → 73.65 m. El test `test_range_symmetry_is_broken_documented` está marcado `xfail`. El chequeo V4 de `wind_sweep.py` solo comprueba `z90 > 0` y `z270 > 0`. | `tests/unit/test_symmetry.py`, `wind_sweep.py` |
| F | Área de referencia inconsistente: la Tabla 2 de v4 declara `A_ref = 4.91×10⁻⁴ m²` (πR²), pero el código usa `DEFAULT_AREA = REFERENCE_AREA = 0.04725 m²` (≈96×), heredado de `Sk` del código legacy. | Tabla 2, `params.py`, rutinas aerodinámicas |
| G | La tabla de optimización vs v₀ no es reproducible: valores distintos a los publicados (24 m/s: 48.70 vs 45.9; 27 m/s: 57.96 vs 55.7; 33 m/s: 79.64 vs ≈80.2), no existe `optimal_vs_v0.csv`, el paso de malla por defecto es 1° (no 3°) y faltan 25, 26, 28–32 y 34 m/s. | tabla v4, `optimize_vs_v0.py` |
| H | Cotas de búsqueda incompatibles entre secciones: α₀ ∈ [−5°,25°] (§8.1), α* = −7.1° (§8.2), [−15°,25°] en el barrido de viento y −5° en la tabla. Los 70.3 m y 67.2 m salen de espacios distintos. | v4 §8, scripts |
| I | La rutina aerodinámica calcula `α_total = arccos(ẑ_b·v̂) ∈ [0°,180°]` (sin signo), mientras el optimizador usa un α firmado construyendo el eje a θ+α. Un "α = −7.1°" no es comparable con los α positivos de la literatura. | optimizador vs aerodinámica |
| J | La Figura 2 con polares de viento no está en v4; está en `Article2-base.tex`, que sigue en v₀ = 22 m/s con resultados antiguos. Se mezclaron dos manuscritos. | `Article2-base.tex` vs v4 |
| K | En régimen de trompo el α supera 90° durante 15–43 % del vuelo y los coeficientes quedan **congelados por *clipping* a 90°**. El "óptimo" de 70.3 m se obtiene en ese régimen y no es un vuelo de jabalina válido. | resultados a 30 m/s |

Lo que la auditoría da por correcto y **no debes deshacer**: el signo de `d_CP` (corregido en las tres rutinas y en el texto), la definición de `v_air` en la Tabla 1, el *clipping*/detección de NaN y el método de descomposición pitch/sideslip (aunque ahora debe revisarse a la luz de A, B e I).

**Consecuencia:** ningún resultado numérico de v3, v4 ni `Article2-base.tex` (alcances, óptimos, tablas, figuras) puede reutilizarse ni citarse hasta regenerarlo con el código corregido. El "óptimo" de 70.3 m queda **retractado**.

---

## 1. Reglas de trabajo (no negociables)

1. **Pruebas primero (rojo → verde).** Para cada hallazgo, escribe primero una prueba que **falle con el código actual**, guarda su salida, corrige y vuelve a ejecutar hasta verde. Si una prueba no falla con el código actual, el hallazgo **no está reproducido**: dilo explícitamente en el informe con la evidencia; no lo "arregles" por fe.
2. **Prohibido ocultar fallos:** no uses `xfail`, `skip`, tolerancias holgadas ni *clipping* silencioso para que una prueba pase. Un test de simetría o de planaridad con tolerancia de décimas de metro no sirve (ver tolerancias en el Anexo).
3. **Prohibido ajustar parámetros para obtener un resultado deseado** (alcance, ángulo óptimo). Los parámetros se justifican por fuente o por medición, no por el resultado.
4. **Una sola fuente de verdad** (`params.py` o equivalente) para: masa, longitud, x_com, inercias, `A_ref`, coeficientes, cotas de búsqueda, paso de malla, tolerancias del integrador, altura de suelta, v₀. Sin variables globales de "override": las alturas, velocidades, etc. se pasan como **argumentos**.
5. **Cero números escritos a mano en el manuscrito.** Todas las tablas y cifras del texto se generan desde CSV/JSON producidos por scripts (p. ej. `tables/*.tex` incluidos con `\input`). Cada CSV guarda en la cabecera: commit/fecha, parámetros usados, cotas y paso de malla.
6. **Honestidad verificable:** cada afirmación del informe ("se actualizó X", "la prueba pasa") debe ir acompañada del comando ejecutado y la ruta del archivo de salida (*evidence log*). No declares "todas las figuras y tablas actualizadas" sin una comprobación automática (`grep` de valores obsoletos como `28 m/s`, `22 m/s`, `70.3`, `46.7`).
7. **Detén el flujo ante contradicciones.** Si tras las correcciones persiste una deriva lateral en vuelo planar, o la simetría sigue rota, **detente** e informa; no pases a las fases siguientes.
8. **Un solo manuscrito maestro.** Antes de escribir, identifica cuál es el documento maestro (v4 o `Article2-base.tex`). Si hay duda, pregunta. El resultado final es `Javelin_FlightModel_v5.tex` (sin sobrescribir v4); `Article2-base.tex` queda marcado como *legacy* y nada de él se reutiliza sin regenerarlo.
9. **Compilación completa** tras cada cambio del manuscrito: `pdflatex → bibtex → pdflatex → pdflatex`, sin errores ni referencias indefinidas. Claves BibTeX existentes: `hatton2007optimising`, `pavlovic2020biomechanical`, `bestOptimalJavelinRelease1995`, `kohler2024acceleration`, `kohler2023energy`, `bestLadiesJavelinAerodynamics1987`, `gonzalez-martinezDeterminacionPropiedadesAerodinamicas2019`, `abeyratne2014convention`, `gupta2024introduction`. Toda cita nueva lleva DOI verificado. Si no puedes verificar un dato de la literatura, márcalo `TODO(verify)`.

---

## 2. Fase 0 — Reproducir los hallazgos (sin modificar código de producción)

Crea una rama o carpeta `audit/` y escribe, ejecuta y guarda la salida de:

- **P0-A (planaridad):** v₀ = 30 m/s, h = 2.0 m, aire en calma, sin spin, orientación en el plano de lanzamiento; casos (θ, α firmado) = (36°, +8°), (36°, 0°), (36°, −8°), (44.5°, −7.1°), (39°, −5°). Registrar alcance, deriva lateral, tiempo de vuelo, α final y fracción del vuelo con α > 90°. Comparar con la tabla del hallazgo A.
- **P0-A2 (geometría de fuerza):** función aerodinámica aislada con v̂ y ẑ_b en el plano vertical; imprimir la fuerza en ejes mundo. Comprobar si tiene componente lateral.
- **P0-B (cuaternión):** orientación identidad, ω_y = 1 rad/s, 1 s, sin gravedad ni aerodinámica; imprimir el vector de rotación resultante.
- **P0-E (simetría):** releer `optimal_per_wind.csv` y calcular Δ para pares φ/−φ.
- **P0-F (área):** imprimir el `A_ref` que usa realmente cada rutina y el que declara la Tabla 2.
- **P0-D (altura):** comprobar si `run_height_sweep` produce resultados distintos al variar la altura.

**Salida de la fase:** `audit/phase0_report.md` con una tabla "hallazgo → reproducido / no reproducido / parcial", comando y salida. **Puerta 0:** continúa solo con esta tabla completa.

---

## 3. Fase 1 — Física del núcleo

### 3.1 Convención de ejes (hacerla explícita y única)

El manuscrito (§5.1) declara Z vertical hacia arriba; los hallazgos sugieren que el código usa *y* vertical y *z* lateral. Define **una** convención (recomendado: X = dirección de lanzamiento, Y = lateral, Z = arriba, sistema dextrógiro, como el manuscrito), con nombres simbólicos (`UP`, `FWD`, `LAT`) usados por todo el código y las pruebas. Si refactorizar es arriesgado, documenta el mapeo en un solo módulo y accede siempre mediante esos nombres. El texto, las figuras y los CSV deben usar la misma convención y etiquetarla.

### 3.2 Fuerza aerodinámica (corrige A)

Definiciones (siguiendo la física, no el código heredado):

- Velocidad del cuerpo respecto al aire: `v_rel = ṙ − v_wind`, `V = ‖v_rel‖`, `v̂ = v_rel / V`.
- Presión dinámica: `q = ½ ρ V² A_ref`.
- **Arrastre:** opuesto al avance relativo: `F_D = −C_D(α) q v̂`.
- **Sustentación:** perpendicular a `v̂` **dentro del plano que contiene `v̂` y `ẑ_b`**, orientada hacia el lado de la punta:
  `ẑ_⊥ = ẑ_b − (ẑ_b·v̂) v̂`, `ê_L = ẑ_⊥ / ‖ẑ_⊥‖` si `‖ẑ_⊥‖ > ε`, y `ê_L = 0` si no (α = 0° o 180°, donde la sustentación es nula; documenta ε).
  `F_L = C_L(α) q ê_L`.
- `α_total = arccos(ẑ_b·v̂) ∈ [0°,180°]` se usa para consultar `C_D, C_L`. El signo de la sustentación sale automáticamente de `ê_L`: con el eje por encima de la velocidad, `ê_L` apunta hacia arriba; con el eje por debajo, hacia abajo.
- Los coeficientes `C_D(α)`, `C_L(α)` deben estar definidos con **esta misma convención de dirección de sustentación** y con el **mismo `A_ref`** que usa el código (ver Fase 2). Si la fuente de los coeficientes usa otra convención, conviértela y documéntalo.

Corrige la fórmula en **ambas** rutinas (`equations_6dof.py` y `aerodynamics.py`) eliminando la duplicación: una sola función `aero_force_moment(...)` usada por ambas. Corrige también la **ec. (10) del manuscrito**, que escribe `(v̂_air × ẑ_b)/‖·‖` y contradice su propia descripción ("en el plano definido por v_air y ẑ_b").

### 3.3 Momento aerodinámico

`M = r_CP × F_aero`, con `r_CP = −d_CP ẑ_b` (el CP queda **detrás** del COM; `ẑ_b` apunta del COM a la punta) y `d_CP = L/2 − x_com > 0` mientras el CP se modele en el punto medio. Con la fuerza en el plano de ataque, `M` debe ser un momento de **cabeceo** (perpendicular al plano), no de balanceo (*roll*). Verifica numéricamente que a α = 8° el momento dominante es de cabeceo y restaurador. Evalúa si hace falta un término de **amortiguamiento de cabeceo** (físicamente presente en el vuelo real); si lo incluyes, cita la fuente y marca el coeficiente como parámetro; si no, documenta la omisión como limitación.

### 3.4 Cinemática de actitud (corrige B)

- Elige **una** convención de cuaternión en todo el código (recomendado: escalar al final `[x,y,z,w]`, la de `scipy.spatial.transform.Rotation`) y úsala en el estado, en `_quat_multiply`, en la derivada y en `orientation_quat`. Documéntala en el docstring del módulo.
- Define en qué marco se expresa ω del estado (el manuscrito usa ω en el marco del cuerpo). Para ω en el cuerpo: `q̇ = ½ q ⊗ (ω_b, 0)`. Para ω en el mundo: `q̇ = ½ (ω_w, 0) ⊗ q`. Implementa la que corresponda al estado y comprueba con la prueba K2 del Anexo que distingue ambas.
- Renormaliza `q` tras cada paso; no uses la normalización como parche de una derivada incorrecta.
- Dinámica rotacional en el cuerpo: `I ω̇ + ω × (I ω) = M_b`, con `I = diag(I⊥, I⊥, I∥)`. Verifica que `M` se pasa en el mismo marco que ω.

### 3.5 Evento de aterrizaje y alcance medido (corrige parte de C)

- El impacto **no** es "COM a altura cero". La posición de la punta es `r_tip = r + x_com ẑ_b` y la de la cola `r_tail = r − (L − x_com) ẑ_b`. Evento terminal: `min(z_tip, z_tail) = 0` (primer contacto con el suelo).
- Validez del aterrizaje: el primer contacto debe ser la punta (`z_tip ≤ z_tail` en ese instante). Registrar el ángulo de actitud al impacto.
- **Alcance:** distancia horizontal desde la proyección del punto de suelta hasta el punto de contacto de la **punta** (`d = √(X² + Y_lat²)`); deja como parámetro un desfase opcional del arco de lanzamiento si se quiere una "distancia oficial". Reporta siempre `X`, `Y_lat` y `d`.
- Aviso de posición de partida: la suelta ocurre a la altura de la mano, que no es la del COM si el eje está inclinado; documenta la convención de `h` (altura del COM) y su relación con la mano.

### 3.6 Dominio de validez (corrige K)

Elimina el *clipping* silencioso de α a 90°. En su lugar:

- Las tablas de coeficientes cubren α ∈ [0°, α_max_tabla]; si el estado sale del dominio, la simulación marca `out_of_validity = True` con el instante, **no** congela los coeficientes.
- Una simulación es **válida** solo si: (i) α_total ≤ 90° durante todo el vuelo (o el umbral que fijes y justifiques), (ii) aterriza de punta, (iii) en el caso planar `|Y_lat|` ≤ tolerancia numérica, (iv) no hay NaN/Inf. Función `validate_flight(result) -> (ok, reasons)` usada por optimizador, barridos y tablas.
- Las corridas inválidas se **excluyen** de óptimos y gráficas y se **cuentan e informan** (p. ej. "37 de 361 candidatos inválidos").

**Puerta 1:** todas las pruebas del Anexo (grupos A, K, V, P, L) pasan **sin xfail**. Si el vuelo planar sigue derivando, detente.

---

## 4. Fase 2 — Consistencia de parámetros

### 4.1 Área de referencia y coeficientes (corrige F)

1. Localiza el origen de `DEFAULT_AREA = REFERENCE_AREA = 0.04725 m²` (heredado de `Sk` en el código legacy) y qué representa físicamente (¿área en planta?, ¿frontal?).
2. Determina con qué área están definidos los valores `C_D`, `C_L` (o las curvas CFD de `gonzalez-martinezDeterminacionPropiedadesAerodinamicas2019` y los datos de `bestLadiesJavelinAerodynamics1987`/`bestOptimalJavelinRelease1995`) y con qué convención de dirección de sustentación.
3. Elige **un** `A_ref` coherente con esos coeficientes, escríbelo en `params.py`, úsalo en todas las rutinas y genera la Tabla 2 **desde `params.py`**.
4. Control independiente: calcula la fuerza de arrastre a 30 m/s con α ≈ 0° y compárala con valores publicados (CFD/túnel) citados. No ajustes `A_ref` ni los coeficientes para acercarte a un alcance objetivo.
5. Informa la **sensibilidad**: cómo cambian el alcance y el ángulo óptimo si `A_ref` (o los coeficientes) varían ±20 %, para que se vea cuánto dependen las conclusiones de esta elección.

### 4.2 Cotas y malla de búsqueda (corrige H)

- Define en `params.py` (una vez) las cotas de θ₀ y de α₀ **firmado en el plano** y el paso de malla. Valores provisionales a confirmar con literatura citada; no las cambies entre secciones.
- Define y reporta **el mismo α**: `α_p` (firmado, en el plano de cabeceo, `α_p = atan2(w,u)` del método de descomposición) para informes y comparaciones con la literatura; `α_total` (sin signo) para consultar coeficientes. Comprueba la identidad `cos α_total = cos α_p · cos β`. En el manuscrito indica explícitamente cuál se compara con cada fuente y qué signo usa esa fuente.
- La optimización usa **dos etapas** (malla gruesa + refinamiento local, p. ej. Nelder–Mead o SLSQP desde varias semillas) para que el resultado no dependa del paso de malla. Reporta si el óptimo toca una cota (señal de óptimo artificial) y qué tan plana es la superficie (región con alcance a menos de 0.1 m del máximo).

**Puerta 2:** una prueba verifica que el `A_ref` de `params.py`, el usado por la aerodinámica y el impreso en la tabla generada son idénticos, y que las cotas son únicas.

---

## 5. Fase 3 — Optimización y barridos

### 5.1 Objetivo

Maximizar `d` (distancia del contacto de la punta, §3.5) **sujeto a** las condiciones de validez de §3.6. En el caso planar, `Y_lat ≠ 0` no es una "penalización": es un **fallo de prueba**. En el escenario 3D con viento o spin, reporta `d`, `X` e `Y_lat` por separado.

### 5.2 Barrido v₀ (corrige G)

`optimize_vs_v0.py` ejecuta **v₀ = 24, 25, …, 34 m/s** (paso 1 m/s, los once valores), con las cotas y el paso únicos de §4.2, y escribe `results/optimal_vs_v0.csv` (v₀, θ₀*, α_p*, α_total*, d*, X*, Y_lat*, tiempo de vuelo, α máximo, ángulo de actitud al impacto, nº de candidatos válidos/inválidos, ¿cota activa?). La tabla y la gráfica del manuscrito se generan **desde ese CSV**. Estudia dθ₀*/dv₀ y si es mayor que la incertidumbre práctica de un lanzador.

### 5.3 Barrido de altura (corrige D)

Pasa `release_height` como argumento explícito a todo el pipeline (sin override global). Prueba obligatoria: en vacío, el alcance debe coincidir con la fórmula analítica y crecer con h; en aire, el cambio con h debe ser consistente con ese orden de magnitud. Solo si la prueba pasa se redacta cualquier afirmación sobre la dependencia con la altura.

### 5.4 Barrido de viento y Figura polar (corrige E y J)

- Define el ángulo del viento (0° = ?, sentido de giro, "viento desde" o "hacia") y la **magnitud** del viento; imprímelos en la figura y en el pie.
- Con spin nulo y yaw inicial nulo: `X(φ) = X(−φ)` y `Y_lat(φ) = −Y_lat(−φ)`. Con spin: `X(φ, +ω∥) = X(−φ, −ω∥)`. El chequeo del script debe comprobar **estas igualdades**, no solo el signo de `z`.
- Regenera las polares a v₀ = 30 m/s con el código corregido. Si el diseño de la figura se mantiene (ejes polares), asegúrate de `set_theta_zero_location`, `set_theta_direction`, conversión a radianes y de no duplicar 0°/360°.

**Puerta 3:** `optimal_vs_v0.csv` completo y reproducible por un solo comando; prueba de simetría en verde.

---

## 6. Fase 4 — Perfil de vuelo a 30 m/s (el estudio que faltaba)

Con el código corregido y solo entonces:

1. **Tres casos comparables** (mismas cotas, mismo `A_ref`): (a) lanzamiento típico de atleta, (b) lanzamiento "recomendado" de la literatura (**cita la fuente y define el α que usa**; si no la verificas, `TODO(verify)`), (c) el óptimo del modelo.
2. **Series temporales** (CSV + figura): `x(t), y(t), z(t)`, `V(t)`, `θ(t)` (ángulo de la velocidad), `ϑ(t)` (actitud), `α_p(t)`, `α_total(t)`, `β(t)`, `q(t)`, `M_x(t), M_y(t), M_z(t)`.
3. **Tabla de diagnóstico** por caso: alcance `X`, deriva `Y_lat`, distancia `d`, tiempo de vuelo, altura máxima, α de impacto, fracción del vuelo con α > 90°, actitud e velocidad de impacto, ¿aterriza de punta?, ¿válido?
4. **Invariantes** (ver Anexo): planaridad, simetría, rotación libre con ω conocido, energía en vacío.
5. **Convergencia temporal:** `dt = 0.02, 0.01` y paso adaptativo con tolerancias estrictas; las diferencias de `d` deben ser < 1×10⁻³ m (fija el valor y justifícalo).
6. **Conclusión explícita en el texto:** si algún caso incumple la validez de §3.6, no se presenta como alcance de jabalina ni como recomendación de entrenamiento; se declara fuera del dominio de validez del modelo.

No presupongas el resultado: tras corregir A y B el óptimo puede cambiar mucho, o el modelo puede resultar válido solo en una región reducida. Informa lo que salga.

---

## 7. Fase 5 — Manuscrito (`Javelin_FlightModel_v5.tex`)

- Corregir la **ec. (10)** (dirección de sustentación), la ec. (11) y el texto asociado (momento de cabeceo, CP detrás del COM), y añadir el marco de ejes único de §3.1.
- Corregir la **Tabla 2** y todo valor de `A_ref` desde `params.py`; indicar el origen del área y de los coeficientes.
- Reescribir la descripción del **objetivo de optimización** (distancia de la punta, validez) y del **evento de aterrizaje**.
- Sustituir las secciones de resultados (§6, §8) y la tabla v₀ por las generadas de CSV; incluir la Figura polar regenerada y el perfil a 30 m/s (Fase 4).
- Añadir **"Verification tests"** (resumen del Anexo con tolerancias) y **"Validity domain and limitations"** (dominio de α, CP fijo en el punto medio frente a COP(α) de la CFD, ausencia o presencia de amortiguamiento, coeficientes constantes frente a curvas).
- Nota de **errata/retractación** en el informe (no necesariamente en el artículo): lista las afirmaciones previas retiradas (óptimo 70.3 m, tabla v₀ anterior, "aumento monótono con la altura", "simetría restaurada a 0.1 m", "todas las figuras actualizadas a 30 m/s").
- Revisar en `SportMech.bib` el campo `journal` vacío de `bestOptimalJavelinRelease1995` (*Journal of Applied Biomechanics*).
- Compilación completa y reporte de páginas/avisos/referencias.

---

## 8. Fase 6 — Informe y respuesta al colaborador

`Fix_7.11.2026_report.md` (en inglés) con:

1. Tabla hallazgo A–K → reproducido / no / parcial → corrección → prueba que lo cubre → efecto numérico antes/después.
2. *Evidence log*: comandos y rutas de salida.
3. Lista de afirmaciones retiradas (§7).
4. Resultados regenerados (resumen) y estado de validez.
5. Borrador de respuesta breve al colaborador: reconoce los errores de fondo (dirección de la sustentación, orden del cuaternión), indica que los resultados anteriores quedan retirados, enumera las pruebas nuevas y adjunta los CSV y figuras regenerados. **No envíes cifras que no estén respaldadas por los CSV de esta fase.**

Material de planificación del siguiente artículo (otros tipos de jabalina, jabalina femenina): conservar `next_paper_notes.md` tal cual; **no avanzar** en eso hasta pasar la Puerta 3.

---

## 9. Puertas de control y condición de parada

| Puerta | Condición para continuar |
|---|---|
| 0 | `phase0_report.md` completo, con estado de cada hallazgo |
| 1 | Pruebas A, K, V, P, L en verde, sin `xfail`; vuelo planar con deriva dentro de tolerancia numérica |
| 2 | `A_ref`, coeficientes y cotas únicos y coherentes; prueba de consistencia en verde |
| 3 | `optimal_vs_v0.csv` completo (11 valores) y reproducible; simetría y altura verificadas |
| 4 | Perfil de vuelo a 30 m/s y convergencia temporal documentados |
| 5 | Manuscrito v5 compila limpio y todas sus cifras provienen de CSV |

Si una puerta falla, **detente, documenta y consulta** en lugar de seguir.

---

## Anexo — Pruebas obligatorias (`pytest`, sin `xfail`)

Usa nombres de ejes simbólicos (`UP`, `FWD`, `LAT`). Tolerancias: integrador con `rtol = 1e-10`, `atol = 1e-12` para las pruebas de igualdad exacta.

| ID | Qué verifica | Resultado esperado |
|---|---|---|
| **A1** | Geometría de la fuerza (función aislada): `v̂` hacia `FWD`, `ẑ_b` inclinado 10° por encima de `v̂` en el plano `FWD`–`UP`. | Componente lateral = 0 (`< 1e-12`); `F_L ⟂ v̂`; `F_L·UP > 0`; `‖F_L‖ = C_L q`; `F_D ∥ −v̂`, `‖F_D‖ = C_D q` |
| **A2** | Mismo caso con el eje 10° **por debajo** de `v̂`. | `F_L·UP < 0`, lateral nula |
| **A3** | Arrastre puro (sin gravedad, `C_L = 0`, eje alineado). | `V(t) = V₀ / (1 + k V₀ t)`, con `k = ρ A_ref C_D / (2m)`; error relativo < 1e-6 |
| **A4** | Momento: α > 0 (eje por encima de `v̂`), CP detrás del COM. | `M` tiende a reducir α (cabeceo hacia abajo), sin componente de *roll* |
| **K1** | Identidad, ω = 1 rad/s sobre el eje lateral, 1 s, sin fuerzas. | Vector de rotación = +1 rad sobre ese eje (error < 1e-9) |
| **K2** | Orientación inicial no trivial (p. ej. 90° sobre `UP`) y ω en el cuerpo. | `R(t) = R₀ · R_eje(ωt)` (ω en el marco del cuerpo); falla si se mezcla con ω en el mundo |
| **K3** | Cuerpo axisimétrico libre de momentos, ω no alineado con el eje. | `ω_z` constante; `‖(ω_x,ω_y)‖` constante; la parte transversal gira con `Ω = (I∥ − I⊥)/I⊥ · ω_z`; `L_mundo` y la energía rotacional constantes (< 1e-8 relativo) |
| **V1** | Vacío (`C_D = C_L = 0`), v₀ = 30 m/s, h = 2.0 m, varios θ. | Alcance del COM = `v cosθ (v sinθ + √(v² sin²θ + 2gh))/g`; error < 1e-6 m |
| **V2** | Vacío, energía mecánica total. | Conservación relativa < 1e-9 |
| **P1** | Planar: viento nulo, sin spin, eje en el plano de lanzamiento, aerodinámica activa, `(θ, α)` de la tabla del hallazgo A. | `|Y_lat| < 1e-9 m` en todo el vuelo; sin componente lateral de ω |
| **S1** | Simetría con spin nulo para φ ∈ {15°, 45°, 90°, 135°, 165°}. | `|X(φ) − X(−φ)| < 1e-6 m` y `|Y_lat(φ) + Y_lat(−φ)| < 1e-6 m` |
| **S2** | Inversión de spin. | `X(φ, +ω∥) = X(−φ, −ω∥)` y `Y_lat(φ, +ω∥) = −Y_lat(−φ, −ω∥)` (mismas tolerancias) |
| **H1** | Altura como argumento. | En vacío, alcance analítico para h = 1.8, 2.0, 2.2 m; en aire, `d` cambia con `h` de forma coherente |
| **L1** | Aterrizaje de punta: actitud con la punta hacia abajo. | El evento se dispara con la punta en `z = 0` y el COM aún a `x_com · |sinϑ|` por encima; alcance medido a la punta |
| **L2** | Aterrizaje plano/de cola. | `validate_flight` devuelve `False` con la razón "not tip-first" |
| **C1** | Convergencia temporal. | `|d(dt=0.02) − d(dt=0.01)|` y frente al adaptativo dentro del umbral fijado |
| **R1** | Consistencia de parámetros. | `A_ref` de `params.py` = usado en aerodinámica = impreso en la tabla generada; cotas únicas |
| **R2** | Reproducibilidad. | Un solo comando (`reproduce.sh` o `make all`) regenera CSV, figuras, tablas y PDF, y la tabla del `.tex` coincide con el CSV |

---

## Entregables

| # | Entregable | Notas |
|---|---|---|
| 1 | `audit/phase0_report.md` | Estado de los hallazgos A–K con evidencia |
| 2 | Código corregido + `params.py` único | Sin overrides globales, sin `xfail` |
| 3 | `tests/` con el Anexo | Salidas rojo→verde guardadas |
| 4 | `results/*.csv` (`optimal_vs_v0`, `optimal_per_wind`, series de los tres casos, diagnóstico) | Cabecera con parámetros, cotas, malla y commit |
| 5 | Figuras regeneradas (polares de viento, perfil a 30 m/s, barrido v₀, α_p / β) | Ejes y convenciones etiquetados |
| 6 | `Javelin_FlightModel_v5.tex` + `.pdf` | Cifras desde CSV; ciclo de compilación completo |
| 7 | `Fix_7.11.2026_report.md` (inglés) | Tabla de hallazgos, evidencia, retractaciones, respuesta al colaborador |
| 8 | `reproduce.sh` / `make all` y `CHANGELOG.md` | Un comando regenera todo |

## Orden de ejecución

`Fase 0 → Puerta 0 → Fase 1 → Puerta 1 → Fase 2 → Puerta 2 → Fase 3 → Puerta 3 → Fase 4 → Fase 5 → Fase 6`
