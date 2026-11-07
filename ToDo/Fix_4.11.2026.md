# Fix_4.11.2026 — Instrucciones para el agente de codificación y escritura

**Proyecto:** Python implementation for the modeling and flight simulation of a javelin
**Manuscrito base:** `Javelin_FlightModel_v3.tex` (+ `SportMech.bib`)
**Origen:** comentarios de un colaborador externo tras revisar resultados y ejecutar `wind_sweep.py`
**Idioma:** este prompt está en español; el manuscrito, los comentarios del código y los textos para el colaborador deben ir **en inglés**.

---

## 0. Contexto y reglas de trabajo

Un colaborador revisó los resultados y el código. Sus observaciones se agrupan en tres bloques:

1. **Posibles errores** (advertencias numéricas, Figura 2 posiblemente rotada 90°, ángulos demasiado empinados).
2. **Cambios de configuración y nuevos análisis** (v₀ = 30 m/s, optimización en función de v₀, descomposición del flujo en cabeceo y deslizamiento lateral).
3. **Ideas para el siguiente artículo** (otros tipos de jabalina, jabalina femenina).

Reglas obligatorias:

- **Orden de ejecución:** primero T1 a T3 (posibles errores). Si alguno resulta ser un error real, **todos los resultados anteriores quedan en duda** y deben regenerarse antes de pasar a T4 en adelante.
- **No inventes datos.** Valores de reglamento, rangos de ángulos de élite y coeficientes aerodinámicos deben salir de fuentes verificables. Si no se pueden verificar, déjalos marcados como `TODO(verify)` y dilo en el informe.
- **Una sola fuente de verdad para los parámetros.** Crea o reutiliza un módulo único (`params.py` o `config.py`) con masa, longitud, x_com, inercias, v₀, coeficientes, etc. Ningún número debe repetirse a mano en scripts, figuras o texto del manuscrito (en iteraciones anteriores los valores codificados a mano se desincronizaron entre resumen, conclusiones, código de ejemplo y leyendas).
- **Claves BibTeX canónicas existentes:** `hatton2007optimising`, `pavlovic2020biomechanical`, `bestOptimalJavelinRelease1995`, `kohler2024acceleration`, `kohler2023energy`, `bestLadiesJavelinAerodynamics1987`, `gonzalez-martinezDeterminacionPropiedadesAerodinamicas2019`, `abeyratne2014convention`, `gupta2024introduction`. Toda cita nueva se agrega a `SportMech.bib` con DOI verificado.
- **Ciclo de compilación completo** tras cada cambio del manuscrito: `pdflatex → bibtex → pdflatex → pdflatex`, sin errores ni referencias indefinidas.
- **Pruebas:** cada corrección de código incluye al menos una prueba automática (`pytest`) que habría detectado el error.
- **Registro:** deja un `CHANGELOG` con cada cambio y el efecto numérico antes/después (alcance, ángulos óptimos).

### Archivos de entrada necesarios

El agente debe tener acceso a: `Javelin_FlightModel_v3.tex`, `SportMech.bib`, `javelin.py` (clase `Javelin`), `wind_sweep.py`, el script que genera la Figura 2 (y el de la Figura 1 si es distinto), y el código del optimizador. **Si algún archivo no está disponible, detente y pídelo** en lugar de reconstruirlo.

---

## T1. Advertencias `overflow encountered in multiply` / `invalid value encountered in subtract` (prioridad máxima)

**Síntoma (según el colaborador):** al ejecutar `wind_sweep.py` aparecen dos `RuntimeWarning` originados en `numpy/_core/numeric.py`, líneas ~1771 y ~1772. Esas líneas parecen corresponder al interior de `np.cross` (verifícalo en la versión de NumPy instalada). El script termina, pero eso no garantiza que los resultados sean válidos.

**Interpretación:** un desbordamiento en una multiplicación seguido de `inf - inf = nan` indica que algún vector (velocidad, velocidad angular, eje) **crece sin control** en alguna simulación. Los resultados de esas simulaciones pueden estar contaminando el barrido.

**Qué hacer:**

