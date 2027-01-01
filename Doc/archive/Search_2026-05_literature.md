# Resultados de Búsqueda Bibliográfica — Modelo de Vuelo de Jabalina

Búsqueda realizada en mayo 2026, basada en el contenido de `Javelin_FlightModel_v3.tex`.

---

## 1. Medición de fuerzas aerodinámicas con sistema de suspensión magnética

**Referencia:** Seo, K., Okuizumi, H., Konishi, Y., Kobayashi, T., Hasegawa, H. & Obayashi, S. (2023). Measurement of aerodynamic force and moment acting on a javelin using a magnetic suspension and balance system. *Scientific Reports*, 13, 391. [https://doi.org/10.1038/s41598-023-27534-2](https://doi.org/10.1038/s41598-023-27534-2)

**Ideas principales:**
- Emplea el sistema MSBS (Magnetic Suspension and Balance System) más grande del mundo (1 m) para medir fuerzas sin interferencia de soporte.
- Demuestra que el coeficiente de momento de cabeceo de una jabalina comercial se vuelve **positivo** (rotación nariz-arriba) para ángulos de ataque menores a 12°, contradiciendo la suposición común de que siempre es negativo.
- Realiza simulaciones CFD con Ansys Fluent para estimar coeficientes de momento de cabeceo.

**Elementos a considerar:**
- Proporciona datos experimentales de coeficientes aerodinámicos (CD, CL, CM) sin interferencia de soporte → referencia para validación.
- El hallazgo de momento de cabeceo positivo a bajos α desafía el modelo tradicional de momento siempre desestabilizador.
- La vibración de la jabalina durante el vuelo se estudia, mostrando coeficientes similares al caso estático.
- Útil para calibrar modelos CFD y validar simulaciones de vuelo.

---

## 2. Simulación de vuelo de jabalina usando datos aerodinámicos experimentales

**Referencia:** Hubbard, M. & Rust, H. J. (1984). Simulation of javelin flight using experimental aerodynamic data. *Journal of Biomechanics*, 17(10), 769–776. [https://doi.org/10.1016/0021-9290(84)90107-6](https://doi.org/10.1016/0021-9290(84)90107-6)

**Ideas principales:**
- Demuestra que el uso de fuerzas y momentos aerodinámicos **experimentales** en las ecuaciones de vuelo es preferible a las aproximaciones teóricas usadas en estudios previos.
- Presenta un ejemplo característico de un buen lanzamiento y analiza características interesantes de la trayectoria.
- Base metodológica para simulación de 6-GDL (grados de libertad).

**Elementos a considerar:**
- Artículo fundacional en simulación de jabalina; referencia obligada.
- Muestra sensibilidad de la trayectoria a los parámetros de liberación.
- Citado por Hubbard (1984, J. Biomechanics) sobre trayectorias óptimas.

---

## 3. Dinámica de jabalina con sustentación, arrastre y momento de cabeceo medidos

**Referencia:** Hubbard, M. & Alaways, L. W. (1984). Javelin dynamics with measured lift, drag, and pitching moment. *Journal of Applied Mechanics*, 51(2), 406–412. [https://doi.org/10.1115/1.3167635](https://asmedigitalcollection.asme.org/appliedmechanics/article/51/2/406/422208)

**Ideas principales:**
- Incorpora dos supuestos realistas: (1) la velocidad inicial alcanzable depende del ángulo de lanzamiento, y (2) el centro de presión aerodinámico se mueve en función del ángulo de ataque.
- Modela la dinámica completa con coeficientes aerodinámicos medidos experimentalmente.
- Deriva ecuaciones de movimiento para el vuelo de la jabalina.

**Elementos a considerar:**
- Incluye dependencia del centro de presión con α → aspecto clave ausente en modelos simplificados.
- Relación velocidad-ángulo de lanzamiento importante para optimización realista.
- Base para modelos de optimización de parámetros de liberación.

---

## 4. Revisión biomecánica del lanzamiento de jabalina

**Referencia:** Bartlett, R. M. & Best, R. J. (1988). The biomechanics of javelin throwing: a review. *Journal of Sports Sciences*, 6(1), 1–38. [https://doi.org/10.1080/02640418808729791](https://doi.org/10.1080/02640418808729791)

**Ideas principales:**
- Revisión crítica de la literatura científica sobre lanzamiento de jabalina, incluyendo aerodinámica, simulación computacional y técnica.
- Discute los cambios en las especificaciones de la jabalina masculina introducidos por la IAAF en 1986 y su efecto en el momento de cabeceo.
- Analiza la optimización de parámetros de liberación (velocidad, altura, ángulo, ángulo de ataque, velocidad de cabeceo).

**Elementos a considerar:**
- Revisión exhaustiva con 38 páginas que cubre todos los aspectos del lanzamiento.
- Incluye discusión sobre efectos del viento, densidad del aire, peso de la jabalina, flameo y giro.
- Útil como punto de partida bibliográfico para cualquier investigación en el área.
- Proporciona referencias a estudios experimentales y de simulación previos a 1988.

---

## 5. Lanzamiento y salto para máximo alcance horizontal

**Referencia:** Linthorne, N. P. (2006). Throwing and jumping for maximum horizontal range. *arXiv preprint physics/0601148*. [https://arxiv.org/pdf/physics/0601148](https://arxiv.org/pdf/physics/0601148)

**Ideas principales:**
- Analiza la proyección óptima para diferentes deportes, incluyendo jabalina.
- Describe que la trayectoria de la jabalina depende del ángulo de ataque, ángulo de guiñada, velocidad de cabeceo y velocidad de giro.
- Relaciona la biomecánica del atleta con la física del proyectil.

**Elementos a considerar:**
- Proporciona contexto físico general para la optimización de alcance.
- Explica por qué el ángulo óptimo de liberación en jabalina (~36°) difiere del ideal de 45° para proyectiles simples.
- Incluye análisis de parámetros que cambian durante el vuelo.

---

## 6. Revisión de aerodinámica de proyectiles deportivos

**Referencia:** Goff, J. E. (2013). A review of recent research into aerodynamics of sport projectiles. *Sports Engineering*, 16, 137–154. [https://doi.org/10.1007/s12283-013-0125-1](https://link.springer.com/article/10.1007/s12283-013-0125-1)

**Ideas principales:**
- Revisión de investigaciones recientes en aerodinámica de proyectiles deportivos (incluye jabalina, bala, disco, martillo).
- Describe técnicas experimentales (túneles de viento) y computacionales (CFD) aplicadas a proyectiles.
- Analiza la influencia de la forma, rugosidad superficial y condiciones de viento.

**Elementos a considerar:**
- Contexto amplio de aerodinámica deportiva.
- Compara metodologías de investigación (experimental vs. CFD).
- Útil para justificar la elección de métodos de análisis aerodinámico.

---

## 7. Parámetros de liberación en el plano sagital del lanzamiento de jabalina: una revisión

**Referencia:** IOSR Journals (2021). Sagittal Plane Release Parameters of the Javelin Throwing: A Review. *IOSR Journal of Sports and Physical Education*, 8(6), 12–22. [https://iosrjournals.org/iosr-jspe/papers/Vol-8Issue6/Ser-2/C08061222.pdf](https://iosrjournals.org/iosr-jspe/papers/Vol-8Issue6/Ser-2/C08061222.pdf)

**Ideas principales:**
- Revisión sistemática de parámetros de liberación en el plano sagital.
- Concluye que la velocidad de liberación es el factor más importante para el rendimiento.
- La velocidad de liberación máxima se logra mediante una aceleración positiva en la carrera de aproximación y un empuje efectivo con la pierna derecha en el penúltimo paso.

**Elementos a considerar:**
- Enfoque en biomecánica del lanzador más que en aerodinámica del vuelo.
- Complementa el modelo de vuelo con información sobre cómo generar parámetros de liberación óptimos.
- Útil para la interfaz entre simulación y entrenamiento real.

---

## 8. Optimización del lanzamiento de jabalina en presencia de vientos predominantes

**Referencia:** Hatton, L. (2007). Optimising the javelin throw in the presence of prevailing winds. *Faculty of Computing, Information Systems and Mathematics, University of Kingston*. Ya incluido en SportMech.bib.

**Ideas principales:**
- Modelo calibrado contra dos conjuntos de datos de competición publicados, prediciendo distancias dentro del ~1%.
- Optimiza parámetros de lanzamiento para condiciones de viento dadas.

**Elementos a considerar:**
- Ya citado en el .tex, pero incluido aquí por su relevancia directa.
- Base metodológica para inclusión de efectos de viento en simulación.

---

## 9. Estudio experimental de jabalinas con nuevas reglas

**Referencia:** (2013). An Experimental Study of New Rule Javelins. *Procedia Engineering*, 60, 291–296. [https://www.sciencedirect.com/science/article/pii/S1877705813011272](https://www.sciencedirect.com/science/article/pii/S1877705813011272)

**Ideas principales:**
- Mide arrastre, sustentación y momento de cabeceo aerodinámicos para un rango de velocidades (25–33 m/s) y ángulos de ataque (0–35°).
- Evalúa el efecto de los cambios normativos de 1986 en las características aerodinámicas.

**Elementos a considerar:**
- Datos experimentales específicos para jabalinas post-1986.
- Rango de velocidades representativo de lanzamientos reales.
- Útil para validar coeficientes utilizados en simulación.