1. Reproducir con `np.seterr(all='raise')` (o `warnings.simplefilter('error')`) para obtener el *traceback* exacto de la primera operación que falla. Registrar: ángulo/magnitud del viento, condiciones iniciales y tiempo de simulación en ese instante.
2. Revisar las causas candidatas, en este orden:
   - **Integración que continúa después del impacto con el suelo.** Debe haber un evento terminal en z = 0 (`solve_ivp(..., events=..., terminal=True)`) y un `t_max` razonable.
   - **Inestabilidad física o de signo** (ver T3-bis: signo de d_CP y de v_air). Un momento aerodinámico con signo desestabilizador hace crecer el ángulo de ataque y la velocidad angular exponencialmente.
   - **Rigidez numérica:** I∥ ≈ 5×10⁻⁵ kg·m² frente a I⊥ ≈ 0.2 kg·m² (tres órdenes de magnitud). Probar un integrador adecuado (`DOP853` con tolerancias estrictas, o `LSODA`/`Radau`) y comparar.
   - **Orientación:** integrar con cuaterniones normalizados en cada paso, o re-ortonormalizar R; la deriva de la matriz de rotación puede amplificarse.
   - **Divisiones por cero** en la dirección de sustentación (v̂_air × ẑ_b)/‖v̂_air × ẑ_b‖ cuando α = 0 (el producto cruz se anula). Agregar un umbral ε y definir el comportamiento límite (sustentación nula).
   - **Puntos de prueba extremos del optimizador o del barrido** (α₀ o ω∥ fuera de rango físico). Imponer cotas y devolver una penalización explícita, no `nan`.
3. Corregir la causa raíz. **No** silenciar las advertencias con `np.errstate(ignore)` como solución.
4. Añadir una validación al final de cada simulación: si el estado contiene `nan`/`inf` o la rapidez supera un umbral físico (p. ej. > 100 m/s), marcar la corrida como inválida, registrarla y excluirla de gráficas y óptimos.

**Criterio de aceptación:** `wind_sweep.py` corre completo con `np.seterr(all='raise')` sin excepciones; una prueba verifica que ninguna corrida del barrido devuelve `nan`/`inf`.

---

## T2. Figura 2: ¿está desplazada 90°?

**Observación del colaborador:** la asimetría entre los casos de 90° y 270° es muy llamativa, y sospecha que la figura está rotada 90°.

**Hipótesis a comprobar** (no asumas cuál es la correcta; demuéstralo con pruebas):

- Convención del ángulo del viento: 0° = viento en contra (headwind), en cola (tailwind) o hacia +X; ¿"viento desde" o "viento hacia"? Debe quedar definida igual en el código, en la figura y en el texto.
- Parámetros del gráfico polar: `set_theta_zero_location(...)`, `set_theta_direction(...)`, conversión grados↔radianes, y si el barrido incluye 0° y 360° duplicados (`endpoint`).
- Si las corridas inválidas de T1 contaminan ciertos ángulos.

**Prueba de simetría (física, independiente del gráfico):**

- Con spin nulo (ω∥ = 0), yaw inicial nulo y lanzamiento en el plano X–Z, el sistema tiene simetría especular respecto al plano de lanzamiento. Por tanto `alcance(φ_viento) = alcance(−φ_viento)`. En particular, los vientos laterales de +90° y −90° deben dar el mismo alcance y deriva lateral de igual magnitud y signo opuesto.
- Con spin (ω∥ ≠ 0) puede haber una asimetría real (precesión giroscópica), pero debe cumplirse `alcance(φ, +ω∥) = alcance(−φ, −ω∥)`.
- Si la prueba falla con spin nulo, hay un error de código o de convención, no un efecto físico.

**Entregables:** prueba automática de simetría; decisión documentada sobre la convención (0° = ?); Figura 2 regenerada con ejes etiquetados explícitamente (p. ej. "0° = headwind, 90° = crosswind from the right"); pie de figura actualizado.

**Criterio de aceptación:** la prueba de simetría pasa; el colaborador puede leer en la figura qué dirección es cada ángulo sin ambigüedad.

---

## T3. Ángulos de lanzamiento y de ataque demasiado empinados

**Observación del colaborador:** por su experiencia práctica, tanto el ángulo de ataque como el ángulo de lanzamiento resultan muy altos. Pide revisar posibles errores.

### T3-a. Auditoría de definiciones

Definir sin ambigüedad (y usar los mismos nombres en código, figuras y texto):

- **Ángulo de lanzamiento (release angle) γ₀:** elevación del vector velocidad del COM sobre la horizontal.
- **Ángulo de actitud (attitude/pitch angle) ϑ₀:** elevación del eje de la jabalina (ẑ_b) sobre la horizontal.
- **Ángulo de ataque α₀:** ángulo entre el eje y la velocidad del COM relativa al aire (en plano y aire en calma, α₀ ≈ ϑ₀ − γ₀, con signo definido).

Verificar que el optimizador, las figuras y el manuscrito reportan la misma magnitud bajo cada nombre. En el ejemplo de uso del manuscrito, `velocity = [28, 0, 5]` implica γ₀ ≈ 10° mientras `orientation = [0.98, 0, 0.2]` implica ϑ₀ ≈ 11.5°; la Figura 1 usa γ₀ = 35° y α₀ = 5°. Asegurar que los ejemplos son coherentes entre sí.

### T3-b. Dos sospechas de signo (revisar prioritariamente)

Al releer las ecuaciones del manuscrito aparecen dos posibles inconsistencias de signo. **No se ha verificado el código**, solo el texto; comprobar si están en el código y/o en el manuscrito:

1. **Signo de v_air.** El texto define `v_air = v_wind − ṙ` (flujo de aire relativo al cuerpo, que en aire en calma apunta *contra* el avance) y luego define `cos α = ẑ_b · v̂_air`. Con la jabalina volando de punta, ẑ_b ≈ ṙ̂, lo que daría α ≈ 180° y no ≈ 0°. Además, la fuerza de arrastre `F = −C_D q v̂_air` quedaría **a favor** del movimiento. O bien el código usa otra convención (y el texto está mal), o hay un error real. Unificar: usar `v_rel = ṙ − v_wind` (velocidad del cuerpo respecto al aire) para ángulos y arrastre (`F_D = −C_D q v̂_rel`), o corregir los signos si se mantiene `v_air`.
2. **Signo de d_CP.** Con x_com medido desde la punta y el CP en el punto medio (L/2 = 1.325 m desde la punta), el CP queda **detrás** del COM (hacia la cola), a 0.345 m. Como ẑ_b apunta del COM hacia la punta, la posición del CP en el marco del cuerpo sería z = −0.345 m. El manuscrito (§5.6 y §4.5.3) usa `d_CP = [0, 0, +d_CP]ᵀ` con `d_CP = L/2 − x_com = +0.345`, lo que colocaría el CP **delante** del COM (inestable estáticamente). Verificar el signo efectivo en el código y su efecto sobre la estabilidad: con CP detrás del COM, el momento debe tender a alinear el eje con el flujo relativo.

Para ambas: escribir una prueba mínima (jabalina en aire en calma, α₀ pequeño; comprobar que el arrastre frena y que el momento restaura α hacia cero cuando el CP está detrás del COM).

### T3-c. Contraste con la realidad

- Buscar en la literatura (empezar por `bestOptimalJavelinRelease1995`, Bartlett et al. 1996 citado en Manuscript1, Hatton, `kohler2023energy`) los **rangos medidos** de ángulo de lanzamiento, ángulo de ataque y actitud para lanzadores de élite masculinos, con v₀ ≈ 30 m/s. Registrar los valores **con su cita**; no usar cifras de memoria.
- Comparar los óptimos del modelo con esos rangos. Revisar si el optimizador **toca las cotas** de búsqueda (señal de óptimo artificial).
- Evaluar la **sensibilidad a C_L y C_D**: el ejemplo usa constantes (C_D = 0.50, C_L = 1.80) referidas al área frontal πR². Verificar que la convención de área de referencia es coherente con la fuente de los coeficientes. Ángulos óptimos empinados pueden ser consecuencia de coeficientes constantes poco realistas.
- Integrar las curvas C_L(α), C_D(α) y la posición del COP(α) de `gonzalez-martinezDeterminacionPropiedadesAerodinamicas2019` (CFD) como alternativa a los valores constantes, con la opción de conmutar entre ambos modelos. Si las curvas no pueden extraerse con fiabilidad del artículo, documentarlo y proponer alternativa (p. ej. ajuste paramétrico con parámetros etiquetados `TODO(verify)`).

**Criterio de aceptación:** informe que lista, por cada sospecha, "confirmada / descartada / no concluyente", con la prueba que lo demuestra; óptimos recalculados y comparados con la literatura citada.

---

## T4. Velocidad de lanzamiento de 30 m/s y optimización en función de v₀

**Peticiones del colaborador:**

1. Usar **v₀ = 30 m/s**, más realista para competición de élite.
2. ¿Se ha optimizado con distintas velocidades de lanzamiento? ¿El óptimo (θ₀*, α₀*, …) depende de v₀? Si es así, plantearlo como pregunta de investigación del artículo.

**Pasos:**

1. Cambiar la configuración base a v₀ = 30 m/s **en `params.py`** y regenerar todas las figuras, tablas y ejemplos que dependan de ella (Figura 1 usa hoy 28 m/s; el ejemplo de uso también). Buscar con `grep` todos los lugares donde aparece "28".
2. Escribir `optimize_vs_v0.py`: barrido de v₀ (propuesta: 24 a 34 m/s, paso 1 m/s) y, para cada valor, optimización global de (γ₀, α₀) y, en el escenario 2, también ω∥ (usar varias semillas o un optimizador global para evitar mínimos locales; reportar si el óptimo es plano).
3. Salidas: tabla y gráfica de γ₀*(v₀), α₀*(v₀), ϑ₀*(v₀) y R*(v₀); estimar la pendiente dγ₀*/dv₀ y su significancia práctica (¿cambia el óptimo más que la incertidumbre de medición de un lanzador real?).
4. Contrastar con la referencia teórica mencionada en el proyecto (óptimo ≈ 42.8° a ≈ 31.2 m/s para récord masculino, Airiti Library). Si hay diferencia notable, explicarla (coeficientes, altura de lanzamiento, definición del ángulo) en lugar de ocultarla.
5. Estudiar también el **efecto de la altura de lanzamiento** (el ejemplo usa 2.0 m) como análisis de sensibilidad secundario.

**Escritura:** nueva subsección de resultados en inglés que presente la dependencia del óptimo con v₀ y formule explícitamente la pregunta "does the optimal release configuration depend on release speed?", con la respuesta cuantitativa que arroje el modelo (aunque sea "poco").

---

## T5. Descomposición del flujo en cabeceo (pitch) y deslizamiento lateral (sideslip)

**Pregunta del colaborador:** ¿sería difícil implementarla? **Respuesta esperada: no.** El manuscrito ya define α, ψ y θ; falta una descomposición en ejes del cuerpo coherente con la nomenclatura de la mecánica de vuelo.

**Definición propuesta (verificar y documentar):**

- Plano de cabeceo: el plano vertical que contiene el eje de la jabalina. Base: `ŷ_p = normalize(ẑ_b × ẑ_world)` (horizontal, lateral), `x̂_p = ŷ_p × ẑ_b` (en el plano vertical, perpendicular al eje).
- Con `v̂ = v_rel/‖v_rel‖`: `u = v̂·ẑ_b`, `w = v̂·x̂_p`, `s = v̂·ŷ_p`.
- Ángulo de ataque en cabeceo: `α_p = atan2(w, u)`. Deslizamiento lateral: `β = arcsin(s)`.
- Relación con el ángulo de ataque total: `cos α_total = cos α_p · cos β`.

**Detalles:**

- Singularidad cuando ẑ_b es vertical (ŷ_p no definido): fijar un criterio de respaldo y documentarlo.
- Como la jabalina es axisimétrica, las fuerzas dependen solo de α_total; α_p y β son una descomposición **de interpretación y comparación con ensayos/CFD**, no una nueva física. Aclararlo en el texto.
- Implementar `Javelin.pitch_sideslip(wind_velocity)` devolviendo `(alpha_p, beta)`, con la convención de signos documentada; añadir a las gráficas del escenario 2 (series temporales de α_p y β).
- Pruebas: casos con β = 0 (plano), con solo deslizamiento, y la identidad `cos α_total = cos α_p cos β` para orientaciones aleatorias.
- Aclarar la relación con los ángulos ψ y θ ya definidos en §5.5 (cuáles coinciden y cuáles difieren) para no dejar tres pares de ángulos sin conexión.

**Escritura:** ampliar §5.5 (en inglés) con estas definiciones y actualizar la sección de descripción de la clase y la tabla de parámetros (símbolos α_p, β).

---

## T6. Actualización del manuscrito (versión v4)

Tras completar T1 a T5:

- Generar `Javelin_FlightModel_v4.tex` y `.pdf` sin sobrescribir v3.
- Actualizar con los números **regenerados** (nada pegado a mano): resumen, tablas, figuras (1 y 2), conclusiones y ejemplo de uso.
- Corregir en §5.5, §5.6 y §4.5.3 las convenciones de signo que resulten erróneas (T3-b), con una nota breve de cambio.
- Añadir una subsección "Numerical considerations" (integrador, evento de aterrizaje, normalización de cuaterniones, validación de corridas) y una "Verification tests" (simetría, signos, identidades angulares).
- Revisar la entrada `bestOptimalJavelinRelease1995` en `SportMech.bib`: BibTeX avisa de un campo `journal` vacío (la revista es *Journal of Applied Biomechanics*).
- Compilar con el ciclo completo y reportar páginas, advertencias y referencias.

---

## T7. Ideas para el siguiente artículo (solo investigación y documento de planificación, **no implementar aún**)

El colaborador pregunta qué datos hacen falta para simular otros tipos de jabalina y la jabalina femenina. Entregar un documento breve `next_paper_notes.md` (en inglés) que contenga:

1. **Lista de datos necesarios por modelo de jabalina**, al menos:
   - Reglamentarios: masa, longitud, posición del COM y diámetro máximo (rangos de las reglas técnicas de World Athletics).
   - Inerciales: perfil de radio R(x), espesor de pared, densidades de punta/vara/empuñadura, e I∥ e I⊥ **medidos** (péndulo de torsión, suspensión bifilar, §4.8 del manuscrito).
   - Aerodinámicos: C_L(α), C_D(α), C_M(α) o COP(α) por modelo (túnel de viento o CFD), con el Reynolds de operación y el área de referencia usada.
   - Condiciones de lanzamiento características del grupo de atletas: v₀, ángulos, velocidad de rotación, altura de suelta.
2. **Jabalina femenina:** la fuente `bestLadiesJavelinAerodynamics1987` (ya en `SportMech.bib`, sin usar en el texto) trata el túnel de viento y la simulación de vuelo del implemento femenino. Resumir qué datos aporta y qué falta. Verificar en el reglamento vigente los valores de masa, longitud y COM, **sin tomarlos de memoria**.
3. **Otros implementos a considerar:** jabalinas de reglas antiguas (COM más retrasado, anteriores a los cambios reglamentarios), jabalinas de categorías juveniles y de entrenamiento, y diferencias de perfil entre fabricantes. Indicar cuáles tienen datos públicos y cuáles requerirían medición propia.
4. **Plan mínimo:** qué se podría simular solo con datos reglamentarios (aproximación de dos o tres segmentos) frente a qué requiere datos aerodinámicos nuevos.

---

## Entregables

| # | Entregable | Notas |
|---|---|---|
| 1 | Código corregido (`javelin.py`, `wind_sweep.py`, `optimize_vs_v0.py`, `params.py`) | Sin advertencias numéricas |
| 2 | `tests/` con pruebas de simetría, signos, identidades angulares y ausencia de `nan` | `pytest` en verde |
| 3 | Figuras 1 y 2 regeneradas (v₀ = 30 m/s, ejes etiquetados) + nuevas gráficas de optimización vs v₀ y de α_p / β | Misma fuente de parámetros |
| 4 | `Javelin_FlightModel_v4.tex` + `.pdf` | Ciclo de compilación completo |
| 5 | `Fix_4.11.2026_report.md` (en inglés) | Un párrafo por cada comentario del colaborador: qué se encontró, qué se cambió, con cifras antes/después. Apto para enviarse como respuesta |
| 6 | `next_paper_notes.md` | Solo planificación (T7) |
| 7 | `CHANGELOG.md` | Cada cambio con su efecto numérico |

## Orden de ejecución recomendado

`T1 → T2 → T3 → (regenerar todo con los errores corregidos) → T4 → T5 → T6 → T7`

Si en T1 a T3 se confirma un error de signo o de convención, **detén el flujo, informa del hallazgo y su impacto** antes de continuar, porque cambia la interpretación de todos los resultados previos.
